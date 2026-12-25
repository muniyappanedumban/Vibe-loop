"""R163 small-business toolkit for chats (parity list rows 1, 2, 3, 12, 13). Each part has its own switch, OFF:
  bizAway       away message: an automatic reply outside the business's hours (India time), at most once a day per chat
  bizGreeting   greeting message: an automatic first reply to somebody who writes for the first time (again after 14 days of silence)
  bizLabels     the business's own labels on its chats ("new customer", "paid"); only the business sees them
  bizReplies    saved replies with a short word, the app offers them while typing ("/thanks")
  bizStats      how many chats and messages, and how many were answered, over 7 or 30 days (counts only, no words)
Who counts as a business: the owner of an ads business account that isn't suspended or rejected. Automatic replies only in 1:1 chats,
never to a blocked person or in a group, never an answer to an answer. Stored in KV "biztools" per business owner.
  GET/PUT /me/biz-tools            GET /me/biz-tools/stats?days=7|30
  PUT /conv/{cid}/biz-labels {labels: [ids]}"""
import datetime as dt
from typing import Literal
import re
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .kvutil import kv_ms
from .ratelimit import write_limit
from .feature_registry import META
from .security import audit, current_user

router = APIRouter(tags=["business-chat"])
NS = "biztools"; DAY = 86_400_000; IST = dt.timezone(dt.timedelta(hours=5, minutes=30)); QUIET = 14 * DAY
PARTS = ("bizAway", "bizGreeting", "bizLabels", "bizReplies", "bizStats")
for _k in PARTS: BASE["features"].setdefault(_k, False); META[_k] = ("chat", "vibeloop3", "normal", [])
DEFAULT = {"away": {"on": False, "text": "", "days": [0, 1, 2, 3, 4, 5], "from": "09:00", "to": "19:00"}, "greeting": {"on": False, "text": ""}, "labels": [], "replies": [], "booking": {"on": False, "text": ""}}
HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _on(db: Session, u: M.User | None, part: str) -> bool:
    from .realtime import feature
    return bool(u and feature(db, u, part))

def is_business(db: Session, uid: str) -> bool:
    from . import models_ads as A
    return bool(db.scalar(select(A.Advertiser.id).where(A.Advertiser.owner_id == uid, A.Advertiser.status.not_in(("suspended", "rejected"))).limit(1)))

def tools(db: Session, uid: str) -> dict:
    r = db.get(M.KV, (NS, uid)); v = (r.value if r else None) or {}
    return {**DEFAULT, **{k: v[k] for k in DEFAULT if k in v}}

def _need(db: Session, u: M.User, part: str | None = None):
    if not any(_on(db, u, p) for p in ([part] if part else (*PARTS, "bizBroadcast", "bizCatalog", "bizBooking"))): raise HTTPException(404, "Not available")
    if not is_business(db, u.id): raise HTTPException(403, "Business chat tools are for business accounts")


class AwayIn(BaseModel):
    on: bool = False; text: str = Field(default="", max_length=500); days: list[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4, 5], max_length=7)
    from_: str = Field(default="09:00", alias="from"); to: str = "19:00"
    @field_validator("days")
    @classmethod
    def _d(cls, v):
        if any(d not in range(7) for d in v): raise ValueError("days are 0 (Monday) to 6 (Sunday)")
        return sorted(set(v))
    @field_validator("from_", "to")
    @classmethod
    def _t(cls, v):
        if not HHMM.match(v): raise ValueError("a time is HH:MM")
        return v
class GreetIn(BaseModel): on: bool = False; text: str = Field(default="", max_length=500)
class LabelIn(BaseModel): id: str = Field(min_length=1, max_length=20, pattern=r"^[a-z0-9_-]+$"); name: str = Field(min_length=1, max_length=30); color: str = Field(default="#6B7280", pattern=r"^#[0-9A-Fa-f]{6}$")
class ReplyIn(BaseModel): short: str = Field(min_length=1, max_length=20, pattern=r"^[a-z0-9_-]+$"); text: str = Field(min_length=1, max_length=1000)
class ToolsIn(BaseModel):
    away: AwayIn | None = None; greeting: GreetIn | None = None; booking: GreetIn | None = None; labels: list[LabelIn] | None = Field(default=None, max_length=20); replies: list[ReplyIn] | None = Field(default=None, max_length=50)


