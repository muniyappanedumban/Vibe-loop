"""Moksha Patam (Snakes & Ladders) on the same board as the app's art (mobile/src/lib/games5/snakeLadder.ts JUMPS).
Move: {"roll": true}. The server rolls; an overshoot past 100 stays put; landing on a ladder foot or snake head jumps."""
from . import Illegal, need_turn, roll

V = 1
JUMPS = {4: 25, 13: 46, 33: 49, 42: 63, 50: 69, 62: 81, 74: 92, 27: 5, 40: 3, 43: 18, 54: 31, 66: 45, 76: 58, 89: 53, 99: 41}


def start(players: list[str], rng=None) -> dict:
    if not 2 <= len(players) <= 4 or len(set(players)) != len(players):
        raise Illegal("Moksha Patam needs 2 to 4 different players")
    return {"game": "mokshapatam", "v": V, "players": list(players), "pos": {p: 0 for p in players}, "turn": players[0], "rolls": [], "log": [], "result": None}


def check(state: dict, by: str, move: dict, rng=None):
    need_turn(state, by)
    if set(move or {}) != {"roll"} or move["roll"] is not True:
        raise Illegal("Tap the die to roll; you can't choose the number")
    s = {**state, "pos": dict(state["pos"]), "rolls": list(state["rolls"]), "log": list(state["log"])}
    r = roll(s, 6, rng)
    frm = s["pos"][by]; to = frm + r
    if to > 100:
        to = frm
    jumped = JUMPS.get(to)
    s["pos"][by] = jumped if jumped else to
    s["log"].append({"by": by, "roll": r, "from": frm, "to": s["pos"][by], "jump": "ladder" if jumped and jumped > to else "snake" if jumped else None})
    if s["pos"][by] == 100:
        s["result"] = {"winner": by, "draw": False, "scores": dict(s["pos"])}
        s["turn"] = None
        return s, None, s["result"]
    i = s["players"].index(by)
    s["turn"] = s["players"][(i + 1) % len(s["players"])]
    return s, s["turn"], None


def public(state: dict, me: str) -> dict:
    return state
