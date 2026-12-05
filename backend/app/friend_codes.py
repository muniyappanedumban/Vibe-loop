"""R164 L1181 Friend Code (features.friendCode, OFF): an optional, temporary code that adds me as a friend, for people I meet in person.
I make one (the earlier one stops), it works once, for 24 hours, and I can take it back. Whoever uses it becomes my friend at once: by
making the code I said yes. Codes can't be tried one after another (20 in 10 minutes per person). Only a hash of the code is kept.
  POST /me/friend-code          make one -> {code, until}      DELETE /me/friend-code   take it back (always possible)
  POST /friend-code/use {code} become friends"""
import hashlib, secrets
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import audit, current_user

BASE["features"].setdefault("friendCode", False); META["friendCode"] = ("hush", "vibeloop2", "normal", [])
router = APIRouter(tags=["friends"])
NS, MINE, TTL, ALPHABET, LEN = "friendcode", "friendcode_of", 86_400_000, "23456789ABCDEFGHJKMNPQRSTVWXYZ", 8
GONE = "This code isn't valid any more"


def _h(code: str) -> str:
    """Keyed (hmac_keys): a copy of the database alone can't turn the stored values back into live codes."""
    from .hmac_keys import mac
    return mac("friendcode", code.encode(), 40)
def _clean(code: str) -> str: return "".join(c for c in (code or "").upper() if c in ALPHABET)[:LEN]


def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "friendCode"): raise HTTPException(404, "Not available")


def _drop(db: Session, uid: str):
    if (p := db.get(M.KV, (MINE, uid))):
        if (k := db.get(M.KV, (NS, (p.value or {}).get("h", "")))): db.delete(k)
        db.delete(p)


@router.post("/me/friend-code")
def make(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); _drop(db, u.id); db.flush()
    code = "".join(secrets.choice(ALPHABET) for _ in range(LEN)); until = M.now_ms() + TTL
    db.add(M.KV(ns=NS, key=_h(code), value={"owner": u.id, "until": until})); db.add(M.KV(ns=MINE, key=u.id, value={"h": _h(code), "until": until}))
    audit(db, u.handle, "friendcode.make"); db.commit(); return {"code": code, "until": until}


@router.get("/me/friend-code")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Whether I have a live code and until when. The code itself is shown once, when it is made: only its hash is kept."""
    _on(db, u); p = db.get(M.KV, (MINE, u.id)); until = (p.value or {}).get("until", 0) if p else 0
    return {"active": until > M.now_ms(), "until": until if until > M.now_ms() else None}


@router.delete("/me/friend-code")
def take_back(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _drop(db, u.id); db.commit(); return {"ok": True}


class UseIn(BaseModel): code: str = Field(min_length=4, max_length=20)

@router.post("/friend-code/use")
def use(b: UseIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """One answer for every reason it doesn't work: nobody learns which codes exist or who blocked whom."""
    _on(db, u)
    from .ratelimit import limiter, _deny
    if retry := limiter.hit(f"friendcode:{u.id}", 20, 600): _deny(retry)
    from .ratelimit import client_ip
    if retry := limiter.hit(f"friendcode-ip:{client_ip(req)}", 100, 600): _deny(retry)      # many accounts from one place guess together
    k = db.get(M.KV, (NS, _h(_clean(b.code))), with_for_update=True) if len(_clean(b.code)) == LEN else None
    v = (k.value or {}) if k else {}; owner = db.get(M.User, v.get("owner") or "")
    from .leaving import gone_for
    from .v2common import blocked_between, are_friends
    from .realtime import feature
    from .routes_trust import is_teen
    bad = not k or v.get("until", 0) < M.now_ms() or not owner or owner.id == u.id or gone_for(None, owner) or blocked_between(db, u.id, owner.id) or not feature(db, owner, "friendCode")
    if bad or is_teen(owner) or is_teen(u): db.rollback(); raise HTTPException(404, GONE)      # under 18 on either side: the normal request, which the young person answers themselves
    if not are_friends(db, u.id, owner.id):
        from .routes_identity import make_friends
        make_friends(db, u.id, owner.id)
        from .v2common import chat_notice
        chat_notice(db, owner.id, "friend", f"{u.name} used your friend code", u.handle, "Friends")
    _drop(db, owner.id); audit(db, u.handle, "friendcode.use", owner.id); db.commit()      # once only
    from .v2common import user_json
    return {"friend": user_json(owner)}