@router.get("/me/biz-tools")
def get_tools(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); t = tools(db, u.id)
    return {**t, "parts": {p: _on(db, u, p) for p in (*PARTS, "bizBroadcast", "bizCatalog", "bizPay", "bizBooking")}}

@router.put("/me/biz-tools")
def put_tools(b: ToolsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    from .routes_meetings import check_words
    _need(db, u); r = kv_lock(db, NS, u.id); v = {**DEFAULT, **(r.value or {})}
    for part, key, val in (("bizAway", "away", b.away), ("bizGreeting", "greeting", b.greeting), ("bizLabels", "labels", b.labels), ("bizReplies", "replies", b.replies), ("bizBooking", "booking", b.booking)):
        if val is None: continue
        if not _on(db, u, part): raise HTTPException(404, f"{part} isn't available")
        if key in ("away", "greeting", "booking"):
            x = val.model_dump(by_alias=True)
            if x["on"] and key != "booking" and not x["text"].strip(): raise HTTPException(400, f"Write the {key} message first")
            if x["text"].strip(): check_words(loose=(x["text"],))
            v[key] = {**x, "text": x["text"].strip()}
        else:
            ids = [x.id if key == "labels" else x.short for x in val]
            if len(set(ids)) != len(ids): raise HTTPException(400, "Each one needs its own name")
            for x in val:
                if key == "replies": check_words(loose=(x.text,))
            v[key] = [x.model_dump() for x in val]
    r.value = v; audit(db, u.handle, "biz_tools.save", ",".join(k for k in ("away", "greeting", "labels", "replies", "booking") if getattr(b, k) is not None)); db.commit()
    return get_tools(u, db)


class ConvLabelsIn(BaseModel): labels: list[str] = Field(max_length=10)

@router.put("/conv/{cid}/biz-labels")
def label_chat(cid: str, b: ConvLabelsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_chat import get_conv, set_state
    _need(db, u, "bizLabels"); c = db.get(M.Conv, cid, with_for_update=True, populate_existing=True)
    if not c or u.id not in c.members: raise HTTPException(404, "Conversation not found")
    get_conv(db, cid, u); known = {x["id"] for x in tools(db, u.id)["labels"]}
    if set(b.labels) - known: raise HTTPException(400, "Unknown label")
    set_state(c, u.id, bizLabels=list(dict.fromkeys(b.labels))); db.commit(); return {"convId": cid, "labels": list(dict.fromkeys(b.labels))}


@router.get("/me/biz-tools/stats")
def stats(days: int = Query(7), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Counts of the business's own 1:1 chats. Words are never read."""
    _need(db, u, "bizStats")
    if days not in (7, 30): raise HTTPException(422, "days is 7 or 30")
    since = M.now_ms() - days * DAY; C, X = M.Conv, M.ChatMsg
    from sqlalchemy import cast
    from sqlalchemy.dialects.postgresql import JSONB
    mine = select(C.id).where(C.group.is_(False), cast(C.members, JSONB).contains([u.id])).scalar_subquery()      # 1:1 chats of this business, also older ones that have no pair key
    live = (X.conv_id.in_(mine), X.at >= since, X.deleted.is_(False), X.send_at.is_(None))
    got = dict(db.execute(select(X.conv_id, func.count()).where(*live, X.sender != u.id).group_by(X.conv_id)).all())
    sent = dict(db.execute(select(X.conv_id, func.count()).where(*live, X.sender == u.id).group_by(X.conv_id)).all())
    auto = db.scalar(select(func.count()).where(X.conv_id.in_(mine), X.sender == u.id, X.at >= since, X.meta["auto"].as_string().is_not(None))) or 0
    return {"days": days, "chats": len(got), "received": sum(got.values()), "sent": sum(sent.values()), "automatic": int(auto),
            "answered": sum(1 for cid in got if sent.get(cid)), "note": "Counts only. Automatic replies are counted as sent, and also on their own."}


# ---------- automatic replies ----------
def _open_now(away: dict, now: int) -> bool:
    t = dt.datetime.fromtimestamp(now / 1000, IST); hm = t.strftime("%H:%M")
    if t.weekday() not in away["days"]: return False
    return away["from"] <= hm < away["to"] if away["from"] < away["to"] else (hm >= away["from"] or hm < away["to"])      # over midnight

def after_message(db: Session, c: M.Conv, m: M.ChatMsg, sender: M.User) -> M.ChatMsg | None:
    """From the send path, after the customer's message is saved: at most one automatic reply. Never raises: a chat is never stopped by this."""
    try:
        if c.group or len(c.members or []) != 2 or m.sender != sender.id or (m.meta or {}).get("auto") or m.send_at: return None      # an encrypted message counts too: the reply needs only "a message arrived", never its words (vibeloop7, journey C)
        biz = db.get(M.User, next(i for i in c.members if i != sender.id))
        if not biz or biz.suspended or not is_business(db, biz.id): return None
        from .v2common import blocked_between
        if blocked_between(db, biz.id, sender.id): return None
        t = tools(db, biz.id); now = M.now_ms(); X = M.ChatMsg
        before = db.scalar(select(func.max(X.at)).where(X.conv_id == c.id, X.sender == sender.id, X.id != m.id)) or 0      # this customer's last message before
        kind = text = None
        if _on(db, biz, "bizGreeting") and t["greeting"]["on"] and (not before or now - before > QUIET): kind, text = "greeting", t["greeting"]["text"]
        elif _on(db, biz, "bizAway") and t["away"]["on"] and not _open_now(t["away"], now):
            last = db.scalar(select(func.max(X.at)).where(X.conv_id == c.id, X.sender == biz.id, X.meta["auto"].as_string() == "away"))
            if not last or now - last > DAY: kind, text = "away", t["away"]["text"]
        if not kind or not text: return None
        from .routes_chat import add_message, publish_msg
        with db.begin_nested(): r = add_message(db, c, biz, "text", text, meta={"auto": kind})
        db.commit(); publish_msg(db, c, r); return r
    except Exception:
        db.rollback(); __import__("logging").getLogger("vibeloop").exception("business automatic reply failed"); return None


# ---------- broadcast lists (row 4): only people who said yes, with limits against spam ----------
BASE["features"].setdefault("bizBroadcast", False); META["bizBroadcast"] = ("chat", "vibeloop3", "normal", [])
OPTIN = "bizoptin"; MAX_LIST = 256

def opted(db: Session, biz: str) -> set:
    r = db.get(M.KV, (OPTIN, biz)); return set((r.value if r else None) or [])

class OptIn(BaseModel): on: bool

@router.put("/businesses/{biz}/broadcasts")
def opt_in(biz: str, b: OptIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The customer's own yes or no to a business's broadcasts. A no is always possible, also with the switch off."""
    from .kvutil import kv_lock
    if b.on and not _on(db, u, "bizBroadcast"): raise HTTPException(404, "Not available")
    if b.on and not is_business(db, biz): raise HTTPException(404, "Business not found")
    r = kv_lock(db, OPTIN, biz, []); s = set(r.value or [])
    (s.add if b.on else s.discard)(u.id); r.value = sorted(s); db.commit(); return {"business": biz, "on": b.on}

class ListIn(BaseModel): name: str = Field(min_length=1, max_length=40); members: list[str] = Field(max_length=MAX_LIST)

@router.get("/me/broadcast-lists")
def my_lists(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .leaving import Leaving
    _need(db, u, "bizBroadcast"); r = db.get(M.KV, ("bizlists", u.id)); ids = opted(db, u.id); away = Leaving(db).load(ids)      # who is leaving or erased isn't on a list the business sees
    yes = {i for i in ids if i not in away}
    return {"lists": [{**x, "members": [i for i in x["members"] if i in yes]} for x in ((r.value if r else None) or [])], "optedIn": len(yes),
            "people": [{"id": p.id, "name": p.name or p.handle} for p in db.scalars(select(M.User).where(M.User.id.in_(yes or {""}), M.User.suspended.is_(False)).order_by(M.User.name).limit(1000))]}

@router.put("/me/broadcast-lists/{lid}")
def put_list(lid: str, b: ListIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    _need(db, u, "bizBroadcast")
    if not re.match(r"^[a-z0-9_-]{1,20}$", lid): raise HTTPException(400, "A list name is a short word")
    if set(b.members) - opted(db, u.id): raise HTTPException(409, "Only people who said yes to your broadcasts can be on a list")
    from .leaving import Leaving
    away = Leaving(db).load(b.members)
    if any(i in away for i in b.members): raise HTTPException(409, "Someone on this list is no longer on LoopVib")      # the leaving rule, before the list (with its name) is kept
    r = kv_lock(db, "bizlists", u.id, []); ls = [x for x in (r.value or []) if x["id"] != lid]
    if len(ls) >= 10: raise HTTPException(409, "Up to 10 lists")
    r.value = [*ls, {"id": lid, "name": b.name.strip(), "members": list(dict.fromkeys(b.members))}]; db.commit(); return my_lists(u, db)

class CastIn(BaseModel): text: str = Field(min_length=1, max_length=1000)

@router.post("/me/broadcast-lists/{lid}/send")
def cast(lid: str, b: CastIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Each person gets it in their own 1:1 chat with the business. Who said no since, blocked, or left: skipped."""
    from .kvutil import kv_lock
    from .routes_chat import open_dm
    from .routes_meetings import check_words
    from .user_app import setting
    from .v2common import blocked_between
    from .routes_trust import assert_not_restricted
    from .leaving import gone_for
    _need(db, u, "bizBroadcast"); assert_not_restricted(u); check_words(loose=(b.text,))
    most = int(setting(db, "limits.bizBroadcastsPerDay", u) or 2)
    log = kv_lock(db, "bizcast", u.id, []); now = M.now_ms(); recent = [x for x in (log.value or []) if x > now - DAY]
    if len(recent) >= most: raise HTTPException(429, f"Up to {most} broadcasts a day")
    lst = next((x for x in ((db.get(M.KV, ("bizlists", u.id)) or M.KV(value=[])).value or []) if x["id"] == lid), None)
    if not lst: raise HTTPException(404, "List not found")
    from .biz_plan import MUTE
    quiet = {k.partition(":")[0] for k in db.scalars(select(M.KV.key).where(M.KV.ns == MUTE, M.KV.key.in_([f"{i}:{u.id}" for i in lst["members"]]), kv_ms("until") > now))}      # "mute for a month" (bizMessagePlan)
    yes = opted(db, u.id) - quiet; sent = []
    log.value = [*recent, now]; db.commit()      # counted before sending: a second tap waits and is refused
    for uid in [i for i in lst["members"] if i in yes]:
        t = db.get(M.User, uid)
        if not t or t.suspended or gone_for(u, t) or blocked_between(db, u.id, uid): continue
        try:      # the one send path: the business's restrictions, spam rules and the person's own "who can message me" (vibeloop2)
            from .routes_chat import MsgIn, send_into
            send_into(db, open_dm(db, u, t), MsgIn(text=b.text.strip()), u, ref={"broadcast": lid}, broadcast=True); sent.append(uid)
        except HTTPException: db.rollback()      # their chat rules say no: skipped
    audit(db, u.handle, "biz.broadcast", f"{lid} to {len(sent)}"); db.commit()
    return {"sent": len(sent), "skipped": len(lst["members"]) - len(sent)}


# ---------- catalogue, cart and order in a chat (row 5; R164 catalogue card). Nothing is paid here: payments in chat come last and stay OFF ----------
BASE["features"].setdefault("bizCatalog", False); META["bizCatalog"] = ("chat", "vibeloop3", "normal", [])

def _item(p: M.Product) -> dict:
    return {"id": p.id, "title": p.title, "desc": p.desc, "price": p.price, "currency": "INR", "kind": p.kind, "picture": p.preview_url, "inStock": p.stock is None or p.stock > 0}

def _shop(db: Session, u: M.User, biz: str) -> M.User:
    from .v2common import blocked_between
    if not _on(db, u, "bizCatalog"): raise HTTPException(404, "Not available")
    b = db.get(M.User, biz)
    if not b or b.suspended or not is_business(db, biz) or (u.id != biz and blocked_between(db, u.id, biz)): raise HTTPException(404, "Shop not found")
    return b

@router.get("/businesses/{biz}/catalogue")
def catalogue(biz: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _shop(db, u, biz)
    return [_item(p) for p in db.scalars(select(M.Product).where(M.Product.creator_id == biz, M.Product.active.is_(True)).order_by(M.Product.at.desc()).limit(200))]

class Line(BaseModel): productId: str = Field(max_length=40); qty: int = Field(ge=1, le=99)
class CartIn(BaseModel): items: list[Line] = Field(max_length=30)

def _lines(db: Session, biz: str, items: list) -> tuple[list, int]:
    out = []; total = 0
    for x in items:
        p = db.get(M.Product, x["productId"])
        if not p or p.creator_id != biz or not p.active: continue      # gone from the shop since: left out
        out.append({"productId": p.id, "title": p.title, "qty": x["qty"], "price": p.price, "inStock": p.stock is None or p.stock >= x["qty"]}); total += p.price * x["qty"]
    return out, total

@router.get("/businesses/{biz}/cart")
def get_cart(biz: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _shop(db, u, biz); r = db.get(M.KV, ("bizcart", f"{u.id}:{biz}")); lines, total = _lines(db, biz, (r.value if r else None) or [])
    return {"items": lines, "total": total, "currency": "INR", "note": "Prices include GST where the shop charges it. You pay the shop as you agree in the chat."}

@router.put("/businesses/{biz}/cart")
def put_cart(biz: str, b: CartIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .kvutil import kv_put
    _shop(db, u, biz)
    if biz == u.id: raise HTTPException(400, "That's your own shop")
    for x in b.items:
        p = db.get(M.Product, x.productId)
        if not p or p.creator_id != biz or not p.active: raise HTTPException(404, "Item not found")
        if p.kind == "physical" and not p.price: raise HTTPException(409, "Ask the shop for the price of this one")
    merged: dict[str, int] = {}
    for x in b.items: merged[x.productId] = min(99, merged.get(x.productId, 0) + x.qty)
    kv_put(db, "bizcart", f"{u.id}:{biz}", [{"productId": k, "qty": n} for k, n in merged.items()]); db.commit(); return get_cart(biz, u, db)

@router.post("/businesses/{biz}/cart/order")
def send_order(biz: str, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    """The cart goes to the shop as one message in the 1:1 chat; the shop answers there. Nothing is charged or held."""
    from .kvutil import kv_lock
    from .routes_chat import add_message, open_dm, publish_msg
    from .routes_trust import assert_not_restricted
    assert_not_restricted(u); shop = _shop(db, u, biz); r = kv_lock(db, "bizcart", f"{u.id}:{biz}", []); lines, total = _lines(db, biz, r.value or [])
    if not lines: raise HTTPException(409, "Your cart is empty")
    if not all(x["inStock"] for x in lines): raise HTTPException(409, "Something in your cart is sold out. Change the cart first")
    c = open_dm(db, u, shop)
    from .routes_chat import set_state
    set_state(c, shop.id, request=False)      # an order to the shop's own catalogue is no stranger's request (as a lead form, lead_billing)
    text = "Order: " + ", ".join(f"{x['qty']} × {x['title']}" for x in lines) + f". Total ₹{total / 100:,.2f}"
    oid = M.nid("bo")
    m = add_message(db, c, u, "text", text[:1000], ref={"order": {"id": oid, "items": lines, "total": total, "currency": "INR", "status": "new"}})
    db.add(M.KV(ns="bizorder", key=oid, value={"id": oid, "shop": shop.id, "buyer": u.id, "conv": c.id, "items": lines, "total": total, "status": "new", "at": M.now_ms(), "owner": u.id}))
    r.value = []; db.commit(); publish_msg(db, c, m); after_message(db, c, m, u)      # the shop's greeting or away reply, as for any message
    _told(db, "new", shop.id, u.id, oid)
    return {"convId": c.id, "messageId": m.id, "orderId": oid, "total": total}

def _told(db: Session, event: str, shop: str, buyer: str, oid: str):
    """R169 §11: vibeloop7's business_notify.order_event (its own switch, OFF). Skipped while that module isn't there."""
    try: from .business_notify import order_event
    except ImportError: return
    try: order_event(db, event, shop, buyer, oid); db.commit()
    except Exception: db.rollback(); __import__("logging").getLogger("vibeloop").exception("order notice failed")

BOOKING_MOVES = {"new": {"accepted", "cancelled"}, "accepted": {"done", "cancelled"}}      # a visit has no "ready" step
# who may move an order to what: the shop runs it, the buyer can only call it off early
SHOP_MOVES = {"new": {"accepted", "cancelled"}, "accepted": {"ready", "cancelled"}, "ready": {"done", "cancelled"}}
BUYER_MOVES = {"new": {"cancelled"}, "accepted": {"cancelled"}}
def moves_of(v: dict, shop: bool) -> set:
    return ((BOOKING_MOVES if v.get("kind") == "booking" else SHOP_MOVES) if shop else BUYER_MOVES).get(v["status"], set())

def when_text(ms: int) -> str:
    d = dt.datetime.fromtimestamp(ms / 1000, IST); return f"{d:%a} {d.day} {d:%b}, {d.hour % 12 or 12}:{d:%M} {d:%p}"

SAYS = {"accepted": "Order accepted", "ready": "Order ready", "done": "Order completed", "cancelled": "Order cancelled"}

class StatusIn(BaseModel): status: Literal["accepted", "ready", "done", "cancelled"]

@router.get("/biz-orders/{oid}")
def order_now(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """How an order stands, for its card in the chat: either side, with what they may do next."""
    r = db.get(M.KV, ("bizorder", oid))
    if not r or u.id not in (r.value["shop"], r.value["buyer"]): raise HTTPException(404, "Order not found")
    shop = u.id == r.value["shop"]
    return {"orderId": oid, "status": r.value["status"], "total": r.value["total"], "role": "shop" if shop else "buyer", "moves": sorted(moves_of(r.value, shop)), "kind": r.value.get("kind", "order"), "when": r.value.get("when")}

@router.post("/biz-orders/{oid}/status")
def order_status(oid: str, b: StatusIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):      # each step is a chat message: the same write limit
    """The shop accepts, readies, completes or cancels; the buyer may cancel while it is new or accepted. Each step is said in the chat."""
    from .kvutil import kv_lock
    from .leaving import gone_for
    from .routes_chat import add_message, publish_msg
    from .v2common import blocked_between
    r0 = db.get(M.KV, ("bizorder", oid))
    if not r0 or u.id not in (r0.value["shop"], r0.value["buyer"]): raise HTTPException(404, "Order not found")
    r = kv_lock(db, "bizorder", oid); v = dict(r.value); other = v["buyer"] if u.id == v["shop"] else v["shop"]
    if blocked_between(db, u.id, other) or gone_for(u, db.get(M.User, other)): raise HTTPException(404, "Order not found")
    visit = v.get("kind") == "booking"
    if b.status not in moves_of(v, u.id == v["shop"]): raise HTTPException(409, f"This {'booking' if visit else 'order'} is {v['status']}: it can't be {b.status} now")
    if b.status == "ready" and not visit and _on(db, u, "orderProof") and _on(db, u, "orderProofMust"):
        from .shop_proof import packed
        if not packed(v): raise HTTPException(409, "Add the packing photos first")
    v.update(status=b.status, updatedAt=M.now_ms(), by=u.id); r.value = v
    c = db.get(M.Conv, v["conv"]); m = None
    if c and u.id in c.members:
        said = f"{SAYS[b.status].replace('Order', 'Booking')} · {when_text(v['when'])}" if visit else f"{SAYS[b.status]} · ₹{v['total'] / 100:,.2f}"
        m = add_message(db, c, u, "text", said, meta={"auto": "order"}, ref={"order": {"id": oid, "status": b.status, "total": v["total"], "currency": "INR"}})
    db.commit()
    if m: publish_msg(db, c, m)
    _told(db, b.status, v["shop"], v["buyer"], oid)
    return {"orderId": oid, "status": b.status}

class CardIn(BaseModel): productId: str = Field(max_length=40)

@router.post("/conv/{cid}/catalogue-card")
def card(cid: str, b: CardIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """R164: the shop puts one of its items in a chat as a card; the other person can add it to the cart."""
    from .routes_chat import MsgIn, get_conv, send_into
    _need(db, u, "bizCatalog"); c = get_conv(db, cid, u); p = db.get(M.Product, b.productId)
    if not p or p.creator_id != u.id or not p.active: raise HTTPException(404, "Item not found")
    return send_into(db, c, MsgIn(text=f"{p.title} · ₹{p.price / 100:,.2f}"), u, ref={"catalogue": _item(p) | {"shop": u.id}})


# ---------- paying a shop in the chat (row 6), through the existing gateways: UPI and every other way the gateway offers. features.bizPay OFF ----------
# A business asks for the amount of an order in the chat; the customer pays the business like any sale in the store (the business is paid out as
# a creator is, after the platform fee). Not person-to-person money: nobody sends money to a friend here. Nothing moves while money is off.
BASE["features"].setdefault("bizPay", False); META["bizPay"] = ("money", "vibeloop3", "money", ["money", "bizCatalog"])

class AskPayIn(BaseModel): amount: int = Field(ge=100, le=10_000_000); note: str = Field(default="", max_length=200)

@router.post("/conv/{cid}/pay-request")
def ask_pay(cid: str, b: AskPayIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    import secrets
    from .routes_chat import MsgIn, get_conv, send_into
    from .routes_meetings import check_words
    _need(db, u, "bizPay"); c = get_conv(db, cid, u)
    if c.group or len(c.members) != 2: raise HTTPException(400, "Only in a chat with one customer")
    if b.note: check_words(b.note)
    buyer = next(i for i in c.members if i != u.id); rid = "bpr_" + secrets.token_hex(6)
    db.add(M.KV(ns="bizpay", key=rid, value={"conv": cid, "biz": u.id, "buyer": buyer, "amount": b.amount, "note": b.note.strip(), "status": "open", "orderId": None, "at": M.now_ms()}))
    return send_into(db, c, MsgIn(text=f"Payment requested: ₹{b.amount / 100:,.2f}" + (f" · {b.note.strip()}" if b.note.strip() else "")), u, ref={"payRequest": {"id": rid, "amount": b.amount, "currency": "INR"}})

@router.post("/pay-requests/{rid}/pay")
def pay(rid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_money import create_order, gate
    r = db.get(M.KV, ("bizpay", rid), with_for_update=True, populate_existing=True); v = (r.value if r else None) or {}
    if not v or v["buyer"] != u.id: raise HTTPException(404, "Payment request not found")
    if not _on(db, u, "bizPay"): raise HTTPException(404, "Not available")
    gate(db, u, "money")
    if v["status"] == "paid": raise HTTPException(409, "Already paid")
    if v["status"] == "refunded": raise HTTPException(409, "This money was given back. Ask the shop for a new request")
    biz = db.get(M.User, v["biz"])
    if not biz or biz.suspended or not is_business(db, biz.id): raise HTTPException(409, "This shop can't take payments now")
    from .v2common import blocked_between
    from .leaving import gone_for
    if blocked_between(db, u.id, biz.id) or gone_for(u, biz): raise HTTPException(404, "Payment request not found")      # a shop that is leaving takes no new payment
    def link(o): r.value = {**v, "orderId": o.id}
    return create_order(db, u, kind="shop", ref_id=rid, creator_id=biz.id, amount=v["amount"], currency="INR", provider=None, description=f"Order with {biz.name or biz.handle}"[:120], note=rid, on_created=link)

def shop_money_back(db: Session, o: M.Order) -> None:
    """routes_recon.finalize, after a full refund (vl5 26 Dec): the chat's pay request no longer says paid."""
    r = db.get(M.KV, ("bizpay", o.ref_id), with_for_update=True, populate_existing=True)
    if r and r.value.get("orderId") == o.id and r.value.get("status") == "paid": r.value = {**r.value, "status": "refunded", "refundedAt": M.now_ms()}; db.flush()

def on_shop_paid(db: Session, o: M.Order) -> None:
    """From mark_paid, once per order: the request is paid and both are told in their chat."""
    r = db.get(M.KV, ("bizpay", o.ref_id), with_for_update=True, populate_existing=True)
    if not r or r.value.get("status") == "paid": return
    r.value = {**r.value, "status": "paid", "orderId": o.id, "paidAt": M.now_ms()}
    c = db.get(M.Conv, r.value["conv"]); biz = db.get(M.User, r.value["biz"])
    if c and biz:
        from .routes_chat import add_message
        add_message(db, c, biz, "text", f"Paid: ₹{o.amount / 100:,.2f}. Thank you!", meta={"auto": "paid"}, ref={"payRequest": {"id": o.ref_id, "amount": o.amount, "currency": "INR", "status": "paid"}})
