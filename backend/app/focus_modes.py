"""CAT10K M025 Focus modes (catalogue entries 02401-02500): Work, Study, Sleep, Travel, Driving, Meeting, Gaming, Family time,
Custom focus + Focus schedule. A focus mode silences pushes for Hush and/or Glow except allowed contacts / chats / groups.
Stored in user.settings["focus"]; enforced in push._send via gate(). Each operation is guarded by its catalogue switch."""
import copy
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M, catalog10k as CAT
from .security import current_user

router = APIRouter()
MODES = ["work", "study", "sleep", "travel", "driving", "meeting", "gaming", "family", "custom"]  # A01..A09; A10 = schedule
DEFAULT = {"work": {"hush": False, "glow": True}, "study": {"hush": True, "glow": True}, "sleep": {"hush": True, "glow": True},
           "travel": {"hush": False, "glow": True}, "driving": {"hush": True, "glow": True}, "meeting": {"hush": True, "glow": True},
           "gaming": {"hush": False, "glow": True}, "family": {"hush": False, "glow": True}, "custom": {"hush": True, "glow": True}}
P = {"toggle": 1, "pref": 2, "chat": 3, "contact": 4, "group": 5, "schedule": 7, "reset": 8, "insight": 9}

def iid(mode: str, pat: str) -> str: return CAT.item_id(25, MODES.index(mode) + 1, P[pat])
def guard(db, mode: str, pat: str, apps=("hush", "glow")):
    st = CAT.state(db)
    if not any(CAT.enabled(st, iid(mode, pat), a) for a in apps): raise HTTPException(403, f"Feature {iid(mode, pat)} is turned off")
    if pat == "schedule" and not any(CAT.enabled(st, CAT.item_id(25, 10, 7), a) for a in apps): raise HTTPException(403, "Focus schedule is turned off")

def blank(mode):
    return {"mute": dict(DEFAULT[mode]), "allowContacts": [], "allowChats": [], "allowGroups": [], "schedule": None, "name": None}
def data(u: M.User) -> dict:
    f = copy.deepcopy((u.settings or {}).get("focus") or {})
    f.setdefault("active", None); f.setdefault("until", None); f.setdefault("stats", {})
    f["modes"] = {m: {**blank(m), **(f.get("modes") or {}).get(m, {})} for m in MODES}
    return f
def save(u: M.User, f: dict): u.settings = {**(u.settings or {}), "focus": f}

def _sched_on(s, now) -> bool:
    if not s or not s.get("on"): return False
    try: start, end, off = int(s["from"]) % 24, int(s["to"]) % 24, int(s.get("tzOffsetMin", 330))
    except (KeyError, TypeError, ValueError): return False
    t = now + timedelta(minutes=off)
    if s.get("days") and t.weekday() not in s["days"]: return False
    return (start <= t.hour < end) if start < end else (t.hour >= start or t.hour < end)

def current(db, u: M.User, now: datetime | None = None) -> str | None:
    now = now or datetime.now(timezone.utc); f = data(u); st = CAT.state(db)
    on = lambda m, p: CAT.enabled(st, iid(m, p), "hush") or CAT.enabled(st, iid(m, p), "glow")
    if f["active"] in MODES and on(f["active"], "toggle") and (not f["until"] or f["until"] > now.timestamp() * 1000): return f["active"]
    for m in MODES:
        if on(m, "schedule") and _sched_on(f["modes"][m].get("schedule"), now): return m
    return None

def gate(db, u: M.User, module: str | None, data_: dict) -> bool:
    """True = push may go out. Called from push._send for non-forced pushes."""
    m = current(db, u)
    if not m: return True
    app = "glow" if module == "social" else "hush"
    cfg = data(u)["modes"][m]
    if not cfg["mute"].get(app) or not CAT.enabled(CAT.state(db), iid(m, "toggle"), app): return True
    params = (data_ or {}).get("params") or {}
    sender = params.get("from") or params.get("userId") or params.get("actor")
    cid = params.get("convId") or params.get("id")
    if sender and sender in cfg["allowContacts"]: return True
    if cid and (cid in cfg["allowChats"] or cid in cfg["allowGroups"]): return True
    c = db.get(M.Conv, cid) if cid else None
    if c is not None and not c.group and set(c.members or []) & set(cfg["allowContacts"]): return True  # 1:1 chat with an allowed contact
    # Only a counter, and this runs on a push worker: it never waits for a person (an erasure holds theirs while files are deleted). Held: not counted, still held back.
    if not db.scalar(select(M.User.id).where(M.User.id == u.id).with_for_update(key_share=True, skip_locked=True)): return False
    db.refresh(u, attribute_names=["settings"])
    if (u.settings or {}).get("deletedAt"): return False
    f = data(u); f["stats"][m] = int(f["stats"].get(m, 0)) + 1; save(u, f)  # usage insight: pushes held back
    return False

