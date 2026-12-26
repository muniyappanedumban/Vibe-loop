"""RAJI's 15 helpers for staff (owner, 27 Dec, booking list section 21). features.rajiHelpers OFF; needs rji + rjiAdmin. Each helper starts OFF too.

One desk with 15 roles, not 15 desks: every helper has its own staff right, its own on/off and its own fixed checks over our own records. No model, nothing paid.
  GET  /admin/rji/helpers              the helpers this staff member has the right for, on or off
  PUT  /admin/rji/helpers/{key}        {on, reason}   switches one on or off (config.write), audited
  GET  /admin/rji/helpers/{key}        what it found now: a count, why it is there, and the page where a person deals with it
  POST /admin/rji/helpers/{key}/prepare {check, note}   prepares a request for the Approvals page; another person says yes or no there

Counts only: never a name, a number or an address, and an amount only as the middle of ten or more. Staff who look after some places see those places; a check that can't be
split by place says so. RAJI changes nothing here: no price, fee, tax, refund, payout, service, key or record. Also a yes on the Approvals page only writes down the decision;
the change itself is made by a person on the page named. A check that can't be read says so, never 0."""
import dataclasses, logging
from typing import Callable
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import String, and_, cast, func, or_, select
from sqlalchemy.orm import Session, aliased
from . import makerchecker as MC, models as M, models_lift as L, models_shop as S, models_shop_drivers as D, shop_admin as SA
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .models_food import StoreWait
from .perms import perm, user_perms
from .security import audit

BASE["features"].setdefault("rajiHelpers", False); META["rajiHelpers"] = ("rji", "vibeloop3", "normal", ["rji", "rjiAdmin"])
router = APIRouter(tags=["rji"]); log = logging.getLogger("vibeloop.raji_helpers")
MIN, HOUR, DAY, IST = 60_000, 3_600_000, 86_400_000, 19_800_000
ST, O, P, LN, BK, OF, SE, LO = S.ShopStore, S.ShopOrder, S.ShopOrderPart, S.ShopOrderLine, S.ShopBooking, S.ShopOffer, S.ShopSettlement, L.LiftOrder
FEW = 10      # below this no average and no share is told

@dataclasses.dataclass(frozen=True)
class Check:
    id: str; say: str; why: str; page: str; count: Callable; everywhere: bool = False      # count(db, where, now) -> int, or (int, more words); everywhere: can't be split by place

def _n(db: Session, col, *w) -> int: return int(db.scalar(select(func.count(col)).where(*[x for x in w if x is not None])) or 0)
def _desk(key: str) -> str: return f"/shop?desk={key}"      # the admin's own address of one Shop desk (exact.ts deskHref)
def _in(w: SA.Where, m): return w.sql(m.state_code, m.district)

def _stores(*cond): return lambda db, w, now: _n(db, ST.id, ST.state == "open", _in(w, ST), *[c(now) if callable(c) else c for c in cond])

def _parts(cond):
    """Parts of real orders: not a payment that never came, not something bought at the store's own page."""
    def f(db, w, now): return int(db.scalar(select(func.count(P.id)).join(O, O.id == P.order_id).join(ST, ST.id == P.store_id).where(O.way != "outside", O.pay_state.not_in(("waiting", "failed")), *cond(now), *([x] if (x := _in(w, ST)) is not None else []))) or 0)
    return f

def _bookings(cond):
    def f(db, w, now): return int(db.scalar(select(func.count(BK.id)).join(ST, ST.id == BK.store_id).where(func.coalesce(BK.data["home"].as_string(), "false") == "false", *cond(now), *([x] if (x := _in(w, ST)) is not None else []))) or 0)
    return f

def _lifts(cond): return lambda db, w, now: _n(db, LO.id, _in(w, LO), *cond(now))

def _waits(db, w, now): return int(db.scalar(select(func.count(StoreWait.id)).join(ST, ST.id == StoreWait.store_id).where(StoreWait.state == "offered", StoreWait.offer_until < now, *([x] if (x := _in(w, ST)) is not None else []))) or 0)

def _clashes(db, w, now):
    from .shop_gap20 import clash_rows
    return len(clash_rows(db, now))

