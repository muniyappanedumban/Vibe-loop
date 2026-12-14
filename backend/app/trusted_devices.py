"""R114 port (from origin/develop 7a0fdc288). CAT10K M027 Security (02601-02700) — sign-in, 2FA, sessions, events and new-device alerts already exist in routes_security.
Adds: trusted devices (mark a session's device as trusted; "sign out untrusted devices" keeps them). The account checkup is
Vibe Shield (/me/shield, PR #358) — not duplicated here; trusted_devices() is exposed for it to add a check."""
import copy
from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M, catalog10k as CAT
from .security import current_user, current_sid

router = APIRouter()
def on(db, area, p=1): return CAT.enabled(CAT.state(db), CAT.item_id(27, area, p), "hush") or CAT.enabled(CAT.state(db), CAT.item_id(27, area, p), "glow")
def need(db, area, p=1):
    if not on(db, area, p): raise HTTPException(403, f"Feature {CAT.item_id(27, area, p)} is turned off")
TRUSTED = 8
def trusted_devices(u) -> list: return trusted(u)
def trusted(u) -> list: return list(copy.deepcopy((u.settings or {}).get("trustedDevices") or []))

@router.put("/me/sessions/{ses_id}/trust")
def trust(ses_id: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, TRUSTED); s = db.get(M.AuthSession, ses_id)
    if not s or s.user_id != u.id or s.revoked_at or not s.device_id: raise HTTPException(404, "No such device")
    from .private_account import fresh_settings; fresh_settings(db, u)   # settings are one JSON written whole: read them anew first
    t = [d for d in trusted(u) if d != s.device_id]; on_ = bool(b.get("trusted"))
    if on_: t = (t + [s.device_id])[-10:]
    u.settings = {**(u.settings or {}), "trustedDevices": t}
    from .routes_security import event
    event(db, u, "device_trusted" if on_ else "device_untrusted", s.device_name, "")
    db.commit(); return {"trustedDevices": t}

@router.post("/me/sessions/revoke-untrusted")
def revoke_untrusted(u: M.User = Depends(current_user), sid: str | None = Depends(current_sid), db: Session = Depends(get_db)):
    need(db, TRUSTED); keep = set(trusted(u))
    ids = [s.id for s in db.scalars(select(M.AuthSession).where(M.AuthSession.user_id == u.id, M.AuthSession.revoked_at == None, M.AuthSession.id != (sid or "")))  # noqa: E711
           if s.device_id not in keep]
    from . import session_end   # the one way sessions end: their phones' push tokens go too
    ended = session_end.end(db, u.id, ids, by=sid) if ids else []; n = len(ended)
    from .routes_sealed import forget_device   # as revoke-others: an ended session's sealed keys go too (peers see the device list change)
    for x in ended: forget_device(db, u.id, x)
    from .e2ee_ready import signed_out; signed_out(db, u.id, ended)
    from .routes_security import event
    event(db, u, "sessions_revoked", f"{n} untrusted device(s)", ""); db.commit(); return {"ok": True, "revoked": n}


# R163 (owner, 4 Dec): linked devices get a name their owner chose ("Office laptop"). features.deviceNames, OFF. The name is the owner's only: shown in
# their own list and security events, never to anybody else.
from .config_resolver import BASE  # noqa: E402
from .feature_registry import META  # noqa: E402
BASE["features"].setdefault("deviceNames", False); META["deviceNames"] = ("hush", "vibeloop2", "normal", [])


@router.put("/me/sessions/{ses_id}/name")
def rename(ses_id: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import section_on; section_on(db, u, "deviceNames")
    name = " ".join(str(b.get("name") or "").split())
    if not isinstance(b.get("name"), str) or not 1 <= len(name) <= 60 or any(ord(c) < 32 for c in name): raise HTTPException(400, "A name of 1 to 60 characters")
    s = db.get(M.AuthSession, ses_id, with_for_update=True)
    if not s or s.user_id != u.id or s.revoked_at: raise HTTPException(404, "No such device")
    from .routes_security import event
    old, s.device_name = s.device_name, name; event(db, u, "device_renamed", f"{old or ''} -> {name}"[:200], ""); db.commit()
    return {"id": s.id, "device": s.device_name}