def view(db, u):
    f = data(u); return {**f, "current": current(db, u), "modesList": MODES}

@router.get("/me/focus")
def get_focus(u: M.User = Depends(current_user), db: Session = Depends(get_db)): return view(db, u)

@router.post("/me/focus/activate")
def activate(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    mode = b.get("mode")
    from .private_account import fresh_settings; fresh_settings(db, u)
    f = data(u)
    if mode is None: f["active"], f["until"] = None, None
    else:
        if mode not in MODES: raise HTTPException(400, "unknown mode")
        guard(db, mode, "toggle")
        mins = b.get("minutes")
        if mins is not None and not (isinstance(mins, int) and 1 <= mins <= 24 * 60): raise HTTPException(400, "Choose 1 to 1440 minutes")
        f["active"], f["until"] = mode, (int(datetime.now(timezone.utc).timestamp() * 1000) + mins * 60000 if mins else None)
    save(u, f); db.commit(); return view(db, u)

@router.put("/me/focus/{mode}")
def put_mode(mode: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if mode not in MODES: raise HTTPException(400, "unknown mode")
    from .private_account import fresh_settings; fresh_settings(db, u)
    f = data(u); cfg = f["modes"][mode]
    if "mute" in b:
        guard(db, mode, "pref"); mu = b["mute"]
        if not isinstance(mu, dict) or not set(mu) <= {"hush", "glow"}: raise HTTPException(400, "mute: {hush,glow}")
        cfg["mute"].update({k: bool(v) for k, v in mu.items()})
    for key, pat in (("allowContacts", "contact"), ("allowChats", "chat"), ("allowGroups", "group")):
        if key in b:
            guard(db, mode, pat); v = b[key]
            if not isinstance(v, list) or len(v) > 200 or not all(isinstance(x, str) and 0 < len(x) <= 64 for x in v): raise HTTPException(400, f"{key}: up to 200 ids")
            cfg[key] = list(dict.fromkeys(v))
    if "schedule" in b:
        guard(db, mode, "schedule"); s = b["schedule"]
        if s is not None:
            try:
                s = {"on": bool(s.get("on", True)), "from": int(s["from"]) % 24, "to": int(s["to"]) % 24, "tzOffsetMin": int(s.get("tzOffsetMin", 330)),
                     "days": sorted({int(d) for d in s.get("days") or [] if 0 <= int(d) <= 6})}
            except (KeyError, TypeError, ValueError, AttributeError): raise HTTPException(400, "schedule: {from,to,days?,tzOffsetMin?}")
        cfg["schedule"] = s
    if mode == "custom" and "name" in b:
        guard(db, mode, "pref"); cfg["name"] = (str(b["name"] or "")[:40]) or None
    save(u, f); db.commit(); return view(db, u)

@router.delete("/me/focus/{mode}")
def reset_mode(mode: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if mode not in MODES: raise HTTPException(400, "unknown mode")
    guard(db, mode, "reset")
    from .private_account import fresh_settings; fresh_settings(db, u)
    f = data(u); f["modes"][mode] = blank(mode); f["stats"].pop(mode, None)
    if f["active"] == mode: f["active"], f["until"] = None, None
    save(u, f); db.commit(); return view(db, u)

@router.get("/me/focus/insight")
def insight(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    st = CAT.state(db)
    return {"heldBack": {m: n for m, n in data(u)["stats"].items() if CAT.enabled(st, iid(m, "insight"), "hush") or CAT.enabled(st, iid(m, "insight"), "glow")}}
