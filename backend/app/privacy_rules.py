"""CAT10K M026 Privacy (catalogue 02501-02600) — per-contact and per-chat exceptions on top of the existing global switches
(last_seen_visible, Hush typingVisible, chat_read_receipts): hide online/last seen from chosen contacts, typing and read
receipts off in chosen chats (the overview is the existing /me/privacy/dashboard). Enforced in realtime._presence, realtime typing, receipts.mark."""
import copy
from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M, catalog10k as CAT
from .security import current_user

router = APIRouter()
AREA = {"online": 1, "lastseen": 2, "receipts": 3, "typing": 4, "profile": 5}
def on(db, k, p): return CAT.enabled(CAT.state(db), CAT.item_id(26, AREA[k], p), "hush")
def need(db, k, p):
    if not on(db, k, p): raise HTTPException(403, f"Feature {CAT.item_id(26, AREA[k], p)} is turned off")
def rules(u): return {"hideOnlineFrom": [], "hideLastSeenFrom": [], "typingOffChats": [], "receiptsOffChats": [], **copy.deepcopy((u.settings or {}).get("privacyRules") or {})}

def hidden_presence(db, u) -> tuple[set, set]:
    r = rules(u)
    from .user_json import HideAll
    ids = lambda v: v if isinstance(v, HideAll) else set(v)   # noqa: E731  (an unreadable hide list hides from everyone)
    return (ids(r["hideOnlineFrom"]) if on(db, "online", 4) else set(), ids(r["hideLastSeenFrom"]) if on(db, "lastseen", 4) else set())
def typing_off(db, u, cid) -> bool: return on(db, "typing", 3) and cid in rules(u)["typingOffChats"]
def receipts_off(db, u, cid) -> bool: return on(db, "receipts", 3) and cid in rules(u)["receiptsOffChats"]

@router.get("/me/privacy/exceptions")
def get_exceptions(u: M.User = Depends(current_user)): return rules(u)  # overview already lives at /me/privacy/dashboard (routes_insights)

@router.put("/me/privacy/exceptions")
def put_exceptions(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh_settings; fresh_settings(db, u)
    r = rules(u)
    for key, area, model in (("hideOnlineFrom", "online", M.User), ("hideLastSeenFrom", "lastseen", M.User), ("typingOffChats", "typing", M.Conv), ("receiptsOffChats", "receipts", M.Conv)):
        if key not in b: continue
        need(db, area, 4 if model is M.User else 3); v = b[key]
        if not isinstance(v, list) or len(v) > 500 or not all(isinstance(x, str) for x in v): raise HTTPException(400, f"{key}: up to 500 ids")
        v = list(dict.fromkeys(v))
        rows = db.scalars(select(model).where(model.id.in_(v))).all()
        if len(rows) != len(v) or (model is M.Conv and any(u.id not in (c.members or []) for c in rows)): raise HTTPException(400, f"{key}: unknown id")
        r[key] = v
    u.settings = {**(u.settings or {}), "privacyRules": r}; db.commit(); return r
