"""Football penalty shoot-out (2 players on two phones). The same rules as mobile/src/lib/games16/football.ts (tests keep them equal):
the keeper is worked out from the shot, never random. Move: {"col": 0-2, "row": 0-2, "power": 0-1}
Five kicks each, then sudden death; still level after MAX kicks each is a draw. The power is measured on the phone, so a changed app
could send a perfect one: ON_PHONE keeps the game out of competitions and prizes."""
from . import Illegal, need_turn

V, MAX, ON_PHONE = 1, 20, True


def start(players: list[str], rng=None) -> dict:
    if len(players) != 2 or len(set(players)) != 2: raise Illegal("Football here is for 2 players")
    return {"game": "football", "v": V, "players": list(players), "turn": players[0], "kicks": [[], []], "result": None}


def _dive(col: int, row: int, p: float) -> tuple[int, int]:
    if p < 0.55 or col == 1: return col, row
    if p < 0.8: return col, 1 if row == 0 else row
    return 1, 1


def kick(col: int, row: int, p: float) -> dict:
    d = _dive(col, row, p)
    res = "over" if row == 0 and p > 0.92 else "post" if col != 1 and row != 1 and p > 0.97 else "saved" if d == (col, row) else "goal"
    return {"zone": {"col": col, "row": row}, "power": p, "result": res, "dive": {"col": d[0], "row": d[1]}}


def check(state: dict, by: str, move: dict, rng=None):
    need_turn(state, by)
    m = move or {}; c, r, p = m.get("col"), m.get("row"), m.get("power")
    if set(m) != {"col", "row", "power"} or type(c) is not int or type(r) is not int or not (0 <= c <= 2 and 0 <= r <= 2): raise Illegal("Pick where to shoot")
    if isinstance(p, bool) or not isinstance(p, (int, float)) or not 0 <= p <= 1: raise Illegal("Set the power")
    i = state["players"].index(by); kicks = [list(k) for k in state["kicks"]]; kicks[i].append(kick(c, r, p))
    a, b = (sum(k["result"] == "goal" for k in ks) for ks in kicks); na, nb = len(kicks[0]), len(kicks[1]); won = None
    if na <= 5 and nb <= 5: won = 0 if a > b + 5 - nb else 1 if b > a + 5 - na else None
    if won is None and na == nb and na >= 5 and a != b: won = 0 if a > b else 1
    s = {**state, "kicks": kicks, "turn": state["players"][1 - i]}
    if won is None and not (na == nb == MAX): return s, s["turn"], None
    s["result"] = {"winner": None if won is None else s["players"][won], "draw": won is None, "scores": dict(zip(s["players"], (a, b)))}
    return s, None, s["result"]
