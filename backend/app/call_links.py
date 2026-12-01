"""EM-12-043 Hush call links (1:1, alongside #353's group-call link): share a link that lets someone call you for a while
without being friends first. features.callLinks (OFF by default). No migration: KV ns "calllink".

  POST   /calls/links {media: audio|video, hours: 1|24|168, uses: 1–50}   → {token, url, expiresAt, uses}
  GET    /calls/links                      my active links (token never shown again; last 4 chars only)
  DELETE /calls/links/{id}                 revoke now
  GET    /calls/links/{token}/preview      who it calls + media + expiry (404 if expired/revoked/used up/blocked)
  POST   /calls/links/{token}/redeem       uses one; for the next 10 minutes this caller may ring the owner
                                           (calls.can_call checks link_allows). Blocks, suspensions and
                                           whoCanCall=nobody still win. Not for teen accounts on either side.
Tokens are 128-bit random and stored only as a hash; the URL is vibeloop://open/CallLinkOpen?t=<token> (the app's deep-link format). Max 10 active links."""
import hashlib, secrets
from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from . import models as M
from .security import current_user, audit

BASE["features"].setdefault("callLinks", False)
router = APIRouter()
HOURS = (1, 24, 168)
GRANT_MS = 10 * 60_000


def _h(t: str) -> str: return hashlib.sha256(t.encode()).hexdigest()[:40]


def _gate(db, u):
    from .realtime import feature
    if not feature(db, u, "callLinks"): raise HTTPException(404, "Not available")


def _teen(u):
    from .routes_trust import is_teen
    return is_teen(u)


def _get(db, key): return db.get(M.KV, ("calllink", key))


def _put(db, key, value):
    r = _get(db, key)
    if r: r.value = value
    else: db.add(M.KV(ns="calllink", key=key, value=value))
    db.flush()


def _held(db, h):
    """The link's row, held: its uses are counted one after the other, and a count never writes over a revoke."""
    return db.get(M.KV, ("calllink", h), with_for_update=True, populate_existing=True)


def _live(db, h):
    r = _get(db, h); v = r.value if r else None
    if not v or v.get("revoked") or v["expiresAt"] < M.now_ms() or v["used"] >= v["uses"]: return None
    return v


def link_allows(db: Session, caller: M.User, owner: M.User) -> bool:
    """True while `caller` holds an unexpired grant from redeeming one of `owner`'s links."""
    r = _get(db, f"grant:{owner.id}:{caller.id}")
    now = M.now_ms()   # "from": a job interview grant opens shortly before its time (job_board)
    return bool(r and r.value and r.value.get("until", 0) > now and r.value.get("from", 0) <= now)


def _mine(db, uid): r = _get(db, f"mine:{uid}"); return list((r.value or {}).get("items", [])) if r else []


@router.post("/calls/links")
def create(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    if _teen(u): raise HTTPException(403, "Call links aren't available for teen accounts")
    media = b.get("media", "audio")
    try: hours = int(b.get("hours", 24)); uses = int(b.get("uses", 1))
    except (TypeError, ValueError): raise HTTPException(400, "hours and uses are numbers")
    if media not in ("audio", "video") or hours not in HOURS or not 1 <= uses <= 50: raise HTTPException(400, "media audio|video, hours 1|24|168, uses 1–50")
    live = [h for h in _mine(db, u.id) if _live(db, h)]
    if len(live) >= 10: raise HTTPException(429, "You can have 10 active call links")
    t = secrets.token_urlsafe(16); h = _h(t); exp = M.now_ms() + hours * 3_600_000
    _put(db, h, {"owner": u.id, "media": media, "expiresAt": exp, "uses": uses, "used": 0, "revoked": False, "at": M.now_ms(), "tail": t[-4:]})
    _put(db, f"mine:{u.id}", {"items": [*live, h]})
    audit(db, u.handle, "calllink.create", f"{media} {hours}h x{uses}"); db.commit()
    return {"id": h, "token": t, "url": f"vibeloop://open/CallLinkOpen?t={t}", "media": media, "expiresAt": exp, "uses": uses}


@router.get("/calls/links")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); out = []
    for h in _mine(db, u.id):
        v = _live(db, h)
        if v: out.append({"id": h, "media": v["media"], "expiresAt": v["expiresAt"], "uses": v["uses"], "used": v["used"], "endsWith": v["tail"]})
    return {"items": out}


@router.delete("/calls/links/{lid}")
def revoke(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); r = _held(db, lid)
    if not r or not r.value or r.value.get("owner") != u.id: raise HTTPException(404, "Link not found")
    r.value = {**r.value, "revoked": True}; audit(db, u.handle, "calllink.revoke", lid); db.commit(); return {"ok": True}


def _check(db, u, token):
    _gate(db, u); v = _live(db, _h(token)) if 8 <= len(token) <= 64 else None
    gone = HTTPException(404, "This call link has expired or was turned off")
    if not v: raise gone
    owner = db.get(M.User, v["owner"])
    from .v2common import blocked_between
    from .leaving import gone_for
    if gone_for(None, owner) or owner.id == u.id or blocked_between(db, u.id, owner.id) or _teen(u) or _teen(owner): raise gone
    return v, owner


@router.get("/calls/links/{token}/preview")
def preview(token: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    v, o = _check(db, u, token)
    return {"owner": {"id": o.id, "handle": o.handle, "name": o.name}, "media": v["media"], "expiresAt": v["expiresAt"]}


@router.post("/calls/links/{token}/redeem")
def redeem(token: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = _held(db, _h(token))      # before it is checked; kept, so that the check reads this row
    v, o = _check(db, u, token)
    r.value = {**r.value, "used": r.value["used"] + 1}
    until = M.now_ms() + GRANT_MS; _put(db, f"grant:{o.id}:{u.id}", {"until": until})
    db.commit(); return {"calleeId": o.id, "media": v["media"], "grantUntil": until}
