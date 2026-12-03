"""CAT10K M028 Private chats (02701-02800). Server-enforced chat lock on top of the existing per-chat "locked" flag:
opt-in once a private-chat PIN is set. Locked chats then need an unlock token (header X-Private-Unlock, from POST
/me/private/unlock) to read or search; optionally they are hidden from the chat list (hidden entry) and their pushes carry
no preview (private notification). Unlock timeout, recovery code and an access audit are included."""
import copy, hashlib, secrets, time
from fastapi import APIRouter, Depends, HTTPException, Body, Header
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M, catalog10k as CAT
from .security import current_user, hash_password, verify_password

router = APIRouter()
A = {"lock": 1, "folder": 2, "hidden": 3, "timeout": 4, "biometric": 5, "notif": 6, "lockscreen": 7, "recovery": 8, "search": 9, "audit": 10}
now_ms = lambda: int(time.time() * 1000)
def on(db, k, p=1): return CAT.enabled(CAT.state(db), CAT.item_id(28, A[k], p), "hush")
def need(db, k, p=1):
    if not on(db, k, p): raise HTTPException(403, f"Feature {CAT.item_id(28, A[k], p)} is turned off")
def cfg(u): return {"pinHash": None, "recoveryHash": None, "timeoutMin": 5, "hideEntry": False, "privateNotif": True, "audit": [], "unlock": None,
                    "fails": 0, "lockedUntil": 0, **copy.deepcopy((u.settings or {}).get("privateChats") or {})}
def save(db, u, c):
    """Writes privateChats over a fresh, locked row (settings are one JSON: the other keys stay as they are now)."""
    from .private_account import fresh_settings; fresh_settings(db, u)
    u.settings = {**(u.settings or {}), "privateChats": c}
_DUMMY: list = []
def _dummy() -> str:
    """A real hash of nothing anyone knows, made once: checking against it costs what a wrong PIN costs."""
    if not _DUMMY: _DUMMY.append(hash_password(secrets.token_hex(16)))
    return _DUMMY[0]
def _h(tok): return hashlib.sha256(tok.encode()).hexdigest()
def _audit(db, c, action):
    if on(db, "audit"): c["audit"] = (c["audit"] + [{"at": now_ms(), "action": action}])[-100:]

def active(db, u) -> bool: return bool(cfg(u)["pinHash"]) and on(db, "lock")
def is_locked(db, u, conv: M.Conv) -> bool: return active(db, u) and bool(((conv.state or {}).get(u.id) or {}).get("locked"))
def unlocked(db, u, token: str) -> bool:
    c = cfg(u); un = c.get("unlock") or {}
    return bool(token) and un.get("until", 0) > now_ms() and secrets.compare_digest(un.get("hash", ""), _h(token))
def shut(db, u, conv) -> bool:
    from .v2common import UNLOCK
    return is_locked(db, u, conv) and not unlocked(db, u, UNLOCK.get())
def reading(db, u, conv):
    """The ONE question before anything of a chat is shown or changed (its messages, files, notes, plans, polls, games): locked with the PIN, it needs the unlock."""
    if shut(db, u, conv): raise HTTPException(423, "This chat is locked")
def hide_entry(db, u, token) -> bool: return active(db, u) and cfg(u)["hideEntry"] and on(db, "hidden") and not unlocked(db, u, token)
def search_locked(db, u, token) -> bool: return not active(db, u) or (on(db, "search") and unlocked(db, u, token))
def no_preview(db, u, conv) -> bool: return is_locked(db, u, conv) and cfg(u)["privateNotif"] and on(db, "notif")

def _pin(v):
    if not isinstance(v, str) or not v.isdigit() or not 4 <= len(v) <= 8: raise HTTPException(400, "PIN must be 4–8 digits")
    return v

@router.get("/me/private")
def get_cfg(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = cfg(u); return {"enabled": bool(c["pinHash"]), "timeoutMin": c["timeoutMin"], "hideEntry": c["hideEntry"], "privateNotif": c["privateNotif"],
                        "hasRecovery": bool(c["recoveryHash"]), "audit": c["audit"][-20:] if on(db, "audit") else []}

@router.put("/me/private")
def set_cfg(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "lock"); from .private_account import fresh_settings; fresh_settings(db, u); c = cfg(u); out = {}
    if "pin" in b:
        if c["pinHash"] and not verify_password(str(b.get("currentPin", "")), c["pinHash"]): raise HTTPException(403, "Current PIN is wrong")
        c["pinHash"] = hash_password(_pin(b["pin"])); _audit(db, c, "pin_set")
        if on(db, "recovery"):
            code = "-".join(secrets.token_hex(2).upper() for _ in range(4)); c["recoveryHash"] = hash_password(code); out["recoveryCode"] = code  # shown once
    if not c["pinHash"]: raise HTTPException(400, "Set a PIN first")
    if "timeoutMin" in b:
        need(db, "timeout")
        if b["timeoutMin"] not in (0, 1, 5, 15, 60): raise HTTPException(400, "timeoutMin 0|1|5|15|60")
        c["timeoutMin"] = b["timeoutMin"]
    if "hideEntry" in b: need(db, "hidden"); c["hideEntry"] = bool(b["hideEntry"])
    if "privateNotif" in b: need(db, "notif"); c["privateNotif"] = bool(b["privateNotif"])
    save(db, u, c); db.commit(); return {**get_cfg(u, db), **out}

@router.post("/me/private/unlock")
def unlock(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "lock"); from .private_account import fresh_settings; fresh_settings(db, u)   # read the counters on a locked row: two wrong PINs at once count as two
    c = cfg(u); t = now_ms()
    if c["lockedUntil"] > t: raise HTTPException(429, "Too many tries — wait a few minutes")
    ok = bool(c["pinHash"]) and verify_password(str(b.get("pin", "")), c["pinHash"])
    if not c["pinHash"]:
        verify_password(str(b.get("pin", "")), _dummy())          # the same work and the same answer as a wrong PIN; the attempt counts below
    if not ok and b.get("recoveryCode") and c["recoveryHash"] and on(db, "recovery"):
        ok = verify_password(str(b["recoveryCode"]).upper(), c["recoveryHash"])
        if ok: c["pinHash"] = None; c["recoveryHash"] = None; _audit(db, c, "recovered")  # recovery clears the PIN; set a new one
    if not ok:
        c["fails"] += 1
        if c["fails"] >= 5: c["lockedUntil"], c["fails"] = t + 5 * 60000, 0
        _audit(db, c, "unlock_failed"); save(db, u, c); db.commit(); raise HTTPException(403, "Wrong PIN")
    tok = secrets.token_urlsafe(24); mins = c["timeoutMin"] if on(db, "timeout") else 5
    c["unlock"] = {"hash": _h(tok), "until": t + max(mins, 0) * 60000 + (30000 if mins == 0 else 0)}; c["fails"] = 0
    _audit(db, c, "unlocked"); save(db, u, c); db.commit()
    return {"token": tok, "until": c["unlock"]["until"], "pinCleared": c["pinHash"] is None}

@router.post("/me/private/lock")
def lock_now(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh_settings; fresh_settings(db, u)   # read the counters on a locked row: two wrong PINs at once count as two
    c = cfg(u); c["unlock"] = None; _audit(db, c, "locked"); save(db, u, c); db.commit(); return {"ok": True}
