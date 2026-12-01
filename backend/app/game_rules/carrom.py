"""Carrom (2 players, singles): the coin physics run on the phone; the server checks each shot's summary is possible
and keeps the score. Pieces: 9 white ("w"), 9 black ("b"), 1 queen ("q"). Player 1 plays white, player 2 black.
Move: {"pocketed": ["w","q",...], "foul": bool, "striker_in": bool}
Pocketing the opponent's last piece is a foul (it is returned). Checked: turn order; only pieces still on the board can be pocketed; at most 6 pieces per shot (plausibility cap);
the queen must be "covered" (one of your own pieces pocketed in the same or the next shot) or it returns;
a foul or striker pocketed returns one of your pocketed pieces (if any) and ends the turn.
Pocketing your own piece (without a foul) gives another shot. Win: all 9 of your pieces pocketed, queen covered by someone.
Points at the end: 1 per opponent piece left on the board, +3 if you covered the queen (common board-game scoring)."""
from . import Illegal, need_turn, log

V = 1
CAP = 6


def start(players: list[str], rng=None) -> dict:
    if len(players) != 2 or len(set(players)) != 2:
        raise Illegal("Carrom here is for 2 players")
    return {"game": "carrom", "v": V, "players": list(players), "colour": {players[0]: "w", players[1]: "b"},
            "board": {"w": 9, "b": 9, "q": 1}, "mine": {players[0]: 0, players[1]: 0}, "queen": None, "queen_pending": None,
            "turn": players[0], "log": [], "result": None}


def check(state: dict, by: str, move: dict, rng=None):
    need_turn(state, by)
    m = move or {}
    if set(m) - {"pocketed", "foul", "striker_in"} or not isinstance(m.get("pocketed", []), list):
        raise Illegal("Send the shot as pocketed pieces, foul and striker")
    pk = m.get("pocketed", []); foul = bool(m.get("foul")) or bool(m.get("striker_in"))
    if any(x not in ("w", "b", "q") for x in pk):
        raise Illegal("Unknown piece")
    if len(pk) > CAP:
        raise Illegal("That many pieces in one shot isn't possible")
    s = {**state, "board": dict(state["board"]), "mine": dict(state["mine"]), "log": list(state["log"])}
    for kind in ("w", "b", "q"):
        if pk.count(kind) > s["board"][kind]:
            raise Illegal("That piece isn't on the board any more")
    me = s["colour"][by]; opp = [p for p in s["players"] if p != by][0]; them = s["colour"][opp]
    for kind in pk:
        s["board"][kind] -= 1
    own = pk.count(me); other = pk.count(them); queen = "q" in pk
    s["mine"][by] += own; s["mine"][opp] += other
    note = []
    # queen cover
    if s["queen_pending"] == by:
        if own and not foul:
            s["queen"] = by; note.append("queen covered")
        else:
            s["board"]["q"] += 1; note.append("queen returned")
        s["queen_pending"] = None
    if queen:
        if own and not foul:
            s["queen"] = by; note.append("queen covered")
        elif foul:
            s["board"]["q"] += 1; note.append("queen returned (foul)")
        else:
            s["queen_pending"] = by
    if other and s["mine"][opp] == 9:
        # pocketing the opponent's LAST piece is a foul: that piece goes back to the centre and the turn ends
        s["mine"][opp] -= 1; s["board"][them] += 1; foul = True; note.append("opponent's last piece: foul, returned")
    if foul and s["mine"][by] > 0:
        s["mine"][by] -= 1; s["board"][me] += 1; note.append("foul: one piece returned")
    log(s, {"by": by, "pocketed": pk, "foul": foul, "note": note})
    # win: all own pieces in, and queen covered by anyone (the board can't end with the queen out of play)
    if s["mine"][by] == 9 and s["queen"] is not None:
        pts = s["board"][them] + (3 if s["queen"] == by else 0)
        s["result"] = {"winner": by, "draw": False, "scores": {by: pts, opp: 0}}
        s["turn"] = None
        return s, None, s["result"]
    if s["mine"][by] == 9 and s["queen"] is None and s["board"]["q"] == 1:
        note.append("cover the queen to finish")
    again = own > 0 and not foul or s["queen_pending"] == by
    if not again:
        s["turn"] = opp
    return s, s["turn"], None


def public(state: dict, me: str) -> dict:
    return state
