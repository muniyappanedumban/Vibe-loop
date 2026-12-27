"""R77 (owner: the new 16 games) on the EXISTING game_sessions and registry (chat_games). Server half of first-playable:
  POST   /games/{gid}/tick {seq, m}             realtime games: fanned out over WS as game.tick {gid, seq, from, m}; never stored;
                                                 m ≤ 512 bytes (chat_games.clean_move shape); ~20/s per player (bucket game_tick)
  PUT    /games/{gid}/snapshot {version, state}  realtime games: the host (players[0]) saves the state a reconnecting phone catches up from
  POST   /games/match {game}                     → {status: "waiting"} or the new session (no chat: its players are its members)
  GET    /games/match/{game}                     the open game I was last paired into, or whether I still wait (features.gameMatch, OFF)
  DELETE /games/match/{game}                     leave the queue
Matching: same game, the game's switch open for both (admin + their own), never across a block or a leaving account, teens only with
teens; a wait older than 2 minutes is dropped. Matched sessions carry no words between strangers. Rewards/tournaments: NOT here (R76
waits for the owner's legal check)."""
import json
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import and_, delete, or_, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import chat_games as G
from .security import current_user

router = APIRouter()
QNS, WAIT_MS, TICK_BYTES, SNAP_BYTES = "gmatchq", 120_000, 512, 32_000
FOUND, FOUND_MS = "gmatched", 24 * 3600_000   # person:game -> the last one they were paired into: one lookup finds it again
G.BASE["features"].setdefault("gameMatch", False)   # pairing people who do not know each other has its own switch


class TickIn(BaseModel): seq: int = Field(ge=0, le=2**31); m: dict


