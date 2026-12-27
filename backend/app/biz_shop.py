"""LoopVib Business steps 2 and 3 (14 Dec): the doors to what biz_tools already does, and bookings. Nothing is paid here.
  GET  /me/catalogue                     the owner's own items, also the hidden ones (add and change: POST/PATCH /store/products, kind physical)
  GET  /me/biz-orders?side=shop|buyer    orders and bookings, newest first (status moves: POST /biz-orders/{id}/status)
  POST /businesses/{biz}/enquiry         a question about an item, as a message in the 1:1 chat
  POST /businesses/{biz}/booking         a visit at a time (features.bizBooking OFF; the business switches it on in its chat tools)
  GET  /conv/{cid}/business              what the chat shows: shop, booking, broadcasts (customer) or labels and saved replies (business)"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import biz_tools as BT, models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["business-chat"])
BASE["features"].setdefault("bizBooking", False); META["bizBooking"] = ("chat", "vibeloop3", "normal", [])
AHEAD = 60 * BT.DAY; MAX_OPEN = 3


@router.get("/me/catalogue")
def my_catalogue(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    BT._need(db, u, "bizCatalog")
    return [{**BT._item(p), "stock": p.stock, "active": p.active} for p in db.scalars(select(M.Product).where(M.Product.creator_id == u.id, M.Product.kind == "physical").order_by(M.Product.at.desc()).limit(200))]


@router.get("/me/biz-orders")
def my_orders(side: Literal["shop", "buyer"] = "shop", limit: int = Query(50, ge=1, le=100), before: int | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .kvutil import kv_ms
    from .leaving import Leaving
    if not (BT._on(db, u, "bizCatalog") or BT._on(db, u, "bizBooking")): raise HTTPException(404, "Not available")
    q = select(M.KV).where(M.KV.ns == "bizorder", M.KV.value[side].as_string() == u.id)
    if before: q = q.where(kv_ms("at") < before)
    rows = [r.value for r in db.scalars(q.order_by(kv_ms("at").desc()).limit(limit + 1))]; more = len(rows) > limit; rows = rows[:limit]
    other = "buyer" if side == "shop" else "shop"; ids = {v[other] for v in rows if v.get(other)}; away = Leaving(db).load(ids)
    names = {p.id: p.name or p.handle for p in db.scalars(select(M.User).where(M.User.id.in_(ids or {""}))) if p.id not in away}
    return {"more": more, "items": [{"id": v["id"], "kind": v.get("kind", "order"), "status": v["status"], "at": v["at"], "when": v.get("when"), "note": v.get("note"), "total": v["total"],
             "items": [{"title": x.get("title"), "qty": x.get("qty")} for x in v["items"]], "with": names.get(v.get(other)), "convId": v.get("conv"), "moves": sorted(BT.moves_of(v, side == "shop"))} for v in rows]}


def _chat(db: Session, u: M.User, shop: M.User) -> M.Conv:
    from .leaving import gone_for
    from .routes_chat import open_dm, set_state
    from .routes_trust import assert_not_restricted
    if u.id == shop.id: raise HTTPException(400, "That's your own shop")
    assert_not_restricted(u)
    if gone_for(u, shop): raise HTTPException(404, "Shop not found")
    c = open_dm(db, u, shop); set_state(c, shop.id, request=False)      # as an order: a customer writing to a shop is no stranger's request
    return c

class AskIn(BaseModel): productId: str = Field(max_length=40); text: str = Field(min_length=1, max_length=500)

@router.post("/businesses/{biz}/enquiry")
def enquiry(biz: str, b: AskIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    from .routes_chat import MsgIn, send_into
    shop = BT._shop(db, u, biz); p = db.get(M.Product, b.productId)
    if not p or p.creator_id != biz or not p.active: raise HTTPException(404, "Item not found")
    if not b.text.strip(): raise HTTPException(400, "Write your question")
    c = _chat(db, u, shop); send_into(db, c, MsgIn(text=b.text.strip()), u, ref={"catalogue": BT._item(p) | {"shop": biz, "ask": True}})
    return {"convId": c.id}


def takes_bookings(db: Session, u: M.User, biz: str) -> bool:
    return BT._on(db, u, "bizBooking") and BT.tools(db, biz)["booking"]["on"] and BT.is_business(db, biz)

class BookIn(BaseModel): when: int; note: str = Field(default="", max_length=300)

@router.post("/businesses/{biz}/booking")
def book(biz: str, b: BookIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    from .routes_chat import add_message, publish_msg
    from .routes_meetings import check_words
    from .v2common import blocked_between
    shop = db.get(M.User, biz)
    if not shop or shop.suspended or not takes_bookings(db, u, biz) or blocked_between(db, u.id, biz): raise HTTPException(404, "This business doesn't take bookings here")
    now = M.now_ms(); note = b.note.strip()
    if not now < b.when <= now + AHEAD: raise HTTPException(400, "Choose a time in the next 60 days")
    if note: check_words(loose=(note,))
    c = _chat(db, u, shop); kv_lock(db, "bizcart", f"{u.id}:{biz}", [])      # two taps at once: the second waits and is counted
    mine = [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == "bizorder", M.KV.value["buyer"].as_string() == u.id, M.KV.value["shop"].as_string() == biz)) if r.value.get("kind") == "booking" and r.value["status"] in ("new", "accepted") and r.value["when"] > now]
    if any(v["when"] == b.when for v in mine): raise HTTPException(409, "You already asked for this time")
    if len(mine) >= MAX_OPEN: raise HTTPException(409, f"Up to {MAX_OPEN} open bookings with one business")
    oid = M.nid("bo"); text = f"Booking: {BT.when_text(b.when)}" + (f". {note}" if note else "")
    m = add_message(db, c, u, "text", text, ref={"order": {"id": oid, "kind": "booking", "when": b.when, "total": 0, "currency": "INR", "status": "new"}})
    db.add(M.KV(ns="bizorder", key=oid, value={"id": oid, "kind": "booking", "when": b.when, "note": note, "shop": biz, "buyer": u.id, "owner": u.id, "conv": c.id, "items": [], "total": 0, "status": "new", "at": now}))
    db.commit(); publish_msg(db, c, m); BT.after_message(db, c, m, u); BT._told(db, "new", biz, u.id, oid)
    return {"convId": c.id, "orderId": oid}


@router.get("/conv/{cid}/business")
def in_chat(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .leaving import gone_for
    from .routes_chat import get_conv
    from .v2common import blocked_between
    c = get_conv(db, cid, u); out: dict = {"mine": None, "shop": None}
    if len(c.members) != 2 or c.group: return out
    other = next((x for x in c.members if x != u.id), None); o = db.get(M.User, other) if other else None
    if not o: return out
    lab, rep = BT._on(db, u, "bizLabels"), BT._on(db, u, "bizReplies")
    pay = BT._on(db, u, "bizPay")
    if (lab or rep or pay) and BT.is_business(db, u.id):
        t = BT.tools(db, u.id); out["mine"] = {"labels": t["labels"] if lab else [], "picked": ((c.state or {}).get(u.id) or {}).get("bizLabels") or [], "replies": t["replies"] if rep else [], "pay": pay}
    from . import shop_hush as SH      # shopInHush: a store's own Shop in its chat; it wins over the simple catalogue, so a chat never shows two shops
    gone = o.suspended or gone_for(u, o) or blocked_between(db, u.id, o.id)
    if not gone and (sid := SH.share_store(db, u)): out["mine"] = {**(out["mine"] or {"labels": [], "picked": [], "replies": [], "pay": False}), "storeCards": sid}
    st = None if gone else SH.chat_store(db, u, o)
    if st and not BT.is_business(db, o.id): out["shop"] = {"id": o.id, "catalogue": False, "booking": False, "bookingText": "", "broadcasts": False, "optedIn": False, "store": st}
    if gone or not BT.is_business(db, o.id): return out
    # only what this business has opened itself: a person who merely has an ads account is not shown as a shop
    items = BT._on(db, u, "bizCatalog") and bool(db.scalar(select(func.count()).select_from(M.Product).where(M.Product.creator_id == o.id, M.Product.kind == "physical", M.Product.active.is_(True))))
    casts = BT._on(db, u, "bizBroadcast") and bool(((db.get(M.KV, ("bizlists", o.id)) or M.KV(value=[])).value)); yes = u.id in BT.opted(db, o.id); books = takes_bookings(db, u, o.id)
    if items or casts or yes or books: out["shop"] = {"id": o.id, "catalogue": items, "booking": books, "bookingText": BT.tools(db, o.id)["booking"]["text"] if books else "", "broadcasts": casts or yes, "optedIn": yes}
    if st: out["shop"] = {**(out["shop"] or {"id": o.id, "booking": False, "bookingText": "", "broadcasts": False, "optedIn": False}), "catalogue": False, "store": st}
    return out
