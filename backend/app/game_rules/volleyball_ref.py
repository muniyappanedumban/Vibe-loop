"""The referee for volleyball in a competition, like badminton_ref: the two phones play live, each with a computer teammate, and every touch and every
lost point passes through here first (game_play.tick). The numbers are those of the app's games16/volleyball.ts. What it cannot tell is whether a person
or a script moved the player, or whether somebody really jumped.
State: seat 0 plays the near half (y > 0.5). An event is [my score, theirs, server, winner] when I lose a point, plus the 11 numbers of a touch.
Five numbers are a claim: the other side went silent in a match they had begun, so the rally is mine."""
from math import hypot
from . import Illegal

NET_Y, NET_H, REACH, LOW, HIGH, SPEED, POINTS = 0.5, 0.55, 0.12, 0.2, 2.6, 0.6, 15
JUMP_Z, BLOCK_Z, BLOCK_X, BLOCK_Y = 1.0, 1.7, 0.12, 0.12
KINDS = ("serve", "bump", "set", "spike", "tip", "block")
SHOT = {"serve": ((1.3,), 2.6, (0.2,)), "bump": ((1.0,), 2.4, (0.6, 0.62)), "set": ((0.9,), 2.2, (0.56,)), "spike": ((0.42, 0.34), 0.4, (0.12,)), "tip": ((0.9,), 1.2, (0.3, 0.25)), "block": ((0.55,), 0.5, (0.3,))}
HOME = [[[0.3, 0.78], [0.7, 0.72]], [[0.7, 0.22], [0.3, 0.28]]]                  # both teams, seen from seat 0
LAG, LATE, SERVE, NEAR = 2.0, 6.0, 15.0, 0.002                                  # as in badminton_ref


def _fresh(now: int) -> dict: return {"b": None, "pos": [[list(p) for p in t] for t in HOME], "run": [[0.0, 0.0], [0.0, 0.0]], "at": now}


def start(players: list[str], now: int) -> dict:
    return {"log": [], "players": list(players), "ref": {"n": 0, "by": None, "score": [0, 0], "srv": 0, "begun": [False, False], **_fresh(now)}}


def _z(b: dict, k: float) -> float: return b["z0"] * (1 - k) + 4 * b["h"] * k * (1 - k)


def _net(b: dict) -> float | None:
    """When on its way (0..1) the ball crosses the net. None: it stays on one side."""
    k = (NET_Y - b["y0"]) / (b["ty"] - b["y0"]) if b["ty"] != b["y0"] else -1
    return k if 0 < k < 1 else None


def _fault(b: dict) -> bool:
    k = _net(b); return (k is not None and _z(b, k) < NET_H) or not (0 <= b["tx"] <= 1 and 0 <= b["ty"] <= 1)


def _met(b: dict, seat: int, x: float, y: float, z: float) -> float | None:
    for i in range(401):
        k = i / 400; by = b["y0"] + (b["ty"] - b["y0"]) * k
        if (by > NET_Y) == (seat == 0) and abs(_z(b, k) - z) <= 0.06 and hypot(b["x0"] + (b["tx"] - b["x0"]) * k - x, by - y) <= REACH + 0.02: return k
    return None


def _owes(r: dict) -> int:
    """Who has to do something now: serve, play the ball, or give up a point."""
    b = r["b"]; return r["srv"] if not b else b["by"] if _fault(b) else b["side"]


def absent(state: dict) -> str | None:
    """The time ran out: the one who never came while the other did. None: both were there, or nobody was."""
    a, b = state["ref"]["begun"]; return None if a == b else state["players"][0 if b else 1]


def _point(state: dict, r: dict, seat: int, other: int, b, v: list, now: int) -> dict:
    """A point is called (4 values), or the other side is told to answer at last (5): the score moves by one."""
    to = other
    if len(v) == 5:
        to = seat
        if not r["begun"][other] or _owes(r) != other: raise Illegal("They don't have to answer")
        if (now - r["at"]) / 1000 <= (b["t"] + LATE + 1 if b else SERVE): raise Illegal("They still have time")
    elif not b and r["srv"] != seat: raise Illegal("No rally is being played")
    if len(v) == 4: r["begun"] = [b or i == seat for i, b in enumerate(r["begun"])]      # who says they lost the point is there, also when they never hit anything
    s = list(r["score"]); s[to] += 1; a, c = s
    if [s[seat], s[other]] != v[:2]: raise Illegal("That isn't the score")
    r.update(score=s, srv=to, **_fresh(now)); out = {**state, "ref": r}
    if max(a, c) >= POINTS and abs(a - c) >= 2: out["result"] = {"winner": state["players"][to], "draw": False, "scores": dict(zip(state["players"], s))}
    return out


