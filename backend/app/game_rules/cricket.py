"""Cricket (2 players on two phones): two overs, three wickets each. The same rules as mobile/src/lib/games16/cricket.ts (tests keep
them equal): the balls come in a fixed order, and the tap's timing decides the shot. Move: {"tap": ms from the release, or null}
The batter sends each ball of their innings, then the other side bats. The tap is timed on the phone, so a changed app could send a
perfect one: ON_PHONE keeps the game out of competitions and prizes."""
from . import Illegal, need_turn

V, OVERS, WICKETS, ON_PHONE = 1, 2, 3, True
LINES = ("off", "middle", "off", "leg", "wide", "middle", "off", "leg", "middle", "off", "wide", "leg")
LENGTHS = ("good", "full", "short", "good", "good", "full", "short", "good", "full", "good", "short", "full")


def start(players: list[str], rng=None) -> dict:
    if len(players) != 2 or len(set(players)) != 2: raise Illegal("Cricket here is for 2 players")
    return {"game": "cricket", "v": V, "players": list(players), "turn": players[0], "batting": 0, "result": None,
            "inn": [{"runs": 0, "wkts": 0, "balls": 0, "log": []} for _ in players]}


def delivery(n: int) -> tuple[str, str, int]:
    length = LENGTHS[n * 5 % 12]
    return LINES[n % 12], length, int(20 / (34 + n * 7 % 7) * 1000 + 0.5) + {"short": 60, "full": -30}.get(length, 0)


def play(n: int, tap) -> dict:
    line, length, arrive = delivery(n)
    def shot(runs, kind, quality, d=0.0, how=None): return {"runs": runs, "out": how is not None, **({"how": how} if how else {}), "kind": kind, "dir": d, "quality": quality}
    missed = lambda how: shot(0, "dot", "miss") if line == "wide" else shot(0, "miss", "miss", how=how)
    if tap is None: return missed("lbw" if length == "full" else "bowled")
    d = tap - arrive; a = abs(d); way = max(-1.0, min(1.0, d / 120 + (-0.3 if line == "leg" else 0.3 if line in ("off", "wide") else 0)))
    if a <= 25: return shot(4, "four", "perfect", way) if length == "full" else shot(6, "six", "perfect", way)
    if a <= 60: return shot(4, "four", "good", way) if line == "middle" else shot(2, "drive", "good", way)
    if a <= 110: return shot(0, "edge", "edge", 0.9, "caught") if d > 0 and line in ("off", "wide") else shot(1, "single", "edge", way)
    return missed("lbw" if d > 0 and length == "full" else "bowled")


def check(state: dict, by: str, move: dict, rng=None):
    need_turn(state, by)
    m = move or {}; tap = m.get("tap")
    if set(m) != {"tap"} or (tap is not None and (type(tap) is not int or not 0 <= tap <= 5000)): raise Illegal("Send when the bat was swung")
    i = state["batting"]; inn = [dict(x) for x in state["inn"]]; me = inn[i]
    s = play(me["balls"] + i * OVERS * 6, tap)
    me.update(runs=me["runs"] + s["runs"], wkts=me["wkts"] + s["out"], balls=me["balls"] + 1, log=[*me["log"], s])
    new = {**state, "inn": inn}
    if not (me["wkts"] >= WICKETS or me["balls"] >= OVERS * 6 or (i == 1 and me["runs"] > inn[0]["runs"])): return new, by, None
    if i == 0:
        new.update(batting=1, turn=state["players"][1]); return new, new["turn"], None
    a, b = inn[0]["runs"], inn[1]["runs"]
    new["result"] = {"winner": None if a == b else state["players"][b > a], "draw": a == b, "scores": dict(zip(state["players"], (a, b)))}
    return new, None, new["result"]
