"""Elder Mode (owner 16 Dec, yes to the preview page): LoopVib with four big buttons, for a person who wants only that. Switch elderMode, OFF.

  GET /me/elder          my choices, my four people, what is new, and the emergency number
  PUT /me/elder          {on, big, aloud, people: [{id, label}], later}: my own choice only; nobody can switch it on for me
  GET /me/elder/photos   the newest photos in my chats that I may still see (never from a locked chat)

It extends the simple app and RAJI's own elderMode setting (slower voice): nothing is removed, and the full app is one tap away.
Offered by itself only where the admin allows it (elder.offerOver60), only to somebody whose own birth date says 60 or more, and once."""
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .chat_story_extras import may_read, need
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .security import audit, current_user
from .user_app import setting

BASE["features"].setdefault("elderMode", False); META.setdefault("elderMode", ("both", "vibeloop2", "normal", []))
router = APIRouter(tags=["elder"])
NS, FOUR, OFFER_AGE = "elder", 4, 60
NEW = {"on": False, "big": True, "aloud": True, "people": [], "later": False}

def mine_of(db: Session, uid: str) -> dict:
    r = db.get(M.KV, (NS, uid)); return {**NEW, **(r.value if r and isinstance(r.value, dict) else {})}

def number(db: Session) -> str:
    n = str(setting(db, "elder.emergency") or "").strip(); return n if re.fullmatch(r"\d{3,5}", n) else "112"

def _chats(db: Session, u: M.User) -> dict[str, str]:
    """Person -> our 1:1 chat. Only people I already talk to can be on the call page; a request is not one yet."""
    from .leaving import blocked_between
    from .routes_chat import mine
    out = {}
    for c in db.scalars(select(M.Conv).where(mine(db, u), M.Conv.group == False)).all():  # noqa: E712
        other = next((m for m in c.members or [] if m != u.id), None)
        if other and not ((c.state or {}).get(u.id) or {}).get("request"): out.setdefault(other, c.id)
    return {p: c for p, c in out.items() if not blocked_between(db, u.id, p)}

def _out(db: Session, u: M.User) -> dict:
    from .leaving import gone_for
    from .routes_trust import age_of
    from .adult import birth_of
    v = mine_of(db, u.id); chats = _chats(db, u) if v["people"] else {}; people = []
    for p in v["people"]:
        o = db.get(M.User, p["id"]) if p.get("id") in chats else None
        if not gone_for(u, o): people.append({"id": o.id, "name": o.name, "handle": o.handle, "hue": o.hue, "label": p.get("label") or "", "convId": chats[o.id]})
    b = birth_of(u); old = bool(b) and (age_of(b) or 0) >= OFFER_AGE
    return {"on": v["on"], "big": v["big"], "aloud": v["aloud"], "people": people, "emergency": number(db), "offer": bool(setting(db, "elder.offerOver60")) and old and not v["on"] and not v["later"]}

@router.get("/me/elder")
def get_mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "elderMode"); return _out(db, u)

class Person(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=40); label: str = Field(default="", max_length=20)

class ElderIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    on: bool | None = None; big: bool | None = None; aloud: bool | None = None; later: bool | None = None; people: list[Person] | None = Field(default=None, max_length=FOUR)

@router.put("/me/elder")
def put_mine(b: ElderIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "elderMode"); row = kv_lock(db, NS, u.id, {}); v = {**NEW, **(row.value or {})}
    for k in ("on", "big", "aloud", "later"):
        if getattr(b, k) is not None: v[k] = getattr(b, k)
    if b.people is not None:
        chats = _chats(db, u); ids = [p.id for p in b.people]
        if len(set(ids)) != len(ids): raise HTTPException(422, "The same person is there twice")
        if any(i not in chats for i in ids): raise HTTPException(404, "Choose people you already chat with")
        v["people"] = [{"id": p.id, "label": p.label.strip()} for p in b.people]
    row.value = v
    if b.on is not None:      # RAJI speaks slower too, where this person has RAJI
        from . import rji_ai as R
        if R.on_for(db, u): r = kv_lock(db, R.NS, f"settings:{u.id}", {}); r.value = {**(r.value or {}), "elderMode": b.on}
        audit(db, u.handle, "elder.mode", "on" if b.on else "off")
    db.commit(); return _out(db, u)

@router.get("/me/elder/photos")
def photos(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import private_chats as PC
    from .routes_chat import mine, msg_json, visible
    need(db, u, "elderMode")
    convs = {c.id: c for c in db.scalars(select(M.Conv).where(mine(db, u))).all()}
    ok = [i for i, c in convs.items() if not PC.is_locked(db, u, c) and not ((c.state or {}).get(u.id) or {}).get("request")]; now = M.now_ms(); out = []; names = {}
    q = select(M.ChatMsg).where(M.ChatMsg.conv_id.in_(ok or [""]), M.ChatMsg.kind == "file", M.ChatMsg.attachment.isnot(None), M.ChatMsg.deleted == False,  # noqa: E712
                                func.coalesce(M.ChatMsg.attachment["kind"].as_string(), "") == "image", may_read(db, convs.values(), u.id))
    for m in db.scalars(q.order_by(M.ChatMsg.at.desc()).limit(200)).all():
        if not visible(m, u, now): continue
        j = msg_json(db, m, u); url = (j.get("attachment") or {}).get("url")
        if j.get("viewOnce") or not url: continue
        if m.sender not in names: s = db.get(M.User, m.sender); names[m.sender] = s.name if s else ""
        out.append({"id": m.id, "convId": m.conv_id, "url": url, "from": "" if m.sender == u.id else names[m.sender], "at": m.at})
        if len(out) >= 60: break
    return {"items": out}
