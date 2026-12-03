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

def shown(u) -> dict:
    """A list that can't be read hides from everybody: that is said ("*"), never shown as an empty list that a phone would then write back."""
    from .user_json import HideAll
    return {k: ["*"] if isinstance(v, HideAll) else v for k, v in rules(u).items()}
@router.get("/me/privacy/exceptions")
def get_exceptions(u: M.User = Depends(current_user)): return shown(u)  # overview already lives at /me/privacy/dashboard (routes_insights)

@router.put("/me/privacy/exceptions")
def put_exceptions(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh_settings; fresh_settings(db, u)
    r = rules(u)
    for key, area, model in (("hideOnlineFrom", "online", M.User), ("hideLastSeenFrom", "lastseen", M.User), ("typingOffChats", "typing", M.Conv), ("receiptsOffChats", "receipts", M.Conv)):
        if key not in b: continue
        need(db, area, 4 if model is M.User else 3); v = b[key]
        if not isinstance(v, list) or len(v) > 500 or not all(isinstance(x, str) for x in v): raise HTTPException(400, f"{key}: up to 500 ids")
        v = list(dict.fromkeys(v))
        if "*" in v: raise HTTPException(409, f"{key}: this list can't be read. Empty it first, then choose again")
        rows = {x.id: x for x in db.scalars(select(model).where(model.id.in_(v)))}
        fits = lambda x: x in rows and (model is not M.Conv or u.id in (rows[x].members or []))
        if any(not fits(x) and x not in r[key] for x in v): raise HTTPException(400, f"{key}: unknown id")
        r[key] = [x for x in v if fits(x)]      # who was deleted since falls out; they don't stop every later change
    u.settings = {**(u.settings or {}), "privacyRules": r}; db.commit(); return shown(u)

@router.post("/me/privacy/exceptions/item")
def put_item(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """{key, id, on}: one in or out, on what stands there NOW."""
    from .private_account import fresh_settings; fresh_settings(db, u)
    from .user_json import HideAll
    k, i, on_ = b.get("key"), b.get("id"), b.get("on")
    if k not in ("hideOnlineFrom", "hideLastSeenFrom", "typingOffChats", "receiptsOffChats") or not isinstance(i, str) or not 0 < len(i) <= 64 or i == "*" or not isinstance(on_, bool): raise HTTPException(400, "key, id, on")
    v = rules(u)[k]
    if isinstance(v, HideAll):
        if on_: return shown(u)      # it hides from everybody already
        raise HTTPException(409, f"{k}: this list can't be read. Empty it first, then choose again")
    return put_exceptions({k: [x for x in v if x != i] + ([i] if on_ else [])}, u, db)