def _reach(r: dict, b, kind: str, seat: int, man: int, keeps: bool, touches: int, x0: float, y0: float, z0: float, run: list, now: int) -> tuple:
    """A serve, or a touch of the ball in play: may it happen, from where and when. Returns (can, due, run) as the shot needs them."""
    if kind == "serve" or not b:
        if b or r["srv"] != seat or kind != "serve" or man or abs(z0 - 1) > NEAR: raise Illegal("Not your serve")
        can = (now - r["at"]) / 1000; due = now
    else:
        if b["side"] != seat or _fault(b): raise Illegal("Not your ball")
        if kind == "block":
            k = _net(b)
            if b["kind"] not in ("spike", "tip") or k is None: raise Illegal("Nothing to block")
            z = _z(b, k)
            if abs(b["x0"] + (b["tx"] - b["x0"]) * k - x0) > 0.01 or abs(y0 - NET_Y) > BLOCK_Y + NEAR or z > BLOCK_Z + JUMP_Z or abs(z0 - max(z, 1)) > 0.01: raise Illegal("Out of reach")
        else:
            if b["by"] == seat and b["man"] == man: raise Illegal("Not twice in a row")
            if keeps and touches >= 2: raise Illegal("Three touches")
            if kind == "spike" and (z0 < 1 - NEAR or abs(y0 - NET_Y) > 0.162): raise Illegal("No spike from there")
            k = _met(b, seat, x0, y0, z0)
            if k is None or not LOW - 0.01 <= z0 <= HIGH + (0 if man or keeps else JUMP_Z) + 0.01: raise Illegal("Out of reach")
        due = b["due"] + k * b["t"] * 1000                                       # the earliest this can have happened: my own touches follow each other on my phone
        if now < due - 50: raise Illegal("The ball wasn't there yet")
        if (now - r["at"]) / 1000 > b["t"] + LATE: raise Illegal("Too late")
        run = [[q + k * b["t"] for q in team] for team in run]; can = run[seat][man] + LAG
    return can, due, run


def _shot(state: dict, r: dict, seat: int, other: int, b, v: list, now: int) -> dict:
    """A shot (15 values): its kind, where it was hit from and when, all checked against the ball's flight."""
    if v[:2] != [r["score"][seat], r["score"][other]] or not 0 <= v[5] < 6 or v[6] not in (0, 1) or v[7] not in (0, 1): raise Illegal("That isn't the score")
    kind, man, keeps = KINDS[v[5]], v[6], KINDS[v[5]] in ("bump", "set"); x0, y0, tx, ty, t, h, z0 = (q / 1000 for q in v[8:]); far = lambda q: 1 - q if seat else q   # noqa: E731
    ts, want_h, tys = SHOT[kind]; want_h = min(want_h, z0) if kind == "spike" else want_h; near = lambda a, o: any(abs(a - q) <= NEAR for q in o)   # noqa: E731
    if v[7] != (0 if keeps else 1) or not near(t, ts) or abs(h - want_h) > NEAR or not near(ty, tys) or not -0.051 <= tx <= 1.051: raise Illegal("No such shot")
    if man and kind not in ("bump", "set", "tip"): raise Illegal("The teammate doesn't do that")
    if not (0.005 <= x0 <= 0.995 and NET_Y + 0.035 <= y0 <= 0.995): raise Illegal("You can't stand there")
    x0, y0, tx, ty = far(x0), far(y0), far(tx), far(ty); run = [list(q) for q in r["run"]]; pos = [[list(p) for p in q] for q in r["pos"]]; touches = b["touches"] if b and b["by"] == seat == b["side"] else 0
    can, due, run = _reach(r, b, kind, seat, man, keeps, touches, x0, y0, z0, run, now)
    px, py = pos[seat][man]
    if hypot(x0 - px, y0 - py) > SPEED * (can + 0.1) + 0.01 + (BLOCK_X if kind == "block" else 0): raise Illegal("Nobody runs that fast")
    pos[seat][man] = [x0, y0]; run[seat][man] = 0.2 if kind == "block" else 0.0; begun = list(r["begun"]); begun[seat] = True       # a block is noted where the ball was, not where the player stood
    if v[4] != (touches + 1 if keeps else 0): raise Illegal("Not the number of touches")
    r.update(pos=pos, run=run, at=now, begun=begun, b={"by": seat, "man": man, "side": seat if keeps else other, "kind": kind, "touches": v[4], "x0": x0, "y0": y0, "tx": tx, "ty": ty, "t": t, "h": h, "z0": z0, "due": due if keeps else now})
    return {**state, "ref": r}

def check(state: dict, by: str, n: int, v: list, now: int) -> dict:
    """The state after this event; Illegal when it can't have happened. state["result"] appears with the last point.
    (Complexity backlog split, no change in behaviour: the same checks in the same order.)"""
    r = dict(state["ref"]); seat = state["players"].index(by); other = 1 - seat; b = r["b"]
    if n != r["n"] + 1: raise Illegal("Out of order")
    if len(v) not in (4, 5, 15) or not all(type(q) is int and abs(q) < 10_000 for q in v): raise Illegal("Not a volleyball event")
    r["n"], r["by"], r["v"] = n, by, v
    if len(v) < 15: return _point(state, r, seat, other, b, v, now)
    return _shot(state, r, seat, other, b, v, now)
