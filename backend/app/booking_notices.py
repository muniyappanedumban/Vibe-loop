"""Notices about bookings (owner 27 Dec, booking list C8 and spec 28, 48; bookingNotices, OFF). The shop, the helpers, the lifts and travel say what happened as they always did (shop_base.tell and its sisters).
Here one look at each such notice before it is saved, so no place that sends one had to change:
  words      TEXTS knows the sentences they send. Staff may write their own under Notice wording (notice_words.py); with noticeLanguages also in the person's language
  which way  in the app always; phone and e-mail as staff chose (account_notices.ways). E-mail only to an address that was proved. Never SMS. Some kinds can be stopped, never one that says something went wrong
  once       the same sentence about the same booking within 10 minutes is said once
A sentence that isn't in TEXTS goes out as it is. Help in danger, codes and what a driver asks at the door are not in it on purpose.

  GET  /admin/bookings/tell   the filters of /admin/bookings: how many people have such a booking that is still open
  POST /admin/bookings/tell   {key, title, body, people, reason}: tells each of them once (a store is closed, a road is shut). people: the number that was shown; another number now is refused"""
import logging, re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import event, func, select
from sqlalchemy.orm import Session
from . import account_notices as AN, bookings_all as BA, models as M, my_bookings as MB, notice_words as NW, shop_admin as SA
from .config_resolver import BASE
from .db import get_db
from .feature_center import may
from .feature_registry import META
from .perms import perm, user_perms
from .security import audit

FLAG = "bookingNotices"; SAME_MS = 10 * 60_000; MOST = 2000; log = logging.getLogger("vibeloop.booking_notices")
BASE["features"].setdefault(FLAG, False); META[FLAG] = ("core", "vibeloop4", "normal", [])
router = APIRouter(tags=["booking notices"])

O, B, H, R, T, D = "ShopOrder", "ShopBookings", "HomeBooking", "LiftOrder", "TravelRequests", "ShopTrack"
_o = lambda when, title, line, stop=True: (O, when, title, "{number}: {store} " + line + "{reason}", stop)      # noqa: E731
# key: (page it opens, when it is sent, title, body, may staff stop it). {reason} can be empty.
TEXTS = {
    "order.accepted": _o("A store accepted an order", "Order accepted", "is getting your order ready"),
    "order.ready": _o("An order can be collected at the store", "Ready, come and collect", "has it ready", False),
    "order.packed": _o("An order was packed", "Packed", "has packed your order"),
    "order.sent": _o("The store sent an order", "On the way", "has sent your order"),
    "order.delivered": _o("An order was delivered", "Delivered", "delivered your order"),
    "order.refused": _o("A store can't take an order", "The store can't take this order", "said no", False),
    "order.back": _o("An order went back to the store", "Your order went back to the store", "has it again", False),
    "order.cancelled": (O, "An order was cancelled", "Order cancelled", "{number} from {store}{reason}", False),
    "order.late": (O, "An order is late", "Sorry, your order is late", "{number}: {text}", False),
    "order.longer": (O, "The kitchen needs longer", "It takes a little longer", "{number}: {store} is still getting it ready", True),
    "order.collect": (O, "The time to collect is near", "Soon time to collect", "{number}: {store}. {text}", True),
    "order.waits": (O, "An order was not collected yet", "Your order waits for you", "{number}: {store} still has it", True),
    "refund.sent": (O, "Money for an order went back", "Your money is back", "{text}", False),
    "driver.found": (D, "A driver takes an order", "{driver} will bring your order", "{store}", True),
    "driver.way": (D, "A driver has the order", "On the way", "{driver} has your order", True),
    "driver.door": (D, "The driver is at the door", "At your door", "Have your delivery code ready", False),
    "driver.done": (D, "The driver handed the order over", "Delivered", "{store}", True),
    "driver.late": (D, "The driver is late", "Running late", "{text}", False),
    "booking.accepted": (B, "A store said yes to a table or visit", "{store} said yes to your booking", "{text}", False),
    "booking.refused": (B, "A store can't take a booking", "{store} can't take your booking", "{text}", False),
    "booking.off": (B, "A store called off a booking", "{store} called off your booking", "{text}", False),
    "booking.came": (B, "After a visit", "Thank you for visiting {store}", "{text}", True),
    "booking.soon": (B, "A table or visit is near", "Your booking at {store}", "{text}", True),
    "booking.ended": (B, "Nobody answered a booking in time", "Your booking ended", "{text}", False),
    "home.free": (H, "A helper can come and the price is shown", "{store} can come", "{text}", False),
    "home.yes": (H, "A helper was found", "{store} comes to you", "{text}", False),
    "home.way": (H, "A helper is on the way", "{store} is on the way", "{text}", True),
    "home.soon": (H, "A helper comes soon", "Your booking at {store}", "{text}", True),
    "home.none": (H, "No helper was free", "Nobody was free", "{text}", False),
    "home.ended": (H, "The helper didn't answer in time", "Your request ended", "{text}", False),
    "ride.offer": (R, "A driver can take the person", "{driver} can take you", "{number}: {text}", False),
    "ride.yes": (R, "A lift is confirmed", "Lift confirmed", "{number}: {text}", False),
    "ride.here": (R, "The driver of a lift is there", "Your driver is here", "{number}: {text}", False),
    "ride.way": (R, "A lift began", "On the way", "{number}: {text}", True),
    "ride.done": (R, "A lift is over", "You have arrived", "{number}: {text}", True),
    "ride.off": (R, "A lift was called off", "Lift cancelled", "{number}: {text}", False),
    "ride.none": (R, "No driver could take a lift", "Nobody could take it", "{number}: {text}", False),
    "travel.none": (T, "Nobody answered a travel request in time", "No answer in time", "{text}", False),
    "store.paid": ("ShopStoreMoney", "Money was sent to a store", "Money sent to your store", "{text}", False),
    "store.plan": ("ShopPlans", "The plan of a store or driver is ready", "Your plan is ready", "{text}", False),
    "store.plansoon": ("ShopPlans", "The plan of a store or driver ends soon", "Your plan ends soon", "{text}", False),
    "store.planover": ("ShopPlans", "The plan of a store or driver ended", "Your plan has ended", "{text}", False),
}
FORM = {"number": r"[A-Z]{2}-[A-Z0-9-]+", "reason": r"(?:[.,] .+| at .+)?"}

