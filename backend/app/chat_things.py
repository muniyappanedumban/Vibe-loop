"""Something of mine as a card in a chat (owner 27 Dec: everything also usable from chat; chatThings, OFF): a booking, a shop order, a ride, a ticket, a Hood event, an offer of my store, a parcel I sent.
  GET  /me/chat-things          what I can send now, each only while its own part is on for me
  POST /bridge/share {type: "thing", id: "<kind>:<id>"}      the ordinary share of routes_chat, with its rules
The message keeps the kind, the id and whose it is, nothing else. What the card says is made at each reading, so it shows how things stand now, and says nothing any more once the thing,
its part or its owner is gone. Never on a card: codes, prices, addresses of people, ticket numbers, seats, notes, where somebody is. A forwarded card says nothing: only the owner sends it."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_base as B
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .models_lift import LiftOrder
from .security import current_user

KEY, DAY, MOST = "chatThings", 86_400_000, 10
BASE["features"].setdefault(KEY, False); META[KEY] = ("core", "vibeloop2", "normal", [])
router = APIRouter(tags=["chat-things"])
GONE = {"gone": True, "title": "This isn't shown any more"}
RIDE = ("asking", "paying", "booked", "here", "riding")


def _on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, KEY) is True

def _cut(t) -> str: return str(t or "").strip()[:120]

def _door(db: Session, me: M.User, s: S.ShopStore) -> str | None:
    """The store's id for a reader who could open its page anyway (GET /shop/stores/{id}); nobody else gets a door that leads nowhere."""
    return s.id if s.state == "open" and B.on(db, me) and not B.seller_gone(db, me, s) else None

# ---- each kind: the card of one thing of `u`, or None. Read by its owner's rights; `me` is who looks at it.
def booking(db: Session, u: M.User, i: str, me: M.User) -> dict | None:
    r = db.get(S.ShopBooking, i); s = db.get(S.ShopStore, r.store_id) if r and r.user_id == u.id else None
    if not s or not B.on(db, u, "shopBookings", s): return None
    c = {"title": _cut(r.what), "at": r.from_at, "people": r.people, "state": r.state}
    if (r.data or {}).get("home"): return {**c, "line": "", "store": None, **({"home": True} if me.id == u.id else {})}      # a helper who comes to a home: a person, so not named to others
    return {**c, "line": _cut(s.name), "store": _door(db, me, s)}

def order(db: Session, u: M.User, i: str, me: M.User) -> dict | None:
    o = db.get(S.ShopOrder, i)
    if not o or o.buyer_id != u.id or not B.on(db, u): return None
    ps = db.execute(select(S.ShopOrderPart.state, S.ShopStore.name).join(S.ShopStore, S.ShopStore.id == S.ShopOrderPart.store_id).where(S.ShopOrderPart.order_id == o.id).order_by(S.ShopOrderPart.at, S.ShopOrderPart.id)).all()
    return {"title": _cut(", ".join(dict.fromkeys(n for _, n in ps))), "line": "", "at": o.at, "parts": [{"store": _cut(n), "state": x} for x, n in ps][:6]} if ps else None

def ride(db: Session, u: M.User, i: str, me: M.User) -> dict | None:
    from . import lift
    o = db.get(LiftOrder, i)
    if not o or o.person_id != u.id or not lift.on(db, u): return None
    return {"title": _cut(o.to_name), "line": "", "at": o.begin_at, "state": o.state}

def ticket(db: Session, u: M.User, i: str, me: M.User) -> dict | None:
    from . import trip_tickets as T
    try: T._need(db, u, "glow")
    except HTTPException: return None
    t = next((t for t in T._load(db, u.id)["tickets"] if t.get("id") == i), None)
    if not t: return None
    way = " → ".join(x for x in (_cut(t.get("frm")), _cut(t.get("to"))) if x)
    return {"title": _cut(t.get("title")) or way or _cut(t.get("mode")), "line": way if t.get("title") else "", "at": t.get("start"), "mode": t.get("mode")}

def event(db: Session, u: M.User, i: str, me: M.User) -> dict | None:
    """i = town:event. Asked with the rights of who looks: an event of a closed Hood says nothing to people outside it."""
    from . import hood_plus as H
    tid, _, eid = i.partition(":")
    try: t, _m = H._town(db, tid, me, member=False); v = H._get_event(db, t, eid).value
    except HTTPException: return None
    return {"title": _cut(v.get("title")), "line": _cut(v.get("place")), "at": v.get("at"), "hood": t.id, "over": H._end(v) <= M.now_ms()}

