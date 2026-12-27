"""Food, catering and event planning (owner 28 Dec, the last item): the talk around a booking, on what exists. OFF under features.catering (vibeloop5's switch).
  chat(db, booking)                         the one Hush chat of a catering booking: the customer and the store's people, nobody owns it (home_services' way). Opened once, found again. id cvc_<bid>
  say(db, booking, text)                    a line in that chat: a step, a quote card, a paper. Words only; the money stays on the booking
  ticket(db, u, booking, text, category)    a support ticket of kind catering about this booking (support_desk + support_kinds): user type and booking in its meta; priority, assignee, open → closed and escalation are the desk's own
  notify(db, booking, step, side)           one plain notice per booking and step (KV cater / <bid>:<step>) to the customer, the store's people or both; the same step twice tells nobody again
  POST /catering/bookings/{bid}/chat {with: provider | team | support}     the doors of the app: customer–provider, owner–team, customer/provider–support
  GET /catering/tickets · POST /catering/tickets {bid, category, subject, details, attachments}
  GET /admin/catering/notices?bid=          what was told, to whom and when (support staff)"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import shop_admin as SA, models as M, models_shop as S, shop_base as B, support_desk as SD
from .config_resolver import BASE
from .db import get_db
from .feature_center import USER_OFF
from .feature_registry import META
from .perms import perm
from .security import audit, current_user

PART, NOBODY, NS, ROUTE = "catering", "loopvib", "cater", "CateringBooking"
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("shop", "vibeloop5", "normal", ["shop", "shopBookings"])); USER_OFF.add(PART)
router = APIRouter(tags=["catering"]); SUP = perm("support")
# step → (who hears it, title, line). c = the customer, p = the store's people, b = both. The words are the whole notice; nothing about money is decided here.
WORDS = {"registration": ("p", "Catering profile received", "Your catering page is with us for a look."), "asked": ("p", "New catering enquiry", "{what}: a customer asked. Answer or send a quote."),
         "quoteNeed": ("p", "Quote asked", "{what}: the customer wants a quote."), "quoteSent": ("c", "Quote ready", "{what}: the quote is in. Accept it or ask for a change."),
         "approval": ("c", "Please accept the quote", "{what}: the quote waits for your yes."), "pay": ("c", "Advance due", "{what}: pay the advance to hold the day."),
         "paying": ("p", "Customer says paid", "{what}: please confirm the payment came in."), "yes": ("c", "Booking confirmed", "{what}: the provider confirmed."),
         "balanceDue": ("c", "Balance due", "{what}: the balance is due before the event."), "menuFinal": ("b", "Menu to be final", "{what}: the menu must be final now."),
         "guestsFinal": ("b", "Guest count to be final", "{what}: the guest count must be final now."), "prep": ("c", "Preparation started", "{what}: the kitchen has started."),
         "ready": ("c", "Food is ready", "{what}: everything is ready."), "going": ("c", "On the way", "{what}: the team is on the way."), "came": ("b", "Event served", "{what}: done. Thank you."),
         "invoice": ("c", "Invoice ready", "{what}: the invoice is under the booking."), "review": ("c", "How was it?", "{what}: rate the food and the service."),
         "cancelAsk": ("p", "Cancellation asked", "{what}: the customer asks to cancel."), "cancelled": ("b", "Booking cancelled", "{what}: cancelled."), "no": ("c", "The provider said no", "{what}: this provider can't take it."),
         "missed": ("b", "Booking missed", "{what}: nobody came."), "refundDue": ("c", "Refund on its way", "{what}: the refund was started."), "refunded": ("c", "Refund done", "{what}: the refund is complete."),
         "disputed": ("b", "Dispute opened", "{what}: a person at LoopVib will look."), "ticket": ("b", "Ticket update", "{what}: your support ticket moved."), "planExpiry": ("p", "Your plan ends soon", "Renew to keep taking bookings.")}


def is_cater(r: S.ShopBooking | None) -> bool: return bool(r) and (isinstance((r.data or {}).get("cater"), dict) or (r.what or "").startswith(("Catering:", "Event:")))
def chat_id(bid: str) -> str: return f"cvc_{bid}"[:40]
def team(db: Session, r: S.ShopBooking) -> list[str]:
    s = db.get(S.ShopStore, r.store_id); return B.people_of(db, s, "orders") if s else []


def _conv(db: Session, cid: str, title: str, ids: list[str], r: S.ShopBooking, kind: str) -> M.Conv | None:
    from .routes_groups import G
    c = db.get(M.Conv, cid, with_for_update=True, populate_existing=True)
    if c: return c
    ids = [i for i in dict.fromkeys(ids) if i and db.get(M.User, i)]
    if len(ids) < 2: return None
    c = M.Conv(id=cid, title=title[:80], group=True, members=ids, created_by=NOBODY, module="hush", visibility="private",
               state={**{i: {} for i in ids}, G: {"owner": NOBODY, "admins": [], "approval": True, "shop": {"booking": r.id, "store": r.store_id, "customer": r.user_id, "kind": kind}}})
    db.add(c); db.flush(); return c

def chat(db: Session, r: S.ShopBooking) -> M.Conv | None:
    """Customer and the store's people. None when nobody else is there yet."""
    s = db.get(S.ShopStore, r.store_id)
    return _conv(db, chat_id(r.id), f"{r.what}: {s.name if s else ''}", [r.user_id, *team(db, r)], r, "provider")

def team_chat(db: Session, r: S.ShopBooking) -> M.Conv | None:
    """The store's owner and team about this booking; the customer is not in it."""
    return _conv(db, f"cvc_{r.id}_t"[:40], f"{r.what}: team", team(db, r), r, "team")