def _hard_to_get(db, w, now):
    """Places and kinds where nobody took most of the lifts asked for: the one price hint here that our own numbers carry."""
    none = func.count().filter(LO.state == "ended", LO.driver_id.is_(None)); al = func.count(); q = select(LO.state_code, LO.service, none, al, func.percentile_cont(0.5).within_group(LO.offer)).where(LO.at > now - 28 * DAY, LO.state.in_(L.OVER)).group_by(LO.state_code, LO.service)
    if (x := _in(w, LO)) is not None: q = q.where(x)
    rows = sorted(((st, sv, n, a, mid) for st, sv, n, a, mid in db.execute(q) if a >= FEW and n * 2 >= a), key=lambda r: -r[2])[:3]
    return len(rows), " ".join(f"{st or 'No State'}, {sv}: nobody took {n} of {a}" + (f"; the middle offer was ₹{int(mid) // 100}" if mid else "") + "." for st, sv, n, a, mid in rows) + (" People may be offering too little there. Look at the lowest price per km; you decide." if rows else "")

def _open_without_store(db, w, now):
    """States where a shop service is open, but no store is."""
    ks = {r.key for r in db.scalars(select(M.KV).where(M.KV.ns == SA.AREA_NS, func.length(M.KV.key) == 2, M.KV.key != "IN")) if isinstance(r.value, dict) and any(r.value.get(s) is True for s in ("shopQuick", "shopNormal", "shopFood"))}
    ks = {k for k in ks if w.covers(k)}; have = set(db.scalars(select(ST.state_code).where(ST.state == "open", ST.state_code.in_(ks)).distinct())) if ks else set(); no = sorted(ks - have)
    return len(no), (", ".join(no[:10]) + ".") if no else ""

def _twice(db, w, now):
    a, b = aliased(M.Order), aliased(M.Order)
    return int(db.scalar(select(func.count(func.distinct(b.id))).select_from(a).join(b, and_(b.user_id == a.user_id, b.kind == a.kind, b.ref_id == a.ref_id, b.amount == a.amount, b.id != a.id, b.at >= a.at, b.at < a.at + 10 * MIN, or_(b.at > a.at, b.id > a.id)))
        .where(a.at > now - 7 * DAY, a.status == "paid", b.status == "paid", a.test_mode.is_(False), b.test_mode.is_(False))) or 0)

def _failed(db, w, now):
    X = M.Order; base = (X.test_mode.is_(False), X.at > now - DAY); bad, al = _n(db, X.id, X.status.in_(("failed", "expired")), *base), _n(db, X.id, *base)
    return bad, f"Of {al} started." if al else ""

def _gst_no_number(db, w, now):
    from . import gst
    return int(bool((s := gst.settings(db)).get("enabled")) and not s.get("gstin"))

def _recon(db, w, now):
    from .models_recon import ReconRun
    r = db.scalar(select(ReconRun).order_by(ReconRun.at.desc()).limit(1)); return (len(r.issues or []), "In the newest comparison.") if r else (0, "No comparison was made yet.")

LIVE_TICKET = ("open", "assigned", "reviewing", "internal", "escalated", "reopened")      # waits for us, not for the person
def _late_tickets(db, w, now):
    from .help_center import hours
    h = int((hours(db).get("responseHours") or {}).get("default") or 24); return _n(db, M.Ticket.id, M.Ticket.status.in_(("open", "reopened")), M.Ticket.at < now - h * HOUR), f"Promised: an answer in {h} hours."
def _ticket_sum(db, w, now):
    rows = db.execute(select(M.Ticket.category, func.count()).where(M.Ticket.status.in_(LIVE_TICKET)).group_by(M.Ticket.category).order_by(func.count().desc(), M.Ticket.category)).all()
    return sum(n for _, n in rows), ("About: " + ", ".join(f"{c.replace('_', ' ')} {n}" for c, n in rows[:8]) + ".") if rows else ""