def _form(text: str) -> re.Pattern:
    out, at = "", 0
    for m in NW.TOKEN.finditer(text): out += re.escape(text[at:m.start()]) + f"(?P<{m[1]}>{FORM.get(m[1], '.*?' if m[1] == 'text' else '.+?')})"; at = m.end()
    return re.compile(out + re.escape(text[at:]), re.S)

READ: dict[str, list] = {}      # page -> [(key, title, body)], a title without a name in it first
for _k, (_page, _when, _t, _b, _stop) in sorted(TEXTS.items(), key=lambda x: "{" in x[1][2]): READ.setdefault(_page, []).append((_k, _form(_t), _form(_b)))
NW.WORDS.update({k: (when, t, b) for k, (_, when, t, b, _s) in TEXTS.items()}); NW.NEEDS.update({k: FLAG for k in TEXTS})
AN.KINDS.update({k: (True, True, False) for k in TEXTS}); AN.STOP.update(k for k, v in TEXTS.items() if v[4])

def known(route: str | None, title: str, body: str) -> tuple[str, dict] | None:
    """Which sentence this is, and the values in it. Both title and text must fit, or it isn't touched."""
    for key, t, b in READ.get(route or "", ()):
        if (x := t.fullmatch(title or "")) and (y := b.fullmatch(body or "")): return key, {**{k: v or "" for k, v in y.groupdict().items()}, **x.groupdict()}
    return None

def _look(db: Session, n: M.Notice, said: set) -> None:
    got = known(n.route, n.title, n.body or ""); u = db.get(M.User, n.user_id) if got else None
    if not got or not u or not may(db, u, FLAG): return
    key, values = got; ref = str((n.params or {}).get("id") or ""); w = AN.ways(db)[key]
    if not w["send"]: db.expunge(n); return
    same = (n.user_id, key, ref, n.title, n.body)
    old = select(M.Notice.id).where(M.Notice.user_id == n.user_id, M.Notice.route == n.route, M.Notice.at > M.now_ms() - SAME_MS, M.Notice.params["key"].as_string() == key, M.Notice.params["id"].as_string() == ref, M.Notice.params["was"].as_string() == _mark(n))
    if same in said or db.scalar(old.limit(1)): db.expunge(n); return
    said.add(same); was = _mark(n); n.title, n.body = NW.say(db, key, NW.lang_of(db, u), **values)
    n.params = {**(n.params or {}), "key": key, "was": was, **({} if w["push"] else {"noPush": True})}
    if w["mail"]:
        from .pay_notices import mail_later
        mail_later(db, u, n.title, n.body, "booking")