def say(db: Session, r: S.ShopBooking, text: str) -> bool:
    from .lift_chat import _fresh
    from .routes_chat import add_message
    from .session_end import after_commit
    c = db.get(M.Conv, chat_id(r.id), with_for_update=True, populate_existing=True)
    by = next((u for i in (c.members if c else []) if (u := db.get(M.User, i))), None)
    if not c or not by: return False
    add_message(db, c, by, "system", text[:1000]); after_commit(db, _fresh, list(c.members), c.id); return True


def ticket(db: Session, u: M.User, r: S.ShopBooking, text: str, category: str = "catering", subject: str = "", attachments: list[str] | None = None) -> M.Ticket:
    from . import support_kinds as K
    from .routes_speakup import new_code
    now = M.now_ms(); cat = category if category in SD.SUPPORT_CATS else "catering"; side = "provider" if u.id in team(db, r) else "customer"
    t = M.Ticket(code=new_code(db), reporter_id=u.id, category=cat, target_type="none", target_id=None, details=text.strip()[:2000], evidence=SD._attachments(db, u, attachments or []),
                 priority="high" if cat in ("payment", "refund_help") else "normal", status="open", at=now, updated_at=now, history=[{"at": now, "status": "open", "public": "We got it. Your ticket is in the queue."}])
    db.add(t); db.flush()
    m = {"module": "hush", "subject": (subject or r.what or "Catering booking").strip()[:120], "department": SD.route(db, cat, "hush", text), "booking": r.id, "userType": side, "about": {"type": "booking", "id": r.id}}
    K.start(db, t, m); SD._save_meta(db, t.id, m); audit(db, u.handle, "support.create", f"{t.code} hush/{cat} catering {r.id}")
    return t


def notify(db: Session, r: S.ShopBooking, step: str, side: str = "auto") -> int:
    """side: auto (the step's own), c, p or b. Returns how many were told; 0 when this step was told before."""
    w = WORDS.get(step)
    if not w or db.get(M.KV, (NS, f"{r.id}:{step}")): return 0
    to, title, line = w; to = side if side in ("c", "p", "b") else to
    ids = [i for i in dict.fromkeys([*([r.user_id] if to in ("c", "b") else []), *(team(db, r) if to in ("p", "b") else [])]) if i]
    body = line.format(what=(r.what or "Catering")[:60])
    for i in ids: B.tell(db, i, title, body, ROUTE, r.id)
    say(db, r, body)
    db.add(M.KV(ns=NS, key=f"{r.id}:{step}", value={"at": M.now_ms(), "to": ids, "title": title})); db.flush()
    return len(ids)


# ---------------------------------------------------------------- the doors of the app
def _booking(db: Session, u: M.User, bid: str) -> tuple[S.ShopBooking, bool]:
    r = db.get(S.ShopBooking, bid); s = db.get(S.ShopStore, r.store_id) if r else None
    from .realtime import feature
    here = B.on(db, u, PART, s) if PART in SA.PARTS else (feature(db, u, "catering") is True and B.on(db, u, "shopBookings", s))      # the place rules once vibeloop5 lists the part
    if not r or not is_cater(r) or not here: raise HTTPException(404, "Not available")
    mine = u.id in team(db, r)
    if r.user_id != u.id and not mine: raise HTTPException(404, "Not available")
    return r, mine

class ChatIn(BaseModel): with_: Literal["provider", "team", "support"] = Field(alias="with"); text: str = Field(default="", max_length=2000)

@router.post("/catering/bookings/{bid}/chat")
def open_chat(bid: str, b: ChatIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r, mine = _booking(db, u, bid)
    if b.with_ == "support":
        from .routes_speakup import gate
        gate(db, u); t = ticket(db, u, r, b.text or f"About my catering booking {r.what}", "catering"); db.commit(); return {"ticket": SD.view(db, t)}
    if b.with_ == "team" and not mine: raise HTTPException(403, "Only the store's team")
    c = chat(db, r) if b.with_ == "provider" else team_chat(db, r)
    if not c: raise HTTPException(409, "Nobody else is in this chat yet")
    db.commit(); return {"chat": c.id, "members": len(c.members or [])}

class TicketIn(BaseModel):
    bid: str = Field(min_length=3, max_length=40); category: str = Field(default="catering", max_length=30); subject: str = Field(default="", max_length=120)
    details: str = Field(min_length=10, max_length=2000); attachments: list[str] = Field(default_factory=list, max_length=10)

@router.post("/catering/tickets")
def new_ticket(b: TicketIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_speakup import gate
    r, _ = _booking(db, u, b.bid); gate(db, u)
    t = ticket(db, u, r, b.details, b.category, b.subject, b.attachments); db.commit(); return SD.view(db, t)

@router.get("/catering/tickets")
def my_tickets(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if feature(db, u, "catering") is not True: raise HTTPException(404, "Not available")
    rows = list(db.scalars(select(M.Ticket).where(M.Ticket.reporter_id == u.id).order_by(M.Ticket.at.desc()).limit(200)))
    ms = SD.metas(db, [t.id for t in rows])
    return {"items": [{**SD.view(db, t), "booking": ms[t.id]["booking"], "userType": ms[t.id].get("userType")} for t in rows if (ms.get(t.id) or {}).get("booking")][:50]}

@router.get("/admin/catering/notices")
def notices(bid: str = Query(min_length=3, max_length=40), a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    rows = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like(f"{bid}:%")))
    return {"items": sorted(({"step": k.key.split(":", 1)[1], **(k.value or {})} for k in rows), key=lambda x: x.get("at", 0))}