def _many_problems(db, w, now):
    q = select(S.ShopProblem.buyer_id).where(S.ShopProblem.at > now - 28 * DAY).group_by(S.ShopProblem.buyer_id).having(func.count() >= 5).subquery(); return int(db.scalar(select(func.count()).select_from(q)) or 0)

def _drivers(*cond):
    def f(db, w, now): return _n(db, D.ShopDriver.user_id, None if w.all else D.ShopDriver.state_code.in_(w.states), *[c(now) if callable(c) else c for c in cond])
    return f

def _yesterday(now: int) -> tuple[int, int]: t = (now + IST) // DAY * DAY - IST; return t - DAY, t
def _made(col_id, col_at, *w):
    def f(db, _w, now): a, b = _yesterday(now); return _n(db, col_id, col_at >= a, col_at < b, *w)
    return f

C = Check
# key -> (name, what it looks after, staff right, may it prepare a request, checks)
HELPERS: dict[str, tuple[str, str, str, bool, list[Check]]] = {
    "restaurants": ("Restaurants and stores", "Open stores that people can't really use.", "shop_stores", False, [
        C("no_hours", "Open stores without opening hours", "People can't see when they may order or book.", _desk("sellers"), _stores(cast(ST.hours, String).in_(("{}", "null")))),
        C("nothing", "Open stores with nothing to sell", "The store's page is empty for buyers.", _desk("sellers"), _stores(~select(S.ShopItem.store_id).where(S.ShopItem.store_id == ST.id, S.ShopItem.state == "live").exists())),
        C("long_pause", "Stores that are paused for three more days or longer", "Ask whether the store still wants to be here.", _desk("sellers"), _stores(lambda now: ST.paused_until > now + 3 * DAY)),
        C("waiting", "Stores that wait for a check for more than a day", "They can't open before a person says yes.", _desk("sellers"), lambda db, w, now: _n(db, ST.id, ST.state == "waiting", ST.at < now - DAY, _in(w, ST)))]),
    "tables": ("Table bookings", "Bookings at stores that nobody answers or closes.", "shop_help", False, [
        C("no_answer", "Bookings the store hasn't answered for two hours", "If nobody answers, the booking ends when its time comes.", _desk("sellers"), _bookings(lambda now: (BK.state == "asked", BK.at < now - 2 * HOUR))),
        C("soon", "Bookings that begin within two hours, still without an answer", "The customer may already be on the way.", _desk("sellers"), _bookings(lambda now: (BK.state == "asked", BK.from_at.between(now, now + 2 * HOUR)))),
        C("not_closed", "Bookings from before yesterday that nobody closed", "The store didn't say whether the customer came.", _desk("sellers"), _bookings(lambda now: (BK.state == "yes", BK.from_at < now - 2 * DAY))),
        C("lost", "Bookings of the last 7 days that ended because the store didn't answer", "The store may need help, or should stop taking bookings.", _desk("sellers"), _bookings(lambda now: (BK.state == "cancelled", BK.why == "The store didn't answer in time", BK.state_at > now - 7 * DAY))),
        C("offer_over", "People on a waiting list whose table offer has run out", "The next person can't be asked before this one is closed.", _desk("sellers"), _waits)]),
    "food": ("Orders brought soon", "Quick orders, food too, that stand still.", "shop_help", False, [
        C("stuck_new", "Quick orders past the store's time to answer", "They should have ended with the money going back. Somebody has to look.", _desk("orders"), _parts(lambda now: (P.service == "quick", P.state == "placed", P.answer_by < now - 5 * MIN))),
        C("slow_make", "Quick orders the store said yes to more than two hours ago", "Not packed yet.", _desk("orders"), _parts(lambda now: (P.service == "quick", P.state == "accepted", O.later_at.is_(None), P.state_at < now - 2 * HOUR))),
        C("slow_way", "Quick orders on the way for more than two hours", "Ask the delivery person or the buyer.", _desk("orders"), _parts(lambda now: (P.service == "quick", P.state == "picked_up", P.state_at < now - 2 * HOUR))),
        C("refused", "Quick orders that stores refused in the last day", "Many refusals: the store's hours or stock may be wrong.", _desk("orders"), _parts(lambda now: (P.service == "quick", P.state == "refused", P.state_at > now - DAY)))]),
    "takeaway": ("Orders to collect", "Orders people collect themselves.", "shop_help", False, [
        C("left", "Packed orders nobody collected for a day", "The buyer may have forgotten, or not found the store.", _desk("orders"), _parts(lambda now: (P.service == "collect", P.state == "packed", P.state_at < now - DAY))),
        C("slow", "Orders to collect that aren't packed three hours after the yes", "The buyer may already stand at the counter.", _desk("orders"), _parts(lambda now: (P.service == "collect", P.state == "accepted", O.later_at.is_(None), P.state_at < now - 3 * HOUR))),
        C("codes", "Orders to collect with three or more wrong codes", "Somebody else may be trying, or the buyer needs help.", _desk("orders"), _parts(lambda now: (P.service == "collect", P.code_tries >= 3, P.state.not_in(S.OVER))))]),
    "rides": ("Lifts", "Lifts without a driver, and late ones.", "shop_help", False, [
        C("planned", "Planned lifts that begin within two hours and have no driver", "The person counts on it.", _desk("lift-now"), _lifts(lambda now: (LO.state == "asking", LO.later_at.isnot(None), LO.begin_at < now + 2 * HOUR))),
        C("late", "Lifts that should have begun more than 15 minutes ago", "Call the driver or the person.", _desk("lift-now"), _lifts(lambda now: (LO.state.in_(("booked", "here")), LO.begin_at < now - 15 * MIN))),
        C("long", "Lifts on the way half an hour longer than planned", "Ask whether everything is all right.", _desk("lift-now"), _lifts(lambda now: (LO.state == "riding", LO.end_at < now - 30 * MIN))),
        C("nobody", "Lifts nobody took in the last day", "More drivers are needed there, or people offer too little.", _desk("lift-now"), _lifts(lambda now: (LO.state == "ended", LO.driver_id.is_(None), LO.state_at > now - DAY)))]),
    "drivers": ("Delivery people and drivers", "Papers that wait and work nobody takes.", "shop_drivers", False, [
        C("papers", "People who wait more than a day for the check of their papers", "They can't earn before a person decides.", _desk("drivers"), _drivers(D.ShopDriver.state == "waiting", lambda now: func.coalesce(D.ShopDriver.sent_at, D.ShopDriver.at) < now - DAY)),
        C("paused", "Delivery people who are paused", "Look whether the reason still holds.", _desk("drivers"), _drivers(D.ShopDriver.state == "paused")),
        C("no_driver", "Deliveries nobody took for 15 minutes", "Nobody near is on duty, or the pay is too low.", _desk("orders"), lambda db, w, now: _n(db, D.ShopJob.id, D.ShopJob.state == "open", D.ShopJob.driver_id.is_(None), D.ShopJob.at < now - 15 * MIN), True)]),
    "prices": ("Prices and fees", "Fee rules that clash or end, and where a price keeps people away.", "shop_money", True, [
        C("clash", "Fee rules that say different things about the same case", "The newer one counts. End the one you don't want.", _desk("fees"), _clashes, True),
        C("ending", "Fee rules that end within 7 days", "After that the fee is not taken, unless a new rule is there.", _desk("fees"), lambda db, w, now: _n(db, S.ShopFeeRule.id, S.ShopFeeRule.until_at.between(now, now + 7 * DAY)), True),
        C("hint", "Places where a lift's price may keep drivers away", "Counted from the lifts of 28 days, only where at least ten were asked for.", _desk("lift-prices"), _hard_to_get)]),
    "zones": ("Places and areas", "Places that are open but can't work yet.", "config", True, [
        C("no_store", "States where the shop is open but no store is", "People there see an empty shop.", _desk("sellers"), _open_without_store),
        C("no_point", "Open stores without a point on the map", "Distance, delivery and “near me” can't work for them.", _desk("sellers"), _stores(or_(ST.lat.is_(None), ST.lng.is_(None))))]),
    "coupons": ("Coupons and offers", "Offers that are over, used up or waiting.", "shop_money", True, [
        C("over", "Offers still shown as running although their time is over", "Nobody can use them any more. End them.", _desk("offers"), lambda db, w, now: _n(db, OF.id, OF.state == "live", OF.until_at < now), True),
        C("used", "Running offers that are used up", "People try the code and are refused.", _desk("offers"), lambda db, w, now: _n(db, OF.id, OF.state == "live", OF.most_uses.isnot(None), OF.used >= OF.most_uses), True),
        C("ending", "Offers that end within 7 days", "Decide whether a new one follows.", _desk("offers"), lambda db, w, now: _n(db, OF.id, OF.state == "live", OF.until_at.between(now, now + 7 * DAY)), True),
        C("waiting", "Offers that wait for a yes", "They don't work before a person allows them.", _desk("offers"), lambda db, w, now: _n(db, OF.id, OF.state == "waiting"), True)]),
    "payments": ("Payments", "Payments that failed, hang or came twice.", "finance", True, [
        C("failed", "Payments that failed or ran out in the last day", "Many at once: look at the payment company first.", "/txmon", _failed, True),
        C("unknown", "Payments without a clear answer for more than an hour", "Never ask the person to pay again before this is clear.", "/txmon", lambda db, w, now: _n(db, M.Order.id, M.Order.status.in_(("creating", "unknown")), M.Order.test_mode.is_(False), M.Order.at < now - HOUR), True),
        C("twice", "Second payments for the same thing within ten minutes, last 7 days", "Somebody may have paid twice. A person decides about money back.", "/txmon", _twice, True)]),
    "gst": ("GST and bills", "Bills and tax rates that are missing.", "finance", True, [
        C("number", "GST is switched on, but our GST number is missing", "Bills can't be right without it.", "/money", _gst_no_number, True),
        C("no_rate", "Products sold in 28 days without a GST rate", "The store has to say its rate, or that it takes none.", _desk("products"), lambda db, w, now: int(db.scalar(select(func.count(func.distinct(LN.product_id))).join(P, P.id == LN.part_id).where(P.at > now - 28 * DAY, LN.gst_bps.is_(None))) or 0), True),
        C("no_bill", "Orders brought in the last 28 days without a bill number", "Look whether the store makes its own bills.", _desk("reports"), _parts(lambda now: (P.state == "delivered", P.state_at > now - 28 * DAY, or_(P.bill_no.is_(None), P.bill_no == ""))), True)]),
    "settlement": ("Money to stores", "Money that should have gone out, and comparisons that don't match.", "shop_money", True, [
        C("ready", "Amounts for stores that are ready for more than three days", "The store waits for its money.", _desk("to-stores"), lambda db, w, now: _n(db, SE.id, SE.state == "ready", SE.at < now - 3 * DAY), True),
        C("held", "Amounts for stores that are held back", "Each needs a decision by a person.", _desk("to-stores"), lambda db, w, now: _n(db, SE.id, SE.state == "held"), True),
        C("books", "Differences between our books and the payment company", "Open the comparison and look at each line.", "/recon", _recon, True)]),
    "support": ("Support", "What people write about, and who waits too long.", "support", False, [
        C("sum", "Tickets that wait for us", "Sorted by what they are about.", "/supportdesk", _ticket_sum, True),
        C("late", "Tickets without an answer after the promised time", "Answer these first.", "/supportdesk", _late_tickets, True),
        C("urgent", "Urgent tickets", "Safety and money come first.", "/supportdesk", lambda db, w, now: _n(db, M.Ticket.id, M.Ticket.priority == "urgent", M.Ticket.status.in_(LIVE_TICKET)), True)]),
    "risk": ("Fraud and risk", "Signs that need a careful look. A sign is not a proof.", "shop_help", False, [
        C("codes", "Running orders with three or more wrong codes", "Somebody may be trying to get another person's order.", _desk("orders"), _parts(lambda now: (P.code_tries >= 3, P.state.not_in(S.OVER)))),
        C("lift_codes", "Running lifts with three or more wrong codes", "The wrong car, or the wrong person.", _desk("lift-now"), _lifts(lambda now: (LO.tries >= 3, LO.state.not_in(L.OVER)))),
        C("problems", "Buyers who reported five or more problems in 28 days", "Bad luck, bad stores or false reports: a person looks at each. Nobody is blocked by this.", _desk("warnings"), _many_problems, True),
        C("cases", "Warnings whose time to answer is over", "A person decides now.", _desk("warnings"), lambda db, w, now: _n(db, S.ShopCase.id, S.ShopCase.state == "open", S.ShopCase.answer_by < now), True)]),
    "report": ("The day in numbers", "Yesterday, counted from our own records.", "analytics", False, [
        C("orders", "Orders placed yesterday", "Without payments that never came.", _desk("orders"), _made(O.id, O.at, O.way != "outside", O.pay_state.not_in(("waiting", "failed"))), True),
        C("bookings", "Bookings asked for yesterday", "At stores, and visits at home.", _desk("sellers"), _made(BK.id, BK.at), True),
        C("lifts", "Lifts and parcels asked for yesterday", "All kinds.", _desk("lift-now"), _made(LO.id, LO.at), True),
        C("problems", "Problems reported with orders yesterday", "Damaged, wrong, missing or spoilt.", _desk("orders"), _made(S.ShopProblem.id, S.ShopProblem.at), True),
        C("tickets", "New support tickets yesterday", "All subjects.", "/supportdesk", _made(M.Ticket.id, M.Ticket.at), True)]),
}
RULE = "RAJI only counts and shows. It never changes a price, a fee, a tax, a service or a record, and never sends money. A person decides."
KEY = "helpers"