def offer(db: Session, u: M.User, i: str, me: M.User) -> dict | None:
    x = db.get(S.ShopOffer, i); s = db.get(S.ShopStore, x.store_id) if x and x.store_id else None; now = M.now_ms()
    if not s or s.owner_id != u.id or s.state != "open" or not B.on(db, u, "shopOffers", s): return None
    if x.state != "live" or x.from_at > now or (x.until_at and x.until_at <= now): return None
    if B.seller_gone(db, me, s): return None
    return {"title": _cut(x.name), "line": _cut(s.name), "text": _cut(x.text), "until": x.until_at, "store": _door(db, me, s)}

def parcel(db: Session, u: M.User, i: str, me: M.User) -> dict | None:
    """name is the way it goes (a courier, a LoopVib driver), never a person. What is inside, the number and the price stay out."""
    from . import shop_parcels as P
    from .realtime import feature      # as GET /shop/parcels: B.on would ask for a place, and a parcel is read without one
    r = db.get(M.KV, (P.NS, f"{u.id}:{i}")); v = r.value if r else {}
    return {"title": _cut(v["name"]), "line": "", "at": v["at"], "state": v["state"]} if v.get("state") and feature(db, u, "shop") is True and feature(db, u, "shopParcels") is True else None

KINDS = {"booking": booking, "order": order, "ride": ride, "ticket": ticket, "event": event, "offer": offer, "parcel": parcel}


def mine(db: Session, u: M.User) -> list[tuple[str, str]]:
    """Ids only, the nearest first; each one is then read by its own rule above."""
    from . import hood_plus as H, shop_parcels as P, trip_tickets as T
    now = M.now_ms(); L = S.ShopBooking; out = [("booking", i) for i in db.scalars(select(L.id).where(L.user_id == u.id, L.from_at > now - DAY, L.state.in_(("asked", "pay", "yes"))).order_by(L.from_at).limit(MOST))]
    out += [("order", i) for i in db.scalars(select(S.ShopOrder.id).where(S.ShopOrder.buyer_id == u.id, S.ShopOrder.at > now - 30 * DAY).order_by(S.ShopOrder.at.desc()).limit(MOST))]
    out += [("ride", i) for i in db.scalars(select(LiftOrder.id).where(LiftOrder.person_id == u.id, LiftOrder.state.in_(RIDE)).order_by(LiftOrder.begin_at).limit(MOST))]
    out += [("ticket", t["id"]) for t in T._view(T._load(db, u.id))["ahead"][:MOST] if t.get("id")]
    ev = [(r.value.get("at", 0), r.key) for t in list(db.scalars(select(M.TownMember.town_id).where(M.TownMember.user_id == u.id).limit(30))) for r in H._events(db, t) if isinstance(r.value, dict) and H._end(r.value) > now]
    out += [("event", k) for _, k in sorted(ev)[:MOST]]
    ps = [(-r.value["at"], r.key.split(":", 1)[1]) for r in db.scalars(select(M.KV).where(M.KV.ns == P.NS, M.KV.key.startswith(u.id + ":", autoescape=True))) if r.value.get("state") and r.value["state"] not in P.END]
    out += [("parcel", i) for _, i in sorted(ps)[:MOST]]
    return out + [("offer", i) for i in db.scalars(select(S.ShopOffer.id).join(S.ShopStore, S.ShopStore.id == S.ShopOffer.store_id).where(S.ShopStore.owner_id == u.id, S.ShopOffer.state == "live").order_by(S.ShopOffer.at.desc()).limit(MOST))]


@router.get("/me/chat-things")
def things(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(404, "Not available")
    return {"items": [{"kind": k, "id": f"{k}:{i}", **c} for k, i in mine(db, u) if (c := KINDS[k](db, u, i, u))]}

def ref_to_share(db: Session, u: M.User, i: str, c: M.Conv) -> dict:
    if not _on(db, u): raise HTTPException(403, "Sending this to chats is turned off")
    if ((c.state or {}).get("_g") or {}).get("sealedAt"): raise HTTPException(409, "Cards aren't available in Sealed chats")      # a card is made by the server, so it can't be sealed
    k, _, x = i.partition(":")
    if k not in KINDS or not KINDS[k](db, u, x, u): raise HTTPException(404, "Not found")
    return {"type": "thing", "kind": k, "id": x, "by": u.id}

def ref_now(db: Session, r: dict, sender: str, me: M.User) -> dict:
    """The card as it stands now, for this reader."""
    from .leaving import gone_for
    head = {"type": "thing", "kind": r.get("kind"), "hue": 210}; by = db.get(M.User, str(r.get("by") or "")); f = KINDS.get(str(r.get("kind")))
    c = f(db, by, str(r.get("id") or ""), me) if f and by and by.id == sender and not gone_for(me, by) and _on(db, by) else None
    return {**head, **GONE} if not c else {**head, **c, **({"id": r["id"], "mine": True} if by.id == me.id else {})}
