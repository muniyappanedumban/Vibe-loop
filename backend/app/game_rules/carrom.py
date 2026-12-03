"""Carrom (2 players). The SERVER plays the shot: the phone sends only where the striker stands, the direction and the power, and the coins'
paths, what falls in and the score are worked out here. The same physics and rules as the app's mobile/src/lib/games16/carrom.ts, which only
shows the shot (both tested against tests/carrom_shots.json); a phone can't claim a coin.
Board: a 1×1 square. Player 1 plays white from the bottom line, player 2 black from the top line.
Move: {"x": 0.2–0.8, "angle": radians, "power": 0–1}; never backwards off your own line.
Own coin in: another shot. Striker in, or the other side's last coin: a foul, one of your coins comes back and the turn ends.
The queen must be covered by an own coin in the same or the next shot, or she goes back; she must be covered before your last coin.
Win: all 9 of your coins in and the queen covered. Points: 1 for each coin the other side has left, +3 for the queen."""
from math import cos, isfinite, pi, sin, sqrt
from . import Illegal, need_turn, log

V = 2
COIN, STRIKER, POCKET, FRICTION, WALL, DT = 0.032, 0.042, 0.055, 1.1, 0.03, 1 / 120
BASE = (0.86, 0.14)
OWN = ("white", "black")
HOLE = WALL + 0.035    # a pocket's middle; at the very corner the striker could never fall in, and coins hardly ever
POCKETS = [(HOLE, HOLE), (1 - HOLE, HOLE), (HOLE, 1 - HOLE), (1 - HOLE, 1 - HOLE)]
FREE_X = (0.5, 0.42, 0.58, 0.34, 0.66, 0.26, 0.74, 0.2, 0.8)
FINE_X = tuple(round(0.2 + i * 0.01, 2) for i in range(61))   # only when all nine are taken
MAX_STEPS = 600       # 5 seconds; the hardest shot stops in under 3


def _rest(i: int, n: int, off: float, far: float): a = 2 * pi / n * i + off; return 0.5 + cos(a) * COIN * far, 0.5 + sin(a) * COIN * far


SPOTS = [(0.5, 0.5), *[_rest(i, 6, 0, 2.05) for i in range(6)], *[_rest(i, 12, pi / 12, 4.0) for i in range(12)]]     # where coins start, and where one comes back


def start(players: list[str], rng=None) -> dict:
    if len(players) != 2 or len(set(players)) != 2: raise Illegal("Carrom here is for 2 players")
    kind = ["queen", *[("white", "black")[i % 2] for i in range(6)], *[("black", "white")[i % 2] for i in range(12)]]
    ids = ["q", *[f"r{i}" for i in range(6)], *[f"o{i}" for i in range(12)]]
    discs = [{"id": ids[i], "kind": kind[i], "x": round(SPOTS[i][0], 6), "y": round(SPOTS[i][1], 6), "in": False} for i in range(19)]
    return {"game": "carrom", "v": V, "players": list(players), "discs": [*discs, {"id": "s", "kind": "striker", "x": 0.5, "y": BASE[0], "in": False}],
            "turn": players[0], "queen": None, "pending": None, "fouls": 0, "log": [], "result": None}


def _r(d) -> float: return STRIKER if d["kind"] == "striker" else COIN


def _clash(discs, x, y, r, skip="s") -> bool:
    return any(not d["in"] and d["id"] != skip and sqrt((d["x"] - x) ** 2 + (d["y"] - y) ** 2) < _r(d) + r for d in discs)


def play_out(discs: list[dict], vx: float, vy: float) -> list[str]:
    """Moves every disc until all have stopped; returns the ids that fell in, in order. Step for step as carrom.ts step()."""
    ds = [{"d": d, "x": d["x"], "y": d["y"], "vx": 0.0, "vy": 0.0, "r": _r(d), "m": 1.6 if d["kind"] == "striker" else 1.0} for d in discs if not d["in"]]
    s = next(b for b in ds if b["d"]["kind"] == "striker"); s["vx"], s["vy"] = vx, vy; fell = []
    for _ in range(MAX_STEPS):
        if not any(b["vx"] or b["vy"] for b in ds): break
        for b in ds:
            if b["vx"] or b["vy"]:
                b["x"] += b["vx"] * DT; b["y"] += b["vy"] * DT
                sp = sqrt(b["vx"] * b["vx"] + b["vy"] * b["vy"]); k = max(0.0, sp - FRICTION * DT) / sp; b["vx"] *= k; b["vy"] *= k
                if sqrt(b["vx"] * b["vx"] + b["vy"] * b["vy"]) < 0.01: b["vx"] = b["vy"] = 0.0
            lo, hi = WALL + b["r"], 1 - WALL - b["r"]
            if b["x"] < lo: b["x"] = lo; b["vx"] = abs(b["vx"]) * 0.8
            if b["x"] > hi: b["x"] = hi; b["vx"] = -abs(b["vx"]) * 0.8
            if b["y"] < lo: b["y"] = lo; b["vy"] = abs(b["vy"]) * 0.8
            if b["y"] > hi: b["y"] = hi; b["vy"] = -abs(b["vy"]) * 0.8
        for i, a in enumerate(ds):
            for b in ds[i + 1:]:
                if not (a["vx"] or a["vy"] or b["vx"] or b["vy"]): continue
                dx = b["x"] - a["x"]; dy = b["y"] - a["y"]; mn = a["r"] + b["r"]; q = dx * dx + dy * dy
                if q == 0 or q >= mn * mn: continue
                dist = sqrt(q); nx = dx / dist; ny = dy / dist; over = (mn - dist) / 2
                a["x"] -= nx * over; a["y"] -= ny * over; b["x"] += nx * over; b["y"] += ny * over
                rel = (a["vx"] - b["vx"]) * nx + (a["vy"] - b["vy"]) * ny
                if rel <= 0: continue
                imp = (2 * rel) / (a["m"] + b["m"]) * 0.95
                a["vx"] -= imp * b["m"] * nx; a["vy"] -= imp * b["m"] * ny; b["vx"] += imp * a["m"] * nx; b["vy"] += imp * a["m"] * ny
        for b in ds:
            if any((b["x"] - px) * (b["x"] - px) + (b["y"] - py) * (b["y"] - py) < POCKET * POCKET for px, py in POCKETS): b["d"]["in"] = True; fell.append(b["d"]["id"])
        ds = [b for b in ds if not b["d"]["in"]]
    for b in ds: b["d"]["x"] = round(b["x"], 6); b["d"]["y"] = round(b["y"], 6)
    return fell


