"""R167.13 VibeLink (owner, 5 Dec): a temporary, permission-controlled connection. I make a link code for somebody I'm not connected to (a seller,
a host, a stranger at an event); whoever uses it gets a 1:1 Hush chat with me that ends at the time I chose and allows only what I chose.
features.vibeLink, OFF; who may use it and a person's own off: feature_center.may. Not a friendship: nobody is added anywhere.
Codes are kept keyed (hmac), work once, are taken back any time; one answer for every refusal; tries limited per person and per address.
The chat carries state "_link": {until, files, by}. From `until` on nothing new goes in (routes_chat.check_can_send asks); without
`files` only words go in. Blocks, leaving and the PIN lock apply as in every chat.
  POST /vibe-link {hours 1..168, files}   -> {code, until}      DELETE /vibe-link   take it back      POST /vibe-link/use {code} -> the chat"""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import audit, current_user

BASE["features"].setdefault("vibeLink", False); META["vibeLink"] = ("hush", "vibeloop2", "normal", [])
router = APIRouter(tags=["vibe-link"])
NS, MINE, CODE_TTL, ALPHABET, LEN = "vibelink", "vibelink_of", 86_400_000, "23456789ABCDEFGHJKMNPQRSTVWXYZ", 10
GONE = "This link isn't valid any more"


def _h(code: str) -> str:
    from .hmac_keys import mac
    return mac("vibelink", code.encode(), 40)
def _clean(code: str) -> str: return "".join(c for c in (code or "").upper() if c in ALPHABET)[:LEN]


def _on(db: Session, u: M.User):
    from .feature_center import may
    if not may(db, u, "vibeLink"): raise HTTPException(404, "Not available")


def _drop(db: Session, uid: str):
    if (p := db.get(M.KV, (MINE, uid))):
        if (k := db.get(M.KV, (NS, (p.value or {}).get("h", "")))): db.delete(k)
        db.delete(p)


class LinkIn(BaseModel): hours: int = Field(ge=1, le=168); files: bool = False


@router.post("/vibe-link")
def make(b: LinkIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .routes_trust import is_teen, assert_not_restricted
    assert_not_restricted(u)
    if is_teen(u): raise HTTPException(403, "Links to people you don't know are for adults")
    import secrets
    _drop(db, u.id); db.flush(); code = "".join(secrets.choice(ALPHABET) for _ in range(LEN)); until = M.now_ms() + CODE_TTL
    db.add(M.KV(ns=NS, key=_h(code), value={"owner": u.id, "until": until, "hours": b.hours, "files": b.files}))
    db.add(M.KV(ns=MINE, key=u.id, value={"h": _h(code), "until": until})); audit(db, u.handle, "vibelink.make", f"{b.hours}h files={b.files}"); db.commit()
    return {"code": code, "until": until}


@router.post("/vibe-link/{cid}/end")
def end_now(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The link's maker ends it early, in that chat only. Always possible (also with the switch off)."""
    c = db.get(M.Conv, cid, with_for_update=True)
    link = (c.state or {}).get("_link") if c else None
    if not c or u.id not in (c.members or []) or not isinstance(link, dict) or link.get("by") != u.id: raise HTTPException(404, "Not found")
    st = {k: (dict(x) if isinstance(x, dict) else x) for k, x in c.state.items()}; st["_link"]["until"] = min(link.get("until", 0), M.now_ms()); c.state = st
    audit(db, u.handle, "vibelink.end", cid); db.commit(); return {"ended": True}


@router.delete("/vibe-link")
def take_back(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _drop(db, u.id); db.commit(); return {"ok": True}


class UseIn(BaseModel): code: str = Field(min_length=4, max_length=24)


@router.post("/vibe-link/use")
def use(b: UseIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .ratelimit import limiter, _deny, client_ip
    if retry := limiter.hit(f"vibelink:{u.id}", 20, 600): _deny(retry)
    if retry := limiter.hit(f"vibelink-ip:{client_ip(req)}", 100, 600): _deny(retry)
    c_ = _clean(b.code); k = db.get(M.KV, (NS, _h(c_)), with_for_update=True) if len(c_) == LEN else None
    v = (k.value or {}) if k else {}; owner = db.get(M.User, v.get("owner") or "")
    from .leaving import gone_for
    from .v2common import blocked_between
    from .feature_center import may
    from .routes_trust import is_teen
    if not k or v.get("until", 0) < M.now_ms() or not owner or owner.id == u.id or gone_for(None, owner) or blocked_between(db, u.id, owner.id) or not may(db, owner, "vibeLink") or is_teen(u):
        db.rollback(); raise HTTPException(404, GONE)
    from .routes_chat import pair_key, set_state, conv_json
    pk = pair_key(u.id, owner.id); c = db.scalar(select(M.Conv).where(M.Conv.pair_key == pk))
    link = {"until": M.now_ms() + int(v["hours"]) * 3_600_000, "files": bool(v.get("files")), "by": owner.id}
    fresh = c is None
    if fresh:
        c = M.Conv(title="", group=False, members=[owner.id, u.id], created_by=owner.id, state={owner.id: {}, u.id: {}}, pair_key=pk, module="hush"); db.add(c); db.flush()
    if fresh or _needs_link(db, u, owner):      # an existing chat they could already write in stays as it was: a link only ever adds, never narrows
        st = {k2: (dict(x) if isinstance(x, dict) else x) for k2, x in (c.state or {}).items()}; st["_link"] = link; c.state = st
    _drop(db, owner.id); audit(db, u.handle, "vibelink.use", owner.id); db.commit()
    return conv_json(db, c, u)


def _needs_link(db: Session, a: M.User, b: M.User) -> bool:
    """Would one of them be refused writing to the other without the link (a "nobody" setting, not friends)?"""
    from .v2common import are_friends, prof
    return not are_friends(db, a.id, b.id) and "nobody" in (prof(a)["who_can_message"], prof(b)["who_can_message"])


def link_refuses(db: Session, c: M.Conv, uid: str, attachment: bool) -> str | None:
    """For check_can_send: the reason a linked chat takes nothing new, or None. Friends are never limited by a link."""
    link = (c.state or {}).get("_link")
    if not isinstance(link, dict) or c.group: return None
    from .v2common import are_friends
    other = next((i for i in c.members if i != uid), None)
    if other and are_friends(db, uid, other): return None
    if link.get("until", 0) <= M.now_ms(): return "This link has ended"
    if attachment and not link.get("files"): return "Only words in this chat"
    return None
