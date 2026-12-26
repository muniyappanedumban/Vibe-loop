"""Three small server parts of the live engines "city" (owner 26 Dec 2026), all switches OFF. Nothing here is a second live, call or follower list:

  frame call.glass {callId, w, p}        One window: lines on the glass, passed on inside a running call and never stored (calls.py hands it over)
  POST /live/{lid}/street {townId|null}  Street stage: the host says yes, "this live is for my Hood", or takes it back
  GET  /live/street                      the lives of my own Hoods whose host said so. The Hood's name only, never a place
  GET  /me/fans-river                    Fan river: the real number of followers, and the names of those who said yes
  GET|PUT /fans/{uid}/name {yes}         a follower's own yes to being named to this one person"""
import functools
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .ratelimit import write_limit
from .security import current_user

FAN, MOST, NAMES = "fanname", 40, 60
router = APIRouter(tags=["live-engines"])

def _on(db: Session, u: M.User, key: str) -> bool:
    from . import feature_center as FC
    from .realtime import feature
    return feature(db, u, key) is True and FC.may(db, u, key)
def _need(db: Session, u: M.User, key: str) -> None:
    if not _on(db, u, key): raise HTTPException(404, "Not available")

# ---------------------------------------------------------------- one window
def glass(db: Session, u: M.User, t: str, msg: dict, c: M.Call, peer: str) -> dict | None:
    from .realtime import err, publish
    if not _on(db, u, "callWindow"): return err("disabled", "Not enabled", t)
    if c.status != "answered": return err("bad_state", f"Call is {c.status}", t)
    p, w = msg.get("p"), msg.get("w"); num = lambda n: isinstance(n, (int, float)) and not isinstance(n, bool) and 0 <= n <= 1
    if w not in ("open", "line") or (w == "line" and not (isinstance(p, list) and 1 <= len(p) <= MOST and all(isinstance(q, list) and len(q) == 2 and all(map(num, q)) for q in p))): return err("bad_request", "Not a line", t)
    o = db.get(M.User, peer)
    if not o or not _on(db, o, "callWindow"): return err("peer_off", "They don't have the window", t)
    publish([peer], {"type": "call.glass", "callId": c.id, "from": u.id, "w": w, **({"p": [[round(a, 4) for a in q] for q in p], "id": str(msg.get("id", ""))[:12]} if w == "line" else {})})

# ---------------------------------------------------------------- street stage
@functools.lru_cache(maxsize=2000)
def _clean(title: str) -> bool:
    """The same word check as for other texts that reach people who didn't ask for them. Asked at the host's yes and at every showing."""
    from .routes_meetings import check_words
    try: check_words(title); return True
    except HTTPException: return False
