"""The referee for badminton in a competition. The two phones play live; every shot and every lost point passes through here first (game_play.tick),
so nobody can claim a point, return a shuttle they could not reach, or hit it harder than the game allows. The numbers are those of the app's
games16/badminton.ts. What it cannot tell is whether a person or a script moved the player: as with chess and carrom, that has no check yet.
State: seat 0 plays the near half (y > 0.5). An event is [my score, theirs, server, winner] when I lose a point, plus the 8 numbers of a shot.
Five numbers are a claim: the other side went silent in a match they had begun, so the rally is mine."""
from math import hypot
from . import Illegal

NET_Y, NET_H, REACH, HIT_Z, SPEED, POINTS, CAP = 0.5, 0.42, 0.13, (0.25, 2.2), 0.68, 21, 30
KINDS = ("clear", "drop", "smash", "drive"); SHOT = {"clear": (1.25, 3.2, 0.92), "drop": (0.95, 1.05, 0.62), "smash": (0.42, 0.6, 0.82), "drive": (0.7, 0.75, 0.8)}
HOME = [[0.5, 0.82], [0.5, 0.18]]
LAG, LATE, SERVE, NEAR = 2.0, 6.0, 15.0, 0.002   # seconds a slow network may add to a run; after this long a return is too late; how long a serve may take; rounding


def start(players: list[str], now: int) -> dict:
    return {"log": [], "players": list(players), "ref": {"n": 0, "by": None, "score": [0, 0], "srv": 0, "sh": None, "pos": [list(p) for p in HOME], "run": [0.0, 0.0], "at": [now, now], "begun": [False, False]}}


def _z(f: dict, k: float) -> float: return f["z0"] * (1 - k) + 4 * f["h"] * k * (1 - k)


def _netted(f: dict) -> bool:
    k = (NET_Y - f["y0"]) / (f["ty"] - f["y0"]); return _z(f, k) < NET_H


def _met(f: dict, seat: int, x: float, y: float, z: float) -> float | None:
    """When on its way (0..1) the shuttle was at that height within reach of a player at x, y. None: never."""
    for i in range(401):
        k = i / 400; bx = f["x0"] + (f["tx"] - f["x0"]) * k; by = f["y0"] + (f["ty"] - f["y0"]) * k
        if (by > NET_Y) == (seat == 0) and abs(_z(f, k) - z) <= 0.06 and hypot(bx - x, by - y) <= REACH + 0.02: return k
    return None


def absent(state: dict) -> str | None:
    """The time ran out: the one who never came while the other did. None: both were there, or nobody was."""
    a, b = state["ref"]["begun"]; return None if a == b else state["players"][0 if b else 1]


def _point(state: dict, r: dict, seat: int, other: int, sh, v: list, now: int) -> dict:
    """A point is called (4 values), or the other side is told to answer at last (5): the score moves by one."""
    to = other
    if len(v) == 5:
        to = seat; quiet = (now - (sh["at"] if sh else r["at"][other])) / 1000
        if not r["begun"][other] or ((sh["by"] == seat) == _netted(sh) if sh else r["srv"] == seat): raise Illegal("They don't have to answer")
        if quiet <= (sh["t"] + LATE + 1 if sh else SERVE): raise Illegal("They still have time")
    elif not sh and r["srv"] != seat: raise Illegal("No rally is being played")
    if len(v) == 4: r["begun"] = [b or i == seat for i, b in enumerate(r["begun"])]      # who says they lost the point is there, also when they never hit anything
    s = list(r["score"]); s[to] += 1; a, b = s
    if [s[seat], s[other]] != v[:2]: raise Illegal("That isn't the score")
    r.update(score=s, srv=to, sh=None, pos=[list(p) for p in HOME], run=[0.0, 0.0], at=[now, now]); out = {**state, "ref": r}
    if (max(a, b) >= POINTS and abs(a - b) >= 2) or max(a, b) == CAP:
        out["result"] = {"winner": state["players"][to], "draw": False, "scores": dict(zip(state["players"], s))}
    return out


