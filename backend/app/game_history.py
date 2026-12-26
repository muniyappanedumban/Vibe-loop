"""R78 part 3: each player's own match history, and pairing people who play about as well. Two switches, both OFF: gameHistory and gameSkill.
  GET    /me/games/history    {games: [{game, name, played, won, drawn}], last: [{game, name, at, result, against}]}: only mine, never anybody else's
  DELETE /me/games/history    forget it (the pairing number too)
One KV row per person (ns ghist): counts for each game, the last 50 matches and, for pairing, one number per game that nobody is shown. Who the others were is not kept."""
import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from . import models as M
from .live_games import NAMES as LG_NAMES
from .config_resolver import BASE
from .db import get_db
from .security import current_user

router = APIRouter(tags=["games"])
NS, LAST, FIRST, STEP = "ghist", 50, 1000, 32
BASE["features"].setdefault("gameHistory", False); BASE["features"].setdefault("gameSkill", False)
OWN = {"line3": "Three in a row", "guess": "Guess the number", "chain": "Word chain", "four": "Four in a row", **LG_NAMES}      # the chat games that aren't in the registry
log = logging.getLogger("vibeloop.games")


def _on(db: Session, u: M.User | None, flag: str) -> bool:
    from .realtime import feature
    return u is not None and feature(db, u, flag)


def outcome(g: M.GameSession) -> tuple[set[str], bool] | None:
    """(who won, was it a draw). Nobody won: nobody can say. None: it isn't over. A live match is lost by whoever gives it up; somebody who says they won is not believed."""
    from . import chat_games as G
    if g.status != "done": return None
    st, pl = g.state or {}, list(g.players or []); res = st.get("result") or {}
    if res: return ({res["winner"]} if res.get("winner") else set()), bool(res.get("draw"))
    if st.get("winner"): return {st["winner"]}, False
    if G.engine(g.game) in ("line3", "four"): return set(), all(x is not None for x in st.get("cells") or [None])      # a full board without a winner is a draw
    end = (st.get("log") or [{}])[-1]
    if G.engine(g.game) != "relay" or (end.get("m") or {}).get("end") is not True or end.get("by") not in pl: return set(), False
    by, claim = end["by"], (st.get("claim") or {}).get("winner")
    if claim: return ({claim} if claim != by else set()), False
    if G.play(g.game) != "realtime" or len(pl) % 2: return set(), False
    half = len(pl) // 2; mine = pl.index(by) // half
    return {p for i, p in enumerate(pl) if i // half != mine}, False


def skill(db: Session, uid: str, game: str) -> int:
    r = db.get(M.KV, (NS, uid)); return int((((r.value if r else None) or {}).get("s") or {}).get(game, FIRST))


def near(a: int, b: int, waited_ms: int) -> bool:
    """May these two meet? At first only people who play about as well; after 20 seconds of waiting anybody."""
    return abs(a - b) <= 100 + 15 * waited_ms // 1000 or waited_ms >= 20_000


def note(db: Session, g: M.GameSession) -> None:
    """A match has just ended, in the same transaction. History never stops a game from ending."""
    sp = db.begin_nested()
    try: _note(db, g); db.flush(); sp.commit()
    except Exception as e: sp.rollback(); log.error("game history failed (%s)", type(e).__name__)


def _who_counts(db: Session, g: M.GameSession, G, people: list, users: dict, won, draw) -> tuple[set, set]:
    """Who keeps a history of this game, and who is rated (games with strangers only, everybody rated or nobody)."""
    keep = {p for p in people if _on(db, users[p], "gameHistory")}; rated = {p for p in people if _on(db, users[p], "gameSkill")} if g.conv_id.startswith((G.MATCH, "comp:")) and len(people) == len(g.players) else set()
    rated = rated if rated == set(people) and (won or draw) else set()                                  # games with strangers only: friends could hand each other wins
    return keep, rated


def _add_result(v: dict, g: M.GameSession, p: str, people: list, won, draw) -> None:
    how = "draw" if draw else "won" if p in won else "lost" if won else "played"; c = dict((v.get("g") or {}).get(g.game) or {}); c[how] = c.get(how, 0) + 1
    v["g"] = {**(v.get("g") or {}), g.game: c}; against = "computer" if len(people) < len(g.players) else "competition" if g.conv_id.startswith("comp:") else "people"
    v["last"] = [{"game": g.game, "at": M.now_ms(), "result": how, "against": against}, *(v.get("last") or [])][:LAST]


def _new_skill(v: dict, g: M.GameSession, p: str, rated: set, was: dict, won, draw, win: list, lose: list) -> None:
    others = [was[q] for q in rated if q != p] if draw else lose if p in won else win; gap = sum(others) / len(others) - was[p]
    v["s"] = {**(v.get("s") or {}), g.game: max(100, min(3000, round(was[p] + STEP * ((0.5 if draw else 1 if p in won else 0) - 1 / (1 + 10 ** (gap / 400))))))}


def _note(db: Session, g: M.GameSession) -> None:
    """(complexity backlog split, no change in behaviour: the same people, the same rows locked in the same order, the same updates)"""
    from . import chat_games as G
    from .game_play import _insert_ignore
    o = outcome(g); people = sorted(set(G.humans(g)))
    if o is None or len(g.players or []) < 2: return
    won, draw = o; users = {p: db.get(M.User, p) for p in people}
    keep, rated = _who_counts(db, g, G, people, users, won, draw)
    rows = {}
    for p in sorted(keep | rated): _insert_ignore(db, NS, p, {}); rows[p] = db.get(M.KV, (NS, p), with_for_update=True, populate_existing=True)
    was = {p: int(((r.value or {}).get("s") or {}).get(g.game, FIRST)) for p, r in rows.items()}; win = [was[p] for p in rated if p in won]; lose = [was[p] for p in rated if p not in won]
    for p, r in rows.items():
        v = dict(r.value or {})
        if p in keep: _add_result(v, g, p, people, won, draw)
        if p in rated and (draw or (win and lose)): _new_skill(v, g, p, rated, was, won, draw, win, lose)
        r.value = v


def _gate(u: M.User = Depends(current_user), db: Session = Depends(get_db)) -> M.User:
    if not _on(db, u, "gameHistory"): raise HTTPException(404, "Not available")
    return u


@router.get("/me/games/history")
def history(u: M.User = Depends(_gate), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, u.id)); v = (r.value if r else None) or {}
    from .chat_games import REG, SAME_SWITCH
    games: dict[str, dict] = {}; name = lambda k: (REG.get(k) or {}).get("name") or OWN.get(k) or k   # noqa: E731
    for k, c in (v.get("g") or {}).items():                                      # two and four phones: one game to people
        k = SAME_SWITCH.get(k, k); o = games.setdefault(k, {"game": k, "name": name(k), "played": 0, "won": 0, "drawn": 0})
        o["played"] += sum(c.values()); o["won"] += c.get("won", 0); o["drawn"] += c.get("draw", 0)
    return {"games": sorted(games.values(), key=lambda x: -x["played"]), "last": [{**m, "name": name(m["game"])} for m in v.get("last") or []]}


@router.delete("/me/games/history")
def forget(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, u.id), with_for_update=True)      # no switch: what is kept about a person can always be deleted
    if r: db.delete(r); db.commit()
    return {"ok": True}