class Street(BaseModel): townId: str | None = Field(None, max_length=40)
@router.post("/live/{lid}/street")
def street(lid: str, b: Street, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Only the host, only a live everybody may watch, only a Hood they are in. Taking it back always works."""
    from .hood_rooms import member
    from .routes_live import _host_live, _state
    if b.townId: _need(db, u, "streetStage")
    v = _host_live(db, lid, u)
    if b.townId and v.audience != "everyone": raise HTTPException(409, "Only a live for everybody can stand on the street stage")
    if b.townId and not _clean(v.title): raise HTTPException(422, "Please change the title of this live first: no links, numbers or hurtful words on the street stage")
    if b.townId and not member(db, b.townId, u.id): raise HTTPException(404, "Hood not found")
    r = _state(db, "live_mod", lid); m = dict(r.value or {}); m.pop("street", None); r.value = {**m, **({"street": b.townId} if b.townId else {})}; db.commit(); return {"townId": b.townId}

@router.get("/live/street")
def streets(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """hoods: mine, for the host's choice. mine: my own running live and its Hood."""
    _need(db, u, "streetStage")
    from .leaving import gone_for
    from .routes_live import _may_watch
    hoods = {t.id: t.name for t in db.scalars(select(M.Town).join(M.TownMember, M.TownMember.town_id == M.Town.id).where(M.TownMember.user_id == u.id, M.Town.suspended.is_(False)).order_by(M.Town.name).limit(50))}
    rows = db.execute(select(M.LiveEvent, M.KV.value).join(M.KV, (M.KV.ns == "live_mod") & (M.KV.key == M.LiveEvent.id)).where(M.LiveEvent.status == "live", M.LiveEvent.audience == "everyone", M.KV.value["street"].as_string().in_(list(hoods) or [""])).order_by(M.LiveEvent.started_at.desc()).limit(30)).all()
    hosts = {h.id: h for h in db.scalars(select(M.User).where(M.User.id.in_([v.author_id for v, _ in rows] or [""])))}; sums = {r.key: r.value or {} for r in db.scalars(select(M.KV).where(M.KV.ns == "live_react", M.KV.key.in_([v.id for v, _ in rows] or [""])))}
    here = {(a, b) for a, b in db.execute(select(M.TownMember.town_id, M.TownMember.user_id).where(M.TownMember.town_id.in_(list(hoods) or [""]), M.TownMember.user_id.in_(list(hosts) or [""])))}
    out = []
    for v, m in rows:
        h = hosts.get(v.author_id)
        if gone_for(u, h) or not _clean(v.title) or u.id in (m.get("removed") or []) or (m["street"], h.id) not in here: continue      # a host who left the Hood is no longer its show
        try: _may_watch(db, v, u)
        except HTTPException: continue
        out.append({"id": v.id, "title": v.title, "host": h.name, "hood": hoods[m["street"]], "lights": sum(int(n) for n in sums.get(v.id, {}).values() if isinstance(n, int)), "mine": h.id == u.id})
    own = db.scalar(select(M.LiveEvent).where(M.LiveEvent.author_id == u.id, M.LiveEvent.status == "live", M.LiveEvent.audience == "everyone").limit(1)); mod = db.get(M.KV, ("live_mod", own.id)) if own else None
    return {"shows": out, "hoods": [{"id": i, "name": n} for i, n in hoods.items()], "mine": {"id": own.id, "townId": ((mod.value if mod else None) or {}).get("street")} if own else None}

# ---------------------------------------------------------------- fan river
def _follows(db: Session, a: str, b: str) -> bool: return db.get(M.Edge, (a, "follow", b)) is not None
def _said(db: Session, a: str, b: str) -> bool:
    """A yes belongs to the following it was given in: who left and came back is asked anew."""
    r, e = db.get(M.KV, (FAN, f"{a}:{b}")), db.get(M.Edge, (a, "follow", b)); return bool(r and e and (r.value or {}).get("at", 0) >= e.at)
@router.get("/me/fans-river")
def river(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The number is the one of the profile. A name only with the follower's own yes, while they still follow and nobody blocked the other."""
    _need(db, u, "fanRiver")
    from .follow_lists import _shown, number
    from .leaving import gone_for
    rule = _shown(u.id, "followers", u.id)
    said = db.scalars(select(M.User).join(M.Edge, rule[0]).join(M.KV, (M.KV.ns == FAN) & (M.KV.key == M.User.id + ":" + u.id)).where(*rule[1:]).order_by(M.User.name, M.User.id).limit(NAMES * 3)).all()
    return {"fans": number(db, u.id, "followers", u.id), "names": [p.name for p in said if p.name and not gone_for(u, p) and _said(db, p.id, u.id) and _on(db, p, "fanRiver")][:NAMES]}

@router.get("/fans/{uid}/name")
def named(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return {"available": uid != u.id and _on(db, u, "fanRiver") and _follows(db, u.id, uid), "yes": _said(db, u.id, uid)}
class Yes(BaseModel): yes: bool
@router.put("/fans/{uid}/name")
def name_me(uid: str, b: Yes, u: M.User = Depends(write_limit("shared_board")), db: Session = Depends(get_db)):
    """Taking it back always works, also with the switch OFF."""
    from .leaving import gone_for
    from .v2common import blocked_between
    r = db.get(M.KV, (FAN, f"{u.id}:{uid}"))
    if not b.yes:
        if r: db.delete(r); db.commit()
        return {"yes": False}
    _need(db, u, "fanRiver"); o = db.get(M.User, uid)
    if not o or o.id == u.id or o.suspended or gone_for(u, o) or blocked_between(db, u.id, o.id) or not _follows(db, u.id, o.id): raise HTTPException(404, "Not found")
    if not _said(db, u.id, uid): db.merge(M.KV(ns=FAN, key=f"{u.id}:{uid}", value={"at": M.now_ms()})); db.commit()
    return {"yes": True}
