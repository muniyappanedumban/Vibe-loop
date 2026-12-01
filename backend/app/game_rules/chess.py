"""Chess: full rules, checked on the server. Move: {"uci": "e2e4"} (promotion: "e7e8q"; castling as the king's move "e1g1").
Covers: legal moves only (no move may leave your king in check), castling (rights, empty squares, not through or out of
check), en passant, promotion (q/r/b/n, default required), checkmate, stalemate, 50-move rule, threefold repetition,
insufficient material, resignation ({"resign": true}). Board: dict square→piece, e.g. "e1":"K" (white upper, black lower).
Player 1 plays white."""
from . import Illegal, need_turn, log

V = 1
FILES = "abcdefgh"
START = ("rnbqkbnr", "pppppppp", "", "", "", "", "PPPPPPPP", "RNBQKBNR")


def _sq(f: int, r: int) -> str:
    return FILES[f] + str(r + 1)


def _fr(sq: str) -> tuple[int, int]:
    return FILES.index(sq[0]), int(sq[1]) - 1


def _white(p: str) -> bool:
    return p.isupper()


def _initial_board() -> dict:
    b = {}
    for i, row in enumerate(START):
        r = 7 - i
        for f, ch in enumerate(row):
            b[_sq(f, r)] = ch
    return b


def start(players: list[str], rng=None) -> dict:
    if len(players) != 2 or len(set(players)) != 2:
        raise Illegal("Chess is for 2 players")
    st = {"game": "chess", "v": V, "players": list(players), "colour": {players[0]: "w", players[1]: "b"},
          "board": _initial_board(), "side": "w", "castle": "KQkq", "ep": None, "half": 0, "full": 1,
          "turn": players[0], "history": [], "log": [], "result": None}
    st["history"].append(_key(st))
    return st


def _key(st: dict) -> str:
    b = st["board"]
    rows = []
    for r in range(7, -1, -1):
        row = ""
        for f in range(8):
            row += b.get(_sq(f, r), ".")
        rows.append(row)
    return "/".join(rows) + f" {st['side']} {st['castle'] or '-'} {st['ep'] or '-'}"


def _attacked(b: dict, sq: str, by_white: bool) -> bool:
    """Is square `sq` attacked by the side `by_white`?"""
    f, r = _fr(sq)
    def at(ff, rr):
        if 0 <= ff < 8 and 0 <= rr < 8:
            return b.get(_sq(ff, rr))
        return None
    # pawns
    dr = -1 if by_white else 1
    for df in (-1, 1):
        p = at(f + df, r + dr)
        if p and p == ("P" if by_white else "p"):
            return True
    # knights
    for df, drr in ((1, 2), (2, 1), (-1, 2), (-2, 1), (1, -2), (2, -1), (-1, -2), (-2, -1)):
        p = at(f + df, r + drr)
        if p and p == ("N" if by_white else "n"):
            return True
    # king
    for df in (-1, 0, 1):
        for drr in (-1, 0, 1):
            if df or drr:
                p = at(f + df, r + drr)
                if p and p == ("K" if by_white else "k"):
                    return True
    # sliders
    for dirs, kinds in ((((1, 0), (-1, 0), (0, 1), (0, -1)), "RQ"), (((1, 1), (1, -1), (-1, 1), (-1, -1)), "BQ")):
        for df, drr in dirs:
            ff, rr = f + df, r + drr
            while 0 <= ff < 8 and 0 <= rr < 8:
                p = b.get(_sq(ff, rr))
                if p:
                    if _white(p) == by_white and p.upper() in kinds:
                        return True
                    break
                ff += df; rr += drr
    return False


def _king(b: dict, white: bool) -> str:
    k = "K" if white else "k"
    for s, p in b.items():
        if p == k:
            return s
    raise Illegal("No king on the board")