def settle(s: dict, by: str, fell: list[str]) -> list[str]:
    """The rules after a shot, on a copied state; returns what happened. As carrom.ts settle()."""
    ds = s["discs"]; seat = s["players"].index(by); opp = s["players"][1 - seat]; mine, theirs = OWN[seat], OWN[1 - seat]; note = []
    kinds = [d["kind"] for i in fell for d in ds if d["id"] == i]; left = lambda k: sum(1 for d in ds if d["kind"] == k and not d["in"])   # noqa: E731
    def back(kind):
        d = next((d for d in ds if d["kind"] == kind and d["in"]), None)
        if d: d["x"], d["y"] = next(((round(x, 6), round(y, 6)) for x, y in SPOTS if not _clash(ds, x, y, COIN)), (0.5, 0.5)); d["in"] = False
    own = mine in kinds; foul = "striker" in kinds
    if foul: note.append("striker")
    if not left(theirs): back(theirs); foul = True; note.append("theirs_last")
    if foul: back(mine); s["fouls"] += 1
    if s["pending"] == by:
        if own and not foul: s["queen"] = by; note.append("covered")
        else: back("queen"); note.append("queen_back")
        s["pending"] = None
    if "queen" in kinds:
        if foul: back("queen"); note.append("queen_back")
        elif own: s["queen"] = by; note.append("covered")
        else: s["pending"] = by; note.append("queen_in")
    if not left(mine) and s["queen"] is None: back(mine); note.append("queen_first")
    s["turn"] = by if (own and not foul) or s["pending"] == by else opp
    if not left(mine):
        s["result"] = {"winner": by, "draw": False, "scores": {by: left(theirs) + (3 if s["queen"] == by else 0), opp: 0}}; s["turn"] = None
    st = next(d for d in ds if d["kind"] == "striker"); st["in"] = False; st["y"] = BASE[s["players"].index(s["turn"] or by)]
    st["x"] = next((x for x in (*FREE_X, *FINE_X) if not _clash(ds, x, st["y"], STRIKER)), 0.5)
    return note


def check(state: dict, by: str, move: dict, rng=None):
    need_turn(state, by)
    if state.get("v") != V: raise Illegal("This game began on an older version. Please start a new one")
    m = move or {}
    if "pocketed" in m: raise Illegal("Please update VibeLoop to play Carrom")      # an old app says which coins went in; that is never taken
    if set(m) != {"x", "angle", "power"} or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not isfinite(v) for v in m.values()): raise Illegal("Send the shot as place, direction and power")
    if not 0.2 <= m["x"] <= 0.8 or not 0 <= m["power"] <= 1 or abs(m["angle"]) > 10: raise Illegal("That shot isn't possible")
    seat = state["players"].index(by); y = BASE[seat]; sp = 0.4 + m["power"] * 2.2; vx, vy = cos(m["angle"]) * sp, sin(m["angle"]) * sp
    if vy > 0.05 if seat == 0 else vy < -0.05: raise Illegal("Shoot away from your own line")
    s = {**state, "discs": [dict(d) for d in state["discs"]], "log": list(state["log"])}
    if _clash(s["discs"], m["x"], y, STRIKER - 1e-6): raise Illegal("A coin is in the striker's place")
    st = next(d for d in s["discs"] if d["kind"] == "striker"); st["x"], st["y"], st["in"] = m["x"], y, False
    fell = play_out(s["discs"], vx, vy); note = settle(s, by, fell)
    log(s, {"by": by, "x": m["x"], "angle": m["angle"], "power": m["power"], "fell": fell, "note": note})
    return s, s["turn"], s["result"]


def public(state: dict, me: str) -> dict:
    return state
