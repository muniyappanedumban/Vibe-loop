"""R77 (owner: the new 16 games) on the EXISTING game_sessions and registry (chat_games). Server half of first-playable:
  POST   /games/{gid}/tick {seq, m}             realtime games: fanned out over WS as game.tick {gid, seq, from, m}; never stored;
                                                 m ≤ 512 bytes (chat_games.clean_move shape); ~20/s per player (bucket game_tick)
  PUT    /games/{gid}/snapshot {version, state}  realtime games: the host (players[0]) saves the state a reconnecting phone catches up from
  POST   /games/match {game}                     → {status: "waiting"} or the new session (no chat: its players are its members)
  DELETE /games/match/{game}                     leave the queue
Matching: same game, the game's switch open for both (admin + their own), never across a block or a leaving account, teens only with
teens; a wait older than 2 minutes is dropped. Matched sessions carry no words between strangers. Rewards/tournaments: NOT here (R76
waits for the owner's legal check)."""
import json
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import chat_games as G
from .security import current_user

router = APIRouter()
QNS, WAIT_MS, TICK_BYTES, SNAP_BYTES = "gmatchq", 120_000, 512, 32_000


class TickIn(BaseModel): seq: int = Field(ge=0, le=2**31); m: dict


@router.post("/games/{gid}/tick")
def tick(gid: str, b: TickIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ratelimit import enforce_write, client_ip
    enforce_write("game_tick", u.id, client_ip(req))
    G._on(db, u); g = G._get(db, gid, u); G._game_on(db, u, g.game)
    if G.play(g.game) != "realtime": raise HTTPException(400, "This game moves in turns")
    if g.status != "open": raise HTTPException(409, "This game is over")
    if u.id not in g.players: raise HTTPException(403, "Join the game first")
    if len(g.players) < G.min_players(g.game): raise HTTPException(409, "Waiting for more players")
    m = G.clean_move(b.m)
    if any(isinstance(v, str) for v in m.values()): raise HTTPException(400, "A tick carries numbers only")
    if len(json.dumps(m)) > TICK_BYTES: raise HTTPException(400, "A tick is too big")
    from .realtime import publish
    publish([p for p in g.players if p != u.id], {"type": "game.tick", "gid": g.id, "seq": b.seq, "from": u.id, "m": m})
    return {"ok": True}


class SnapIn(BaseModel): version: int = Field(ge=0); state: dict


@router.put("/games/{gid}/snapshot")
def snapshot(gid: str, b: SnapIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    G._on(db, u); g = G._get(db, gid, u, lock=True); G._game_on(db, u, g.game)
    if G.play(g.game) != "realtime": raise HTTPException(400, "This game moves in turns")
    if g.status != "open": raise HTTPException(409, "This game is over")
    if not g.players or g.players[0] != u.id: raise HTTPException(403, "Only the host saves the game")
    if b.version != g.version: raise HTTPException(409, "Someone changed the game first")
    raw = json.dumps(b.state)
    if len(raw) > SNAP_BYTES: raise HTTPException(400, "The saved state is too big")
    if any(isinstance(v, str) and len(v) > 80 for v in b.state.values()): raise HTTPException(400, "The saved state holds no long text")
    g.state = {**(g.state or {}), "snap": b.state}; g.version += 1; g.expires_at = max(g.expires_at, M.now_ms() + 3600_000)
    db.commit(); G._tell(db, g); return G.game_json(g, u)


class MatchIn(BaseModel): game: str = Field(min_length=2, max_length=30)


def _band(db: Session, u: M.User) -> str:
    from .routes_trust import is_teen
    return "teen" if is_teen(u) else "adult"


@router.post("/games/match")
def match(b: MatchIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ratelimit import enforce_write, client_ip
    from .v2common import blocked_between
    from .leaving import gone_for
    enforce_write("game_match", u.id, client_ip(req))
    G._on(db, u); G._game_on(db, u, b.game)
    if b.game not in G.REG: raise HTTPException(404, "No such game")
    need = max(2, G.min_players(b.game)); now = M.now_ms(); band = _band(db, u)
    rows = db.scalars(select(M.KV).where(M.KV.ns == QNS, M.KV.key.like(f"{b.game}:%")).order_by(M.KV.key).with_for_update(skip_locked=True).limit(50)).all()
    mates = []
    for r in rows:
        v = r.value or {}; other = r.key.split(":", 1)[1]
        if now - int(v.get("at", 0)) > WAIT_MS: db.delete(r); continue
        if other == u.id or v.get("band") != band: continue
        o = db.get(M.User, other)
        if not o or o.suspended or blocked_between(db, u.id, other) or gone_for(u, o) or not G.game_open(db, o, b.game): continue
        if any(blocked_between(db, other, x.key.split(":", 1)[1]) for x in mates): continue
        mates.append(r)
        if len(mates) + 1 >= need: break
    if len(mates) + 1 < need:
        db.merge(M.KV(ns=QNS, key=f"{b.game}:{u.id}", value={"at": now, "band": band})); db.commit()
        return {"status": "waiting", "waitSec": WAIT_MS // 1000}
    players = [r.key.split(":", 1)[1] for r in mates] + [u.id]   # the longest waiting is host
    for r in mates: db.delete(r)
    db.query(M.KV).filter(M.KV.ns == QNS, M.KV.key == f"{b.game}:{u.id}").delete(synchronize_session=False)
    st = G.new_state(b.game, players) if G.judged(b.game) else {"log": []} if G.play(b.game) == "turn" else {"snap": {}}
    g = M.GameSession(conv_id=f"{G.MATCH}{M.nid('mq')}"[:40], game=b.game, players=players, state=st, turn=players[0], created_by=players[0],
                      expires_at=now + 2 * 3600_000)
    db.add(g); db.commit(); G._tell(db, g); return {"status": "matched", "game": G.game_json(g, u)}


@router.delete("/games/match/{game}")
def unmatch(game: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    db.query(M.KV).filter(M.KV.ns == QNS, M.KV.key == f"{game[:30]}:{u.id}").delete(synchronize_session=False); db.commit()
    return {"status": "left"}