def _pseudo(st: dict) -> list[tuple[str, str, str | None]]:
    """All moves ignoring self-check: (from, to, promo)."""
    b = st["board"]; white = st["side"] == "w"; out = []
    for s, p in list(b.items()):
        if _white(p) != white:
            continue
        f, r = _fr(s); kind = p.upper()
        def add(ff, rr, capture_only=False, quiet_only=False):
            if not (0 <= ff < 8 and 0 <= rr < 8):
                return False
            t = _sq(ff, rr); q = b.get(t)
            if q and _white(q) == white:
                return False
            if capture_only and not q:
                return False
            if quiet_only and q:
                return False
            out.append((s, t, None)); return not q
        if kind == "P":
            d = 1 if white else -1; last = 7 if white else 0; home = 1 if white else 6
            targets = []
            if 0 <= r + d < 8 and not b.get(_sq(f, r + d)):
                targets.append(_sq(f, r + d))
                if r == home and not b.get(_sq(f, r + 2 * d)):
                    targets.append(_sq(f, r + 2 * d))
            for df in (-1, 1):
                ff = f + df
                if 0 <= ff < 8 and 0 <= r + d < 8:
                    t = _sq(ff, r + d); q = b.get(t)
                    if (q and _white(q) != white) or t == st["ep"]:
                        targets.append(t)
            for t in targets:
                if _fr(t)[1] == last:
                    for pr in "qrbn":
                        out.append((s, t, pr))
                else:
                    out.append((s, t, None))
        elif kind == "N":
            for df, dr in ((1, 2), (2, 1), (-1, 2), (-2, 1), (1, -2), (2, -1), (-1, -2), (-2, -1)):
                add(f + df, r + dr)
        elif kind == "K":
            for df in (-1, 0, 1):
                for dr in (-1, 0, 1):
                    if df or dr:
                        add(f + df, r + dr)
            rank = 0 if white else 7
            if s == _sq(4, rank) and not _attacked(b, s, not white):
                rights = st["castle"] or ""
                if (("K" if white else "k") in rights and not b.get(_sq(5, rank)) and not b.get(_sq(6, rank))
                        and b.get(_sq(7, rank)) == ("R" if white else "r")
                        and not _attacked(b, _sq(5, rank), not white) and not _attacked(b, _sq(6, rank), not white)):
                    out.append((s, _sq(6, rank), None))
                if (("Q" if white else "q") in rights and not b.get(_sq(3, rank)) and not b.get(_sq(2, rank)) and not b.get(_sq(1, rank))
                        and b.get(_sq(0, rank)) == ("R" if white else "r")
                        and not _attacked(b, _sq(3, rank), not white) and not _attacked(b, _sq(2, rank), not white)):
                    out.append((s, _sq(2, rank), None))
        else:
            dirs = {"R": ((1, 0), (-1, 0), (0, 1), (0, -1)), "B": ((1, 1), (1, -1), (-1, 1), (-1, -1))}
            dirs["Q"] = dirs["R"] + dirs["B"]
            for df, dr in dirs[kind]:
                ff, rr = f + df, r + dr
                while add(ff, rr):
                    ff += df; rr += dr
    return out


def _apply(st: dict, fr: str, to: str, promo: str | None) -> dict:
    b = dict(st["board"]); p = b.pop(fr); white = _white(p); cap = b.get(to)
    castle = st["castle"] or ""; ep = None; half = st["half"] + 1
    if p.upper() == "P":
        half = 0
        if to == st["ep"]:                               # en passant capture
            f, r = _fr(to); b.pop(_sq(f, r - 1 if white else r + 1), None); cap = "p"
        if abs(_fr(to)[1] - _fr(fr)[1]) == 2:
            f, r = _fr(fr); ep = _sq(f, r + (1 if white else -1))
        if _fr(to)[1] in (0, 7):
            p = (promo or "q").upper() if white else (promo or "q").lower()
    if cap:
        half = 0
    if p.upper() == "K":
        castle = castle.replace("K" if white else "k", "").replace("Q" if white else "q", "")
        rank = 0 if white else 7
        if fr == _sq(4, rank) and to == _sq(6, rank):
            b[_sq(5, rank)] = b.pop(_sq(7, rank))
        if fr == _sq(4, rank) and to == _sq(2, rank):
            b[_sq(3, rank)] = b.pop(_sq(0, rank))
    for corner, right in (("a1", "Q"), ("h1", "K"), ("a8", "q"), ("h8", "k")):
        if fr == corner or to == corner:
            castle = castle.replace(right, "")
    b[to] = p
    side = "b" if st["side"] == "w" else "w"
    full = st["full"] + (1 if st["side"] == "b" else 0)
    return {**st, "board": b, "side": side, "castle": castle, "ep": ep, "half": half, "full": full}