# ---------------------------------------------------------------- help pages: drafts for staff to read, change and publish on Admin > Pages
BASE["features"].setdefault("rajiBookingHelp", False); META["rajiBookingHelp"] = ("rji", "vibeloop3", "low", [])
CAT = {"id": "booking-help", "name": "Bookings, lifts, prices and bills", "feature": "rajiBookingHelp"}
PAGES = [  # (slug, title, summary, text, doors in the app). Only what the app does; no price, no promise.
    ("help-book-a-table", "Book a table or a visit", "Ask a store for a time, and what happens next.",
     "1. Open the store's page in the Shop. A store that takes bookings shows it there.\n2. Choose what you want, the day and a free time. Only free times are shown.\n3. Add how many people you are and a note if you like, then send it.\n4. The store says yes or no, and you get a notification.\n5. After a yes you see a code under your bookings. Tell it at the counter when you arrive, not before.\n\nYou can call the booking off from the same page.", [("My bookings", "ShopBookings")]),
    ("help-booking-trouble", "Trouble with a booking", "No answer, a no, a wrong code, or plans that change.",
     "The store hasn't answered: ask for another time or another store. If nobody answers before the time you chose, the booking ends by itself and you are told.\nThe store said no: its reason stands on the booking when it gave one.\nThe code isn't taken: open the booking and read the newest code there. After too many wrong tries, write to LoopVib help.\nYou can't come: call it off early, so somebody else can have the time.\nStill stuck: open Help, choose Get help from LoopVib and say which booking it is. A person reads it.", [("My bookings", "ShopBookings"), ("Help", "ShopHelp")]),
    ("help-collect-order", "Collect an order yourself", "Order in the app, collect at the store.",
     "1. Choose Collect at the store where it is offered, before you order.\n2. Wait until the store has packed it. You are told.\n3. Open the order and show your code at the counter.\n4. Look at everything before you leave.\n\nSomething is missing, damaged or wrong: open the order, press Something wrong? and add a photo. If the store doesn't answer an order in time, it ends and what you paid goes back.", [("My orders", "ShopOrders"), ("Help", "ShopHelp")]),
    ("help-lifts", "Lifts: ask, plan and ride safely", "From the first question to the end of the way.",
     "1. Open Lift and say where from, where to and when.\n2. Drivers going your way can answer. You see the price before you choose.\n3. Before you get in, look at the number plate and the driver's name in the app. If something doesn't match, don't get in.\n4. Tell the driver the code only when you stand at the right vehicle.\n5. On the way you can share your way with people you trust, and call 112.\n\nNobody answers: try another time. The driver didn't come: open the lift and say so there. Lifts are only offered where they are open.", [("Lift", "Lift"), ("Help", "ShopHelp")]),
    ("help-prices", "How a price is made up", "What stands on the bill before you order.",
     "Before you order you see every line: the price of the things, delivery if somebody brings it, and any fee with its name. The total you say yes to is the total you pay.\n\nDelivery can depend on how far it is, the time and the weight. An offer or a code stands on its own line, so you see what it takes off. If a code isn't taken, the page says why: it may be over, used up, or meant for something else.\n\nAn amount on the bill you don't understand: open the order and ask from there.", [("My orders", "ShopOrders")]),
    ("help-gst-bill", "GST and your bill", "Where the bill is, and what the GST on it means.",
     "Open the order and press Bill. You can keep it or share it.\n\nGST is a tax. The store says which rate its products have. If no GST was taken, the bill says so. LoopVib's own fee, where there is one, has its own line.\n\nThe bill is wrong, or your company needs its GST number on it: write to the store from the order, before you ask us. The bill comes from the store. For questions about your own taxes, ask a tax adviser.", [("My bills", "MyBills"), ("My orders", "ShopOrders")]),
    ("help-open-a-store", "Open your own store", "What you need, and what we check.",
     "1. In the Shop, open the part for stores and give your store a name, a kind, an address and opening hours.\n2. Add the papers the page asks for. Which ones depends on what you sell; food needs its food licence.\n3. Read every fee before you say yes. If there is none, the page says so.\n4. A person checks the papers. You are told the answer, and the reason if something is missing.\n5. Add products with clear photos, prices and stock. Then people can order.\n\nNever send papers in a chat. LoopVib staff never ask for a password, a PIN or an OTP.", [("Help", "ShopHelp")]),
    ("help-drive-deliver", "Deliver or drive with LoopVib", "Joining, papers and your first job.",
     "1. Open Drive with LoopVib, choose what you want to do and your vehicle.\n2. Add the papers the page asks for: for a motor vehicle your licence and the vehicle's papers. The photos must be sharp.\n3. Give the PIN code where you work and somebody we can call in an emergency.\n4. A person checks everything. Until then you get no jobs.\n5. Go on duty when you are ready. You see the job and the pay before you take it.\n\nIn danger, stop and call 112. You can always stop a job; say why, so somebody can help.", [("Join", "DriverJoin"), ("Help", "ShopHelp")]),
]

