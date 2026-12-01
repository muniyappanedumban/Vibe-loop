"""Ludo (Indian rules, common variant): 2–4 players, 4 tokens each, 52-square track + 6-square home lane (57 steps to home).
A token leaves the yard only on a 6. A 6 gives another turn (three 6s in a row forfeit the turn). Landing on an opponent's
token on a non-safe square sends it back to the yard and gives a bonus turn. Reaching home gives a bonus turn.
Moves: {"roll": true} then, if any token can move, {"token": i}. The server rolls; with no legal token the turn passes."""
from . import Illegal, need_turn, roll

V = 1
STARTS = [0, 13, 26, 39]            # each seat's start square on the shared track
SAFE = {0, 8, 13, 21, 26, 34, 39, 47}
HOME = 57                           # steps from yard-exit (step 1 = start square) to home: 51 on track + 6 in lane


def start(players: list[str], rng=None) -> dict:
    if not 2 <= len(players) <= 4 or len(set(players)) != len(players):
        raise Illegal("Ludo needs 2 to 4 different players")
    return {"game": "ludo", "v": V, "players": list(players), "steps": {p: [0, 0, 0, 0] for p in players},   # 0 = yard, 1..57
            "turn": players[0], "pending": None, "sixes": 0, "rolls": [], "log": [], "result": None}


def _square(seat: int, step: int):
    """Shared-track square for a step, or None in the yard/home lane."""
    if step <= 0 or step > 51:
        return None
    return (STARTS[seat] + step - 1) % 52


def _movable(state: dict, p: str, r: int) -> list[int]:
    out = []
    for i, st in enumerate(state["steps"][p]):
        if st == HOME:
            continue
        if st == 0:
            if r == 6:
                out.append(i)
        elif st + r <= HOME:
            out.append(i)
    return out


def _next(state: dict, by: str) -> str:
    i = state["players"].index(by)
    return state["players"][(i + 1) % len(state["players"])]


def check(state: dict, by: str, move: dict, rng=None):
    need_turn(state, by)
    s = {**state, "steps": {k: list(v) for k, v in state["steps"].items()}, "rolls": list(state["rolls"]), "log": list(state["log"])}
    move = move or {}
    if s["pending"] is None:
        if set(move) != {"roll"} or move["roll"] is not True:
            raise Illegal("Roll the die first")
        r = roll(s, 6, rng)
        s["sixes"] = s["sixes"] + 1 if r == 6 else 0
        if s["sixes"] == 3:
            s["log"].append({"by": by, "roll": r, "note": "three sixes: turn lost"})
            s["sixes"] = 0; s["turn"] = _next(s, by)
            return s, s["turn"], None
        if not _movable(s, by, r):
            s["log"].append({"by": by, "roll": r, "note": "no move"})
            s["sixes"] = 0; s["turn"] = _next(s, by)
            return s, s["turn"], None
        s["pending"] = r
        return s, by, None
    if set(move) != {"token"} or not isinstance(move["token"], int):
        raise Illegal("Pick one of your tokens to move")
    r = s["pending"]; t = move["token"]
    if t not in _movable(s, by, r):
        raise Illegal("That token can't move with this roll")
    seat = s["players"].index(by)
    st = s["steps"][by][t]
    new = 1 if st == 0 else st + r
    s["steps"][by][t] = new
    bonus = r == 6
    sq = _square(seat, new)
    captured = []
    if sq is not None and sq not in SAFE:
        for q in s["players"]:
            if q == by:
                continue
            qs = s["players"].index(q)
            for j, qst in enumerate(s["steps"][q]):
                if _square(qs, qst) == sq:
                    s["steps"][q][j] = 0; captured.append([q, j])
    if captured:
        bonus = True
    if new == HOME:
        bonus = True
    s["pending"] = None
    s["log"].append({"by": by, "roll": r, "token": t, "to": new, "captured": captured})
    if all(x == HOME for x in s["steps"][by]):
        s["result"] = {"winner": by, "draw": False, "scores": {p: sum(1 for x in s["steps"][p] if x == HOME) for p in s["players"]}}
        s["turn"] = None
        return s, None, s["result"]
    if not bonus:
        s["sixes"] = 0; s["turn"] = _next(s, by)
    return s, s["turn"], None


def public(state: dict, me: str) -> dict:
    return state