@router.post("/games/{gid}/tick")
def tick(gid: str, b: TickIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ratelimit import enforce_write, client_ip
    enforce_write("game_tick", u.id, client_ip(req))
    event = isinstance(b.m.get("v"), list); G._on(db, u); g = G._get(db, gid, u); G._game_on(db, u, g.game)
    plays = G.refereed(g) and hasattr(G.REFEREES[g.game], "play"); ref = event and G.refereed(g) and not plays      # plays: the server moves everybody, the phones only steer
    if ref: g = db.get(M.GameSession, gid, with_for_update=True, populate_existing=True)          # badminton: only events are judged, where a player stands is not stored
    if ref and not g: raise HTTPException(404, "Game not found")
    if G.play(g.game) != "realtime": raise HTTPException(400, "This game moves in turns")
    if g.status != "open": raise HTTPException(409, "This game is over")
    if u.id not in g.players: raise HTTPException(403, "Join the game first")
    if len(g.players) < G.min_players(g.game): raise HTTPException(409, "Waiting for more players")
    m = G.clean_move(b.m)
    if any(isinstance(v, str) for v in m.values()): raise HTTPException(400, "A tick carries numbers only")
    if len(json.dumps(m)) > TICK_BYTES: raise HTTPException(400, "A tick is too big")
    from .realtime import publish
    if plays:
        players = list(g.players); see = _play(db, g, u.id, m.get("i")); publish([p for p in players if p != u.id], {"type": "game.tick", "gid": gid, "seq": b.seq, "from": u.id, "m": {"s": see}})
        return {"ok": True, "s": see}
    if ref: _referee(db, g, u, m)
    publish([p for p in g.players if p != u.id], {"type": "game.tick", "gid": g.id, "seq": b.seq, "from": u.id, "m": m})
    return {"ok": True}


_CAS = """if (redis.call('GET', KEYS[1]) or '') == ARGV[1] then redis.call('SET', KEYS[1], ARGV[2], 'PX', 3600000) return 1 end return 0"""


def _play(db: Session, g: M.GameSession, uid: str, i) -> list[int]:
    """One message of a match that the server plays. With REDIS_URL the running match is in Redis, where every process changes the same copy (only when
    nobody changed it meanwhile); the database gets it every few seconds and at once for a goal, a half or the end (football_ref: `save`). Redis lost the
    match: it goes on from the database. Redis doesn't answer: the match waits, it never goes on in two places. Without REDIS_URL: the database, every time."""
    from .cache import cache
    from .server_bridge import bridge
    R = G.REFEREES[g.game]; now = M.now_ms
    newer = lambda raw, st: json.loads(raw) if raw and json.loads(raw)["ref"]["n"] >= st["ref"]["n"] else st      # noqa: E731
    try:
        if not cache.url or bridge.active():      # several servers, each with its own Redis: only the database is one copy. What our Redis knew better goes on from there
            g = _locked(db, g.id)
            try: raw = cache._redis().get("vl:gm:" + g.id) if cache.url else None
            except Exception: raw = None
            st, see = R.play(newer(raw, g.state), uid, i, now()); _save(db, g, st); return see
        for _ in range(10):
            try: raw = cache._redis().get("vl:gm:" + g.id)
            except Exception: raise HTTPException(503, "The match waits for a moment")
            was = newer(raw, g.state); st, see = R.play(was, uid, i, now())
            try: mine = cache._redis().eval(_CAS, 1, "vl:gm:" + g.id, raw or "", json.dumps(st))
            except Exception: raise HTTPException(503, "The match waits for a moment")
            if mine: break
            if not raw: db.refresh(g)
        else: raise HTTPException(503, "The match waits for a moment")
    except G._GR.Illegal as e: raise HTTPException(422, str(e))
    if st.get("result") or st["ref"]["save"] != was["ref"]["save"]: _save(db, _locked(db, g.id), st)
    return see


def to_database() -> int:
    """Another server has appeared (server_bridge): the matches that run in this server's Redis are written down, so that it goes on from the same moment."""
    from .cache import cache
    from .db import SessionLocal
    if not cache.url: return 0
    n = 0
    for k in cache._redis().scan_iter("vl:gm:*", count=500):
        raw = cache._redis().get(k)
        if not raw: continue
        with SessionLocal() as db:
            try: _save(db, _locked(db, k.decode()[6:]), json.loads(raw)); n += 1
            except HTTPException: db.rollback()      # over already
    return n


def _locked(db: Session, gid: str) -> M.GameSession:
    g = db.get(M.GameSession, gid, with_for_update=True, populate_existing=True)
    if not g or g.status != "open": raise HTTPException(409, "This game is over")
    return g


def _save(db: Session, g: M.GameSession, st: dict) -> None:
    if st["ref"]["n"] <= g.state["ref"]["n"]: db.commit(); return           # a slower process: a later copy is already there
    if st.get("result"): g.version += 1
    _keep(db, g, st)


def _referee(db: Session, g: M.GameSession, u: M.User, m: dict) -> None:
    """A competition match: the event counts (and reaches the other phone) only when it can have happened. The same event sent again is passed on again."""
    n = m.get("n"); seen = (g.state or {}).get("ref") or {}
    if isinstance(n, bool) or not isinstance(n, int): raise HTTPException(400, "Not an event of this game")
    if n < seen.get("n", 0): raise HTTPException(409, "That was already answered")
    if n == seen.get("n"):
        if seen.get("by") != u.id or seen.get("v") != m["v"]: raise HTTPException(409, "That was already answered")
        return
    try: st = G.REFEREES[g.game].check(dict(g.state), u.id, n, m["v"], M.now_ms())
    except G._GR.Illegal as e: raise HTTPException(422, str(e))
    g.version += 1; _keep(db, g, st)


def _keep(db: Session, g: M.GameSession, st: dict) -> None:
    """Stores a competition match; a result is signed and moves the competition on."""
    res = st.get("result")
    if res: g.status = "done"; st["result"] = {**res, "sig": G._GR.sign_result(g.id, g.version, res)}
    g.state = st
    if res:
        db.flush()
        from . import competitions; competitions.on_result(db, g)
    db.commit()
    if res: G._tell(db, g)


class SnapIn(BaseModel): version: int = Field(ge=0); state: dict


_ID = __import__("re").compile(r"^[A-Za-z0-9_-]{1,24}$")


def plain(v, depth: int = 0) -> bool:
    """A saved game state is numbers, yes/no, lists and objects of those, and short id-like words only (no free text: matched players are
    strangers). Bounded depth; NaN/Infinity are refused by the caller's json.dumps."""
    if depth > 8: return False
    if v is None or isinstance(v, bool) or isinstance(v, (int, float)): return True
    if isinstance(v, str): return bool(_ID.match(v))
    if isinstance(v, list): return len(v) <= 400 and all(plain(x, depth + 1) for x in v)
    if isinstance(v, dict): return len(v) <= 100 and all(isinstance(k, str) and _ID.match(k) and plain(x, depth + 1) for k, x in v.items())
    return False


@router.put("/games/{gid}/snapshot")
def snapshot(gid: str, b: SnapIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    G._on(db, u); g = G._get(db, gid, u, lock=True); G._game_on(db, u, g.game)
    if G.play(g.game) != "realtime" or G.judged(g.game) or G.refereed(g) or g.game in G.LG.KINDS: raise HTTPException(400, "The server keeps this game's state")
    if g.status != "open": raise HTTPException(409, "This game is over")
    if not g.players or g.players[0] != u.id: raise HTTPException(403, "Only the host saves the game")
    if b.version != g.version: raise HTTPException(409, "Someone changed the game first")
    try: raw = json.dumps(b.state, allow_nan=False)
    except ValueError: raise HTTPException(400, "The saved state holds numbers that aren't numbers")
    if len(raw) > SNAP_BYTES: raise HTTPException(400, "The saved state is too big")
    if not plain(b.state): raise HTTPException(400, "The saved state holds numbers and short names only")
    g.state = {**(g.state or {}), "snap": b.state}; g.version += 1; g.expires_at = max(g.expires_at, M.now_ms() + 3600_000)
    db.commit(); G._tell(db, g); return G.game_json(g, u)


class MatchIn(BaseModel):
    game: str = Field(min_length=2, max_length=30)
    more: bool = False      # I am waiting already: look again (people who wait longer may meet anybody)


def _at():
    """value.at as a BIGINT (milliseconds don't fit Postgres' INTEGER)."""
    from sqlalchemy import BigInteger, cast
    return cast(M.KV.value["at"].as_string(), BigInteger)


def sweep(db: Session) -> int:
    """From the purge loop (not from requests): waits older than 2 minutes go; rows another request holds are skipped."""
    keys = db.execute(select(M.KV.ns, M.KV.key).where(or_(and_(M.KV.ns == QNS, _at() < M.now_ms() - WAIT_MS), and_(M.KV.ns == FOUND, _at() < M.now_ms() - FOUND_MS))).with_for_update(skip_locked=True).limit(500)).all()
    for ns in (QNS, FOUND):
        mine = [k for n, k in keys if n == ns]
        if mine: db.execute(delete(M.KV).where(M.KV.ns == ns, M.KV.key.in_(mine)))
    db.commit(); return len(keys)


def _band(db: Session, u: M.User) -> str | None:
    """Strangers are matched within one band, decided now (not when they queued). Unknown age → no matching with strangers."""
    from .adult import is_minor, is_known_adult
    return "teen" if is_minor(u) else "adult" if is_known_adult(u) else None


def _insert_ignore(db: Session, ns: str, key: str, value: dict):
    from sqlalchemy.dialects import postgresql, sqlite
    ins = (postgresql if db.bind.dialect.name == "postgresql" else sqlite).insert
    db.execute(ins(M.KV).values(ns=ns, key=key, value=value).on_conflict_do_nothing())


def _match_on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "gameMatch"): raise HTTPException(403, "Finding a player isn't available right now")


@router.get("/games/match/{game}")
def matched(game: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .v2common import blocked_between
    from .leaving import gone_for
    G._on(db, u); G._game_on(db, u, game); _match_on(db, u)
    f = db.get(M.KV, (FOUND, f"{u.id}:{game}")); g = db.get(M.GameSession, f.value["gid"]) if f else None
    if g and g.game == game and g.status == "open" and g.expires_at > M.now_ms() and u.id in (g.players or []) \
       and not any(blocked_between(db, u.id, p) or gone_for(u, db.get(M.User, p)) for p in G.humans(g) if p != u.id):   # as in join: never offered across a block, nor with somebody gone
        return {"status": "matched", "game": G.game_json(g, u)}
    w = db.get(M.KV, (QNS, u.id)); v = (w.value or {}) if w else {}
    return {"status": "waiting" if v.get("game") == game and M.now_ms() - int(v.get("at", 0)) <= WAIT_MS else "none"}


@router.post("/games/match")
def match(b: MatchIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """One queue row per PERSON (key = their id; the game in it), locked first: a second request of theirs while one is matching gets 409,
    so nobody lands in two games. Mates are taken longest-waiting first under SKIP LOCKED, each re-checked after the lock."""
    from sqlalchemy.exc import OperationalError
    from .ratelimit import enforce_write, client_ip
    from .v2common import blocked_between
    from .leaving import gone_for
    enforce_write("game_match", u.id, client_ip(req))
    G._on(db, u); G._game_on(db, u, b.game); _match_on(db, u)
    if b.game not in G.REG: raise HTTPException(404, "No such game")
    band = _band(db, u)
    if band is None: raise HTTPException(403, "Add your date of birth to play with new people")
    need = max(2, G.min_players(b.game)); now = M.now_ms()
    if not b.more: _insert_ignore(db, QNS, u.id, {"game": b.game, "at": now})
    try: me = db.get(M.KV, (QNS, u.id), with_for_update={"nowait": True}, populate_existing=True)
    except OperationalError:
        db.rollback(); raise HTTPException(409, "Still matching your last request")
    if b.more and (not me or (me.value or {}).get("game") != b.game):      # paired meanwhile, or no longer waiting
        db.commit(); return matched(b.game, u, db)
    if not me: raise HTTPException(409, "Still matching your last request")
    db.query(M.KV).filter(M.KV.ns == FOUND, M.KV.key == f"{u.id}:{b.game}").delete(synchronize_session=False)   # a new search: the old game is no longer the one to go back to (my waiting row is locked, so nobody pairs me meanwhile)
    if (me.value or {}).get("game") != b.game or now - int((me.value or {}).get("at", 0)) > WAIT_MS: me.value = {"game": b.game, "at": now}                 # one wait per person: the newest game
    from . import game_history as H
    from .realtime import feature
    level = H.skill(db, u.id, b.game) if feature(db, u, "gameSkill") else None; waited = now - int(me.value["at"])
    if me.value.get("s") != level: me.value = {**me.value, "s": level}
    rows = db.scalars(select(M.KV).where(M.KV.ns == QNS, M.KV.key != u.id, M.KV.value["game"].as_string() == b.game)
                      .order_by(_at()).with_for_update(skip_locked=True).limit(50)).all()
    mates: list[M.KV] = []
    for r in rows:
        other = r.key; o = db.get(M.User, other)
        if now - int((r.value or {}).get("at", 0)) > WAIT_MS: continue                                   # stale: the sweep removes it
        if not o or o.suspended or _band(db, o) != band or blocked_between(db, u.id, other) or gone_for(u, o) or not G.game_open(db, o, b.game): continue
        if any(blocked_between(db, other, x.key) or gone_for(o, db.get(M.User, x.key)) for x in mates): continue
        theirs = (r.value or {}).get("s")
        if level is not None and theirs is not None and not H.near(level, int(theirs), max(waited, now - int(r.value["at"]))): continue
        mates.append(r)
        if len(mates) + 1 >= need: break
    if len(mates) + 1 < need:
        db.commit(); return {"status": "waiting", "waitSec": WAIT_MS // 1000}
    players = [r.key for r in mates] + [u.id]   # the longest waiting is host
    for r in [*mates, me]: db.delete(r)
    st = G.new_state(b.game, players) if G.judged(b.game) else {"log": []} if G.play(b.game) == "turn" else {"snap": {}}
    g = M.GameSession(conv_id=f"{G.MATCH}{M.nid('mq')}"[:40], game=b.game, players=players, state=st, turn=players[0], created_by=players[0],
                      expires_at=now + 2 * 3600_000)
    db.add(g); db.flush()
    for p in players: db.merge(M.KV(ns=FOUND, key=f"{p}:{b.game}", value={"gid": g.id, "at": now}))
    db.commit(); G._tell(db, g); return {"status": "matched", "game": G.game_json(g, u)}


@router.delete("/games/match/{game}")
def unmatch(game: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    db.query(M.KV).filter(M.KV.ns == QNS, M.KV.key == u.id, M.KV.value["game"].as_string() == game).delete(synchronize_session=False); db.commit()   # a search for another game started meanwhile goes on
    return {"status": "left"}


class SoloIn(BaseModel): game: str = Field(pattern="^chess$")   # owner: one level (the hardest), not chosen and not shown; an old "level" is ignored


@router.post("/games/computer")
def vs_computer(b: SoloIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A chess game against the server's own computer player (game_rules.chess_ai). The person plays white and moves first."""
    from .ratelimit import enforce_write, client_ip
    enforce_write("game_match", u.id, client_ip(req))
    G._on(db, u); G._game_on(db, u, b.game)
    if not G.judged(b.game): raise HTTPException(404, "No computer player for this game yet")
    db.get(M.User, u.id, with_for_update=True)        # one start at a time per person: two taps can't make two games
    open_ = db.scalar(select(M.GameSession).where(M.GameSession.created_by == u.id, M.GameSession.conv_id.like(f"{G.SOLO}%"),
                                                  M.GameSession.status == "open", M.GameSession.expires_at > M.now_ms()).order_by(M.GameSession.at.desc()).limit(1))
    if open_ is not None and open_.game != b.game: raise HTTPException(409, "Finish your other game against the computer first")   # never hand back a different game (vibeloop5)
    if open_ is not None:
        db.commit()
        if open_.turn == G.CPU.rstrip(":"): G.cpu_reply(open_.id); db.refresh(open_)      # the server stopped while the computer was thinking
        return G.game_json(open_, u)   # vibeloop7: an app that lost the id resumes its open game (was 409 for up to 24 h)
    players = [u.id, G.CPU.rstrip(":")]
    g = M.GameSession(conv_id=f"{G.SOLO}{M.nid('sq')}"[:40], game=b.game, players=players, state=G.new_state(b.game, players), turn=u.id,
                      created_by=u.id, expires_at=M.now_ms() + 24 * 3600_000)
    db.add(g); db.commit(); return G.game_json(g, u)