@router.post("/admin/rji/helpers-pages")
def pages(a: M.User = Depends(perm("content.write")), db: Session = Depends(get_db)):
    """The eight pages as drafts, once. A page that is there is never written over; nobody sees one before a person publishes it and the switch is on."""
    row = kv_lock(db, "help", "categories", {"items": []}); items = list((row.value or {}).get("items", [])); new = CAT["id"] not in {c["id"] for c in items}
    if new: row.value = {**(row.value or {}), "items": [*items, dict(CAT)]}
    made = []
    for i, (slug, title, summary, body, doors) in enumerate(PAGES):
        if db.get(M.Page, slug): continue
        db.add(M.Page(slug=slug, module="both", kind="guide", title=title, summary=summary, body=body, published=False, order=i, updated_by=a.handle))
        db.merge(M.KV(ns="help", key=f"meta:{slug}", value={"category": CAT["id"], "related": [], "actions": [{"label": n, "route": r} for n, r in doors], "media": []})); made.append(slug)
    audit(db, a.handle, "rji.helpers.pages", f"drafts +{len(made)}"); db.commit(); return {"category": new, "drafts": made}

def _open(db: Session) -> None:
    from .realtime import feature
    if feature(db, None, "rajiHelpers") is not True: raise HTTPException(404, "RAJI's helpers are off (switch rajiHelpers)")