def _reach(r: dict, sh, kind: str, seat: int, x0: float, y0: float, z0: float, wall: float, run: list, now: int) -> tuple:
    """A serve, or a hit of the shuttle in play: may it happen, and how long the player had. Returns (can, run)."""
    if not sh:
        if r["srv"] != seat or kind not in ("drop", "clear") or abs(z0 - 1) > NEAR: raise Illegal("Not your serve")
        can = wall
    else:
        if sh["by"] == seat or _netted(sh): raise Illegal("Not your shuttle")
        k = _met(sh, seat, x0, y0, z0); gone = (now - sh["at"]) / 1000
        if k is None or not HIT_Z[0] - 0.01 <= z0 <= HIT_Z[1] + 0.01: raise Illegal("Out of reach")
        if kind == "smash" and z0 < 1.1 - NEAR: raise Illegal("Too low to smash")
        if gone < k * sh["t"] - 0.05: raise Illegal("The shuttle wasn't there yet")
        if gone > k * sh["t"] + LATE: raise Illegal("Too late")
        run = [q + k * sh["t"] for q in run]; can = min(wall, run[seat] + LAG)
    return can, run


def _shot(state: dict, r: dict, seat: int, other: int, sh, v: list, now: int) -> dict:
    """A shot (12 values): its kind, where it was hit from and when, checked against the shuttle's flight."""
    if v[:2] != [r["score"][seat], r["score"][other]] or not 0 <= v[4] < 4: raise Illegal("That isn't the score")
    kind = KINDS[v[4]]; x0, y0, tx, ty, t, h, z0 = (q / 1000 for q in v[5:])
    if seat: x0, y0, tx, ty = 1 - x0, 1 - y0, 1 - tx, 1 - ty                      # seen from seat 0
    want_t, want_h, deep = SHOT[kind]; want_h = min(want_h, z0) if kind == "smash" else want_h; want_y = NET_Y + (-deep if seat == 0 else deep) * 0.5
    if abs(t - want_t) > NEAR or abs(h - want_h) > NEAR or abs(ty - want_y) > NEAR or not 0.018 <= tx <= 0.982: raise Illegal("No such shot")
    if not (0.02 <= x0 <= 0.98 and (NET_Y + 0.05 <= y0 <= 0.99 if seat == 0 else 0.01 <= y0 <= NET_Y - 0.05)): raise Illegal("You can't stand there")
    wall = (now - r["at"][seat]) / 1000; run = list(r["run"])
    can, run = _reach(r, sh, kind, seat, x0, y0, z0, wall, run, now)
    px, py = r["pos"][seat]
    if hypot(x0 - px, y0 - py) > SPEED * 2 ** 0.5 * (can + 0.1) + 0.01: raise Illegal("Nobody runs that fast")
    pos = [list(p) for p in r["pos"]]; pos[seat] = [x0, y0]; at = list(r["at"]); at[seat] = now; run[seat] = 0.0; begun = list(r["begun"]); begun[seat] = True
    r.update(pos=pos, at=at, run=run, begun=begun, sh={"by": seat, "x0": x0, "y0": y0, "tx": tx, "ty": ty, "t": t, "h": h, "z0": z0, "at": now})
    return {**state, "ref": r}

def check(state: dict, by: str, n: int, v: list, now: int) -> dict:
    """The state after this event; Illegal when it can't have happened. state["result"] appears with the last point.
    (Complexity backlog split, no change in behaviour: the same checks in the same order.)"""
    r = dict(state["ref"]); seat = state["players"].index(by); other = 1 - seat; sh = r["sh"]
    if n != r["n"] + 1: raise Illegal("Out of order")
    if len(v) not in (4, 5, 12): raise Illegal("Not a badminton event")
    r["n"], r["by"], r["v"] = n, by, v
    if len(v) < 12: return _point(state, r, seat, other, sh, v, now)
    return _shot(state, r, seat, other, sh, v, now)