def _mark(n: M.Notice) -> str:
    """The sentence as it was sent, in short: staff may change the words between two sends."""
    import hashlib
    return hashlib.sha256(f"{n.title}\n{n.body}".encode()).hexdigest()[:16]

@event.listens_for(Session, "before_flush")
def _before(db: Session, ctx, instances) -> None:
    new = [n for n in db.new if isinstance(n, M.Notice) and n.route in READ and not (n.params or {}).get("staff")]
    if not new: return
    said: set = set()
    with db.no_autoflush:
        for n in new:
            try: _look(db, n, said)
            except (KeyError, ValueError, TypeError) as e: log.warning("a booking notice went out as it was: %s", type(e).__name__)


# ---------------------------------------------------------------- one message to everybody with such a booking
class TellIn(BaseModel):
    key: str = Field(min_length=8, max_length=60, pattern=r"^[A-Za-z0-9_-]+$"); title: str = Field(min_length=3, max_length=100); body: str = Field(min_length=3, max_length=300); people: int = Field(ge=1, le=MOST); reason: str = Field(min_length=3, max_length=300)

def _who(db: Session, a: M.User, f: BA.Find) -> tuple:
    if not BA.live(db, FLAG): raise HTTPException(404, "Not found")
    have = None if a.role == "owner" else user_perms(db, a); mine = [k for k in BA.kinds_for(db, a, SA.where_of(db, a)) if have is None or f"{BA.KINDS[k].area}.write" in have]
    want = [k for k in f.kind.split(",") if k] or mine
    if not mine or any(k in BA.KINDS and k not in mine for k in want): raise HTTPException(403, "Your role can look at these bookings, not write to their people")
    if f.word in BA.OVER or f.word == "over": raise HTTPException(422, "Only people with a booking that is still open are told")
    f.kind = ",".join(want); f.word = f.word or "open"; t, c = BA.query(db, a, f)
    return t, [*c, t.c.person.is_not(None)] if t is not None else []

@router.get("/admin/bookings/tell")
def count(f: BA.Find = Depends(BA._find), a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    BA._any(a, db); t, c = _who(db, a, f); return {"people": db.scalar(select(func.count(func.distinct(t.c.person))).where(*c)) if t is not None else 0, "most": MOST}

@router.post("/admin/bookings/tell")
def tell(b: TellIn, f: BA.Find = Depends(BA._find), a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    from .ads_notices import _once
    BA._any(a, db); t, c = _who(db, a, f)
    if not _once(db, f"booktell:{b.key}"): db.rollback(); return {"told": 0, "already": True}      # pressed twice: the second waits for the first and sends nothing
    rows = db.execute(select(t.c.person, t.c.kind, t.c.id).where(*c).order_by(t.c.person, t.c.begins).distinct(t.c.person)).all() if t is not None else []
    if len(rows) != b.people: raise HTTPException(409, f"It is {len(rows)} {'person' if len(rows) == 1 else 'people'} now. Look again")
    from .models_shop import ShopOrderPart as P
    orders = dict(db.execute(select(P.id, P.order_id).where(P.id.in_([r.id for r in rows if r.kind in ("food", "pickup", "shop")]))).all())
    for r in rows: x = MB.door(r.kind, r.id, orders.get(r.id)); db.add(M.Notice(user_id=r.person, kind="orders", title=b.title.strip(), body=b.body.strip(), route=x["route"], params={**x["params"], "staff": True}))
    audit(db, a.handle, "bookings.tell", f"{len(rows)} people: {b.title.strip()} / {b.body.strip()} ({b.reason.strip()})"[:900]); db.commit(); return {"told": len(rows), "already": False}