def _on(db: Session) -> dict: r = db.get(M.KV, ("rji", KEY)); return r.value if r and isinstance(r.value, dict) else {}

def _mine(db: Session, a: M.User, key: str, write: bool = False):
    h = HELPERS.get(key)
    if not h: raise HTTPException(404, "No such helper")
    need = f"{h[2]}.{'write' if write else 'read'}"
    if a.role != "owner" and need not in user_perms(db, a): raise HTTPException(403, f"Requires permission: {need}")
    return h

def look(db: Session, a: M.User, key: str, now: int | None = None) -> list[dict]:
    now = now or M.now_ms(); w = SA.where_of(db, a); out = []
    for c in HELPERS[key][4]:
        x = {"id": c.id, "say": c.say, "why": c.why, "page": c.page, "n": None, "more": ""}
        if not w.all and (c.everywhere or c.page == _desk("drivers") and w.districts): x["more"] = "Counted for all of India only. You look after some places."
        else:
            try:
                with db.begin_nested(): got = c.count(db, w, now)
                x["n"], x["more"] = got if isinstance(got, tuple) else (got, "")
            except Exception: log.exception("raji helper %s %s", key, c.id); x["more"] = "This couldn't be counted now."
        out.append(x)
    return out

@router.get("/admin/rji/helpers")
def helpers(a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    _open(db); on, may = _on(db), user_perms(db, a); own = a.role == "owner"
    return {"items": [{"key": k, "name": n, "about": t, "on": on.get(k) is True, "prepares": p and (own or f"{r}.write" in may), "checks": len(cs)} for k, (n, t, r, p, cs) in HELPERS.items() if own or f"{r}.read" in may],
            "maySwitch": own or "config.write" in may, "rule": RULE}

class OnIn(BaseModel): on: bool; reason: str = Field(min_length=5, max_length=300)

@router.put("/admin/rji/helpers/{key}")
def switch(key: str, b: OnIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    _open(db)
    if key not in HELPERS: raise HTTPException(404, "No such helper")
    r = kv_lock(db, "rji", KEY, {}); r.value = {**(r.value or {}), key: b.on}; audit(db, a.handle, "rji.helper", f"{key} {'on' if b.on else 'off'}: {b.reason}"); db.commit(); return {"key": key, "on": b.on}

@router.get("/admin/rji/helpers/{key}")
def one(key: str, a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    _open(db); h = _mine(db, a, key)
    if _on(db).get(key) is not True: raise HTTPException(409, "This helper is off")
    return {"key": key, "name": h[0], "at": M.now_ms(), "items": look(db, a, key), "rule": RULE}

class PrepareIn(BaseModel): check: str = Field(max_length=20); note: str = Field(min_length=10, max_length=200)

@router.post("/admin/rji/helpers/{key}/prepare")
def prepare(key: str, b: PrepareIn, a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    """A person asks; RAJI only fills in what it counted. It waits on the Approvals page for somebody else's yes."""
    _open(db); h = _mine(db, a, key, write=True)
    if _on(db).get(key) is not True: raise HTTPException(409, "This helper is off")
    if not h[3]: raise HTTPException(409, "This helper prepares no requests")
    if b.check not in {c.id for c in h[4]}: raise HTTPException(404, "No such check")
    kv_lock(db, "rji", KEY, {})      # two people at the same moment: one request
    MC.expire_old(db); A = MC.ApprovalRequest
    if db.scalar(select(A.id).where(A.target == "raji.prepared", A.status == "pending", A.payload["helper"].as_string() == key, A.payload["check"].as_string() == b.check).limit(1)): raise HTTPException(409, "A request about this already waits on the Approvals page")
    x = next(i for i in look(db, a, key) if i["id"] == b.check)
    if not x["n"]: raise HTTPException(409, "There is nothing to decide here now")
    return MC.gate(db, a, "policy", "raji.prepared", {"helper": key, "check": b.check, "say": x["say"], "n": x["n"], "more": x["more"], "page": x["page"], "note": b.note}, 0, f"{x['say']}: {x['n']}. {b.note}", always=True)

@MC.register("raji.prepared")
def _decided(db: Session, p: dict, approver: M.User) -> dict:
    """Only the decision is written down. Whoever has the right makes the change on the page."""
    audit(db, approver.handle, "rji.helper.decided", f"{p['helper']} {p['check']}: {p['note']}"); db.commit(); return {"ok": True, "next": "Agreed. Nothing was changed: make the change on its own page", "page": p["page"]}
