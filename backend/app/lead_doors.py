"""Where a customer came from (owner, 27 Dec 2026: "came from" on each chat and order, and "How did you find us?"). features.leadDoors, OFF; Feature
Center adds per person and per state, so the admin opens it where it may run and a business can leave it off for itself.

A door is one word from a closed list, never a person: who brought whom stays unknown (invite_links counts only, and nothing here changes that).
  * the first door of a buyer and a business counts for DOOR_DAYS (90); a later door inside that time changes nothing. Doors are written where they
    happen: "word" when a comment word sends its message (word_link), "store" when the buyer opens the chat from the store's page (routes_shop), and
    the buyer's app says the ones only it knows (a post, the business list, an ad, a local group, search, a friend):
        PUT  /conv/{cid}/door {door}
  * an order takes the first door of its buyer and store; with none it is "store" (it began in the Shop itself)
  * once per business, after an order whose door says nothing ("direct" or "store"), the buyer may say how they found it. Optional, and asked once:
        GET  /shop/orders/{oid}/heard            {ask, options}
        POST /shop/orders/{oid}/heard {door}     the answer, or null for "don't ask again"
  * the business sees the doors of its own chats and orders, and counts (growth_view):
        GET  /me/doors?orders=a,b&chats=c,d      {orders: {id: door}, chats: {id: door}}
KV ("leadDoor", "<business>:<buyer>") {door, at, conv, asked, answered, biz}; KV ("leadDoorOrder", <order id>) {door, store, buyer, owner, at}."""
import logging
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock, kv_put
from .ratelimit import write_limit
from .security import current_user

log = logging.getLogger("vibeloop.lead_doors")
router = APIRouter(tags=["lead-doors"])
PART, NS, NSO = "leadDoors", "leadDoor", "leadDoorOrder"
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("leads", "vibeloop-shop", "normal", []))
DOORS = ("post", "word", "list", "store", "friend", "form", "ad", "group", "outreach", "search", "other", "direct")
ANSWERS = {"post": "Saw a post", "friend": "A friend told me", "list": "The business list", "search": "I searched", "group": "A local group", "ad": "An ad", "other": "Something else"}
FROM_APP = Literal["post", "list", "ad", "group", "search", "friend"]      # what only the buyer's app knows; the other doors are written where they happen
DOOR_DAYS, DAY = 90, 86_400_000


def on(db: Session, u: M.User | None) -> bool:
    from .feature_center import may
    return bool(u) and may(db, u, PART)

def _key(biz: str, buyer: str) -> str: return f"{biz}:{buyer}"[:200]
def _fresh(v: dict | None, at: int | None = None) -> bool:
    return bool(v and v.get("door")) and v.get("at", 0) > (at or M.now_ms()) - DOOR_DAYS * DAY

def pair(db: Session, biz: str, buyer: str) -> dict:
    return dict((db.get(M.KV, (NS, _key(biz, buyer))) or M.KV(value={})).value or {})

def is_business(db: Session, uid: str) -> bool:
    from . import biz_tools as BT, shop_hush as SH
    return BT.is_business(db, uid) or SH.store_of(db, uid) is not None

def note(db: Session, biz_id: str, buyer_id: str, door: str, conv_id: str | None = None) -> bool:
    """The first door of this buyer and business. Never raises: a chat or a message is never stopped for it. True: this door was kept."""
    try:
        if door not in DOORS or not biz_id or not buyer_id or biz_id == buyer_id or not on(db, db.get(M.User, biz_id)): return False
        with db.begin_nested():      # its own savepoint: whatever fails here leaves the caller's message as it was
            row = kv_lock(db, NS, _key(biz_id, buyer_id), {}); v = dict(row.value or {})
            if _fresh(v): return False
            row.value = {"door": door, "at": M.now_ms(), "conv": conv_id, "asked": False, "answered": None, "biz": biz_id}
        return True
    except Exception:
        log.exception("lead door not kept"); return False

def _store_of_order(db: Session, o: S.ShopOrder, owner: str | None = None) -> S.ShopStore | None:
    for sid in db.scalars(select(S.ShopOrderPart.store_id).where(S.ShopOrderPart.order_id == o.id).order_by(S.ShopOrderPart.at, S.ShopOrderPart.id)):
        s = db.get(S.ShopStore, sid)
        if s and (owner is None or s.owner_id == owner): return s
    return None