def legal_moves(st: dict) -> list[str]:
    white = st["side"] == "w"; out = []
    for fr, to, pr in _pseudo(st):
        nb = _apply(st, fr, to, pr)["board"]
        if not _attacked(nb, _king(nb, white), not white):
            out.append(fr + to + (pr or ""))
    return out


def _insufficient(b: dict) -> bool:
    pcs = [p for p in b.values() if p.upper() != "K"]
    if not pcs:
        return True
    if len(pcs) == 1 and pcs[0].upper() in "NB":
        return True
    if all(p.upper() == "B" for p in pcs):
        colours = {(sum(_fr(s)) % 2) for s, p in b.items() if p.upper() == "B"}
        return len(colours) == 1
    return False


def check(state: dict, by: str, move: dict, rng=None):
    need_turn(state, by)
    m = move or {}
    other = [p for p in state["players"] if p != by][0]
    if m == {"resign": True}:
        s = dict(state); log(s, {"by": by, "resign": True})
        s["result"] = {"winner": other, "draw": False, "scores": {other: 1, by: 0}, "reason": "resigned"}; s["turn"] = None
        return s, None, s["result"]
    uci = m.get("uci") if set(m) == {"uci"} else None
    if not isinstance(uci, str) or len(uci) not in (4, 5):
        raise Illegal("Send a move like e2e4")
    uci = uci.lower()
    legal = legal_moves(state)
    if uci not in legal:
        if len(uci) == 4 and any(x.startswith(uci) and len(x) == 5 for x in legal):
            raise Illegal("Choose a piece for promotion")
        raise Illegal("That move isn't allowed")
    s = _apply(state, uci[:2], uci[2:4], uci[4] if len(uci) == 5 else None)
    log(s, {"by": by, "uci": uci})
    s["history"] = (list(state["history"]) + [_key(s)])[-(s["half"] + 1):]   # repetition can only span back to the last irreversible move
    s["turn"] = other
    nxt = legal_moves(s); white_to_move = s["side"] == "w"
    in_check = _attacked(s["board"], _king(s["board"], white_to_move), not white_to_move)
    res = None
    if not nxt:
        res = {"winner": by, "draw": False, "scores": {by: 1, other: 0}, "reason": "checkmate"} if in_check else \
              {"winner": None, "draw": True, "scores": {by: 0.5, other: 0.5}, "reason": "stalemate"}
    elif s["half"] >= 100:
        res = {"winner": None, "draw": True, "scores": {by: 0.5, other: 0.5}, "reason": "fifty-move rule"}
    elif s["history"].count(s["history"][-1]) >= 3:
        res = {"winner": None, "draw": True, "scores": {by: 0.5, other: 0.5}, "reason": "threefold repetition"}
    elif _insufficient(s["board"]):
        res = {"winner": None, "draw": True, "scores": {by: 0.5, other: 0.5}, "reason": "not enough pieces to mate"}
    s["check"] = in_check and not res
    if res:
        s["result"] = res; s["turn"] = None
        return s, None, res
    return s, other, None


def public(state: dict, me: str) -> dict:
    return {k: v for k, v in state.items() if k != "history"}