def door_of_order(db: Session, o: S.ShopOrder, s: S.ShopStore) -> str:
    """The buyer's own answer for this order, else the first door of the buyer and store before it, else "store"."""
    if v := (db.get(M.KV, (NSO, o.id)) or M.KV(value=None)).value: return v.get("door") or "store"
    p = pair(db, s.owner_id, o.buyer_id)
    return p["door"] if _fresh(p, o.at) and p.get("at", 0) <= o.at else "store"


class DoorIn(BaseModel): door: FROM_APP

@router.put("/conv/{cid}/door")
def conv_door(cid: str, b: DoorIn, u: M.User = Depends(write_limit("pref")), db: Session = Depends(get_db)):
    """The buyer's app says how this 1:1 chat with a business was opened. Kept only if it is their first door with it in 90 days."""
    from .routes_chat import get_conv
    c = get_conv(db, cid, u); ms = list(c.members or []); other = next((x for x in ms if x != u.id), None) if not c.group and len(ms) == 2 else None
    if not other or not is_business(db, other): raise HTTPException(404, "Not a business chat")
    kept = note(db, other, u.id, b.door, c.id); db.commit(); return {"kept": kept}


def _buyers_order(db: Session, oid: str, u: M.User) -> tuple[S.ShopOrder, S.ShopStore | None]:
    o = db.get(S.ShopOrder, oid)
    if not o or o.buyer_id != u.id: raise HTTPException(404, "Order not found")
    return o, _store_of_order(db, o)

@router.get("/shop/orders/{oid}/heard")
def heard(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    o, s = _buyers_order(db, oid, u)
    if not s or not on(db, db.get(M.User, s.owner_id)): return {"ask": False, "options": []}
    p = pair(db, s.owner_id, u.id); ask = door_of_order(db, o, s) in ("direct", "store") and not p.get("asked")
    return {"ask": ask, "store": s.name, "options": [{"id": k, "label": v} for k, v in ANSWERS.items()] if ask else []}

class HeardIn(BaseModel): door: Literal["post", "friend", "list", "search", "group", "ad", "other"] | None = None

@router.post("/shop/orders/{oid}/heard")
def answer(oid: str, b: HeardIn, u: M.User = Depends(write_limit("pref")), db: Session = Depends(get_db)):
    """The buyer's own answer, once per business; null means "don't ask me". The answer becomes the door of this order and of the pair."""
    o, s = _buyers_order(db, oid, u)
    if not s or not on(db, db.get(M.User, s.owner_id)): raise HTTPException(404, "Not available")
    row = kv_lock(db, NS, _key(s.owner_id, u.id), {}); v = dict(row.value or {})
    if v.get("asked"): raise HTTPException(409, "Already answered")
    now = M.now_ms(); row.value = {**v, "asked": True, "answered": b.door, "door": b.door or (v.get("door") if _fresh(v) else None) or "direct", "at": v.get("at") if _fresh(v) else now, "biz": s.owner_id}
    if b.door: kv_put(db, NSO, o.id, {"door": b.door, "store": s.id, "buyer": u.id, "owner": s.owner_id, "at": o.at})
    db.commit(); return {"ok": True}


@router.get("/me/doors")
def my_doors(orders: str = Query("", max_length=4200), chats: str = Query("", max_length=4200), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The doors of this business's own orders and 1:1 chats; ids that aren't its own are left out."""
    if not on(db, u): raise HTTPException(404, "Not available")
    out_o: dict[str, str] = {}; out_c: dict[str, str] = {}
    for oid in [x for x in orders.split(",") if x][:100]:
        o = db.get(S.ShopOrder, oid); s = _store_of_order(db, o, u.id) if o else None
        if s: out_o[oid] = door_of_order(db, o, s)
    for cid in [x for x in chats.split(",") if x][:100]:
        c = db.get(M.Conv, cid); ms = list(c.members or []) if c else []
        if c and not c.group and len(ms) == 2 and u.id in ms:
            other = next(x for x in ms if x != u.id); p = pair(db, u.id, other); out_c[cid] = p["door"] if _fresh(p) else "direct"
    return {"orders": out_o, "chats": out_c}
