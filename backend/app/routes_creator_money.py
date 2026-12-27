"""PRD monetisation extras (vlq #228) on top of the existing tips/orders engine — no new tables.

- PRD-142 tip jar with a visible goal (raised = paid tips since the jar opened, refunds excluded)
- PRD-159 pause monetisation: while paused, new tips to this creator are refused
- PRD-157 creator refund policy (shown before paying; the platform refund rules still apply)
- PRD-160 private fan lifetime value (only the creator sees their own fans)
- PRD-154 earnings forecast from the creator's own history (labelled as an estimate)
"""
import datetime as dt
import re
import time
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .activity import IST
from .config_resolver import BASE
from .kvutil import kv_lock
from .security import current_user, audit
from .ratelimit import write_limit

router = APIRouter(tags=["creator-money"])
NS = "creator"
PAID = ("paid",)
BASE["features"].setdefault("creatorBooks", False)    # costs, supporters, estimate
BASE["features"].setdefault("creatorSales", False)    # shop links, thank-you names, sessions, sharing a sale, supporters' Loops


def _needs(key: str):
    def on(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
        from .realtime import feature
        if not feature(db, u, key): raise HTTPException(404, "Not available")
    return [Depends(on)]


BOOKS, SALES = _needs("creatorBooks"), _needs("creatorSales")   # on the address, not in the function: some of these are called by other code


def _get(db: Session, key: str, default=None):
    r = db.get(M.KV, (NS, key)); return r.value if r else default


def _locked(db: Session, key: str):
    """For whoever writes it back: the row's lock, read again."""
    r = db.get(M.KV, (NS, key), with_for_update=True, populate_existing=True); return r.value if r else None


def _put(db: Session, key: str, value) -> None:
    r = db.get(M.KV, (NS, key))
    if r: r.value = value
    else: db.add(M.KV(ns=NS, key=key, value=value))


def _creator(db: Session, cid: str, me: M.User | None = None) -> M.User:
    from .leaving import gone_for
    c = db.get(M.User, cid)
    if gone_for(me, c): raise HTTPException(404, "User not found")
    return c

def _open(db: Session, cid: str, me: M.User) -> M.User:
    """_creator, and neither blocked the other."""
    from .v2common import blocked_between
    c = _creator(db, cid, me)
    if c.id != me.id and blocked_between(db, me.id, c.id): raise HTTPException(404, "User not found")
    return c


def paused(db: Session, cid: str) -> bool:
    return bool((_get(db, f"pause:{cid}") or {}).get("paused"))


def raised(db: Session, cid: str, since: int, loop_id: str | None = None) -> int:
    q = select(func.coalesce(func.sum(M.Order.amount), 0)).where(M.Order.creator_id == cid, M.Order.kind == "tip", M.Order.status.in_(PAID), M.Order.paid_at >= since)
    if loop_id: q = q.where(M.Order.note.startswith(f"loop:{loop_id}"))  # PRD-161: only support given for that experiment
    return int(db.scalar(q) or 0)


# ---------- tip jar (PRD-142) ----------
class JarIn(BaseModel):
    title: str = Field(min_length=1, max_length=80); goal: int = Field(ge=100, le=100_000_000)  # paise
    loopId: str | None = Field(default=None, max_length=40)  # PRD-161 micro-funding: the jar funds one experiment (Loop)


def _jar_json(db, cid, j):
    if not j: return None
    got = raised(db, cid, j["openedAt"], j.get("loopId"))
    return {**j, "raised": got, "percent": min(100, got * 100 // j["goal"]), "reached": got >= j["goal"]}


@router.put("/me/tip-jar")
def put_jar(b: JarIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    old = _get(db, f"jar:{u.id}")
    if b.loopId and not ((lp := db.get(M.Loop, b.loopId)) and lp.owner_id == u.id): raise HTTPException(404, "Loop not found")
    same = old and old.get("loopId") == b.loopId
    j = {"title": b.title, "goal": b.goal, "loopId": b.loopId, "openedAt": (old or {}).get("openedAt") if same else int(time.time() * 1000)}
    _put(db, f"jar:{u.id}", j); audit(db, u.id, "tipjar.set", f"goal={b.goal}"); db.commit()
    return _jar_json(db, u.id, j)


@router.delete("/me/tip-jar")
def close_jar(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, f"jar:{u.id}"))
    if r: db.delete(r); audit(db, u.id, "tipjar.close"); db.commit()
    return {"ok": True}


@router.get("/creators/{cid}/tip-jar")
def get_jar(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _open(db, cid, u)
    return {"jar": None if paused(db, cid) else _jar_json(db, cid, _get(db, f"jar:{cid}")), "paused": paused(db, cid),
            "refundPolicy": _get(db, f"refund:{cid}")}


# ---------- pause (PRD-159) + refund policy (PRD-157) ----------
class PauseIn(BaseModel):
    paused: bool; reason: str = Field(default="", max_length=200)


@router.put("/me/monetisation/pause")
def set_pause(b: PauseIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _put(db, f"pause:{u.id}", {"paused": b.paused, "reason": b.reason, "at": int(time.time() * 1000)})
    audit(db, u.id, "monetisation.pause" if b.paused else "monetisation.resume", b.reason); db.commit()
    return {"paused": b.paused}


class RefundIn(BaseModel):
    days: int = Field(ge=0, le=30); text: str = Field(default="", max_length=600)


@router.put("/me/refund-policy")
def set_refund(b: RefundIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = {"days": b.days, "text": b.text.strip(), "note": "LoopVib's own refund rules always apply as well."}
    _put(db, f"refund:{u.id}", p); audit(db, u.id, "refundpolicy.set", f"days={b.days}"); db.commit()
    return p


# ---------- private analytics (PRD-160, PRD-154) ----------
@router.get("/me/earn/fans", dependencies=BOOKS)
def fans(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.execute(select(M.Order.user_id, func.sum(M.Order.amount), func.count(), func.min(M.Order.paid_at), func.max(M.Order.paid_at))
                      .where(M.Order.creator_id == u.id, M.Order.status.in_(PAID)).group_by(M.Order.user_id)
                      .order_by(func.sum(M.Order.amount).desc()).limit(100)).all()
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_([r[0] for r in rows])))} if rows else {}
    return [{"userId": r[0], "handle": getattr(users.get(r[0]), "handle", None), "lifetime": int(r[1]), "payments": r[2], "first": r[3], "last": r[4]} for r in rows]


def _month_start(d: dt.datetime) -> dt.datetime: return dt.datetime(d.year, d.month, 1, tzinfo=IST)      # a month in India, as in the statements


@router.get("/me/earn/forecast", dependencies=BOOKS)
def forecast(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    cur = _month_start(dt.datetime.now(IST)); months = []
    s = cur
    for _ in range(6):
        p = _month_start(s - dt.timedelta(days=1)); months.insert(0, (p, s)); s = p
    hist = []
    for a, b in months:
        amt = db.scalar(select(func.coalesce(func.sum(M.Order.amount), 0)).where(
            M.Order.creator_id == u.id, M.Order.status.in_(PAID), M.Order.paid_at >= int(a.timestamp() * 1000), M.Order.paid_at < int(b.timestamp() * 1000)))
        hist.append({"month": a.strftime("%Y-%m"), "amount": int(amt or 0)})
    last3 = [h["amount"] for h in hist[-3:]]; avg = sum(last3) // 3
    lo, hi = min(last3), max(last3)
    return {"history": hist, "next": {"month": cur.strftime("%Y-%m"), "estimate": avg, "low": lo, "high": hi},
            "basis": "average of your last 3 full months; an estimate, not a promise"}


# ---------- part 2: costs vs revenue (PRD-155), merch links (PRD-148), name in credits (PRD-164) ----------
class CostIn(BaseModel):
    month: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$"); amount: int = Field(ge=0, le=100_000_000); note: str = Field(default="", max_length=120)


def _month_bounds(m: str) -> tuple[int, int]:
    y, mo = int(m[:4]), int(m[5:]); a = dt.datetime(y, mo, 1, tzinfo=dt.timezone.utc)
    b = dt.datetime(y + (mo == 12), mo % 12 + 1, 1, tzinfo=dt.timezone.utc)
    return int(a.timestamp() * 1000), int(b.timestamp() * 1000)


@router.post("/me/earn/costs", dependencies=BOOKS)
def add_cost(b: CostIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    k = kv_lock(db, NS, f"costs:{u.id}"); rows = list(k.value or [])      # a new row starts as {}
    if len(rows) >= 500: raise HTTPException(400, "Too many cost entries")
    rows.append({"month": b.month, "amount": b.amount, "note": b.note.strip(), "at": max(M.now_ms(), max((r["at"] for r in rows), default=0) + 1)})   # at = its name: no two alike
    k.value = rows; db.commit()
    return costs(b.month, u, db)


@router.delete("/me/earn/costs/{at}", dependencies=BOOKS)
def remove_cost(at: int, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    rows = _locked(db, f"costs:{u.id}") or []; hit = next((r for r in rows if r["at"] == at), None)
    if not hit: raise HTTPException(404, "Cost not found")
    _put(db, f"costs:{u.id}", [r for r in rows if r is not hit]); db.commit()
    return costs(hit["month"], u, db)


@router.get("/me/earn/costs", dependencies=BOOKS)
def costs(month: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month or ""): raise HTTPException(400, "month must be YYYY-MM")
    a, b = _month_bounds(month)
    from .ledger import LedgerEntry as E     # what reached the person: after the fee, refunds and shared sales. The rows "Earned this month" adds up
    net, fee = db.execute(select(func.coalesce(func.sum(E.net), 0), func.coalesce(func.sum(E.commission), 0)).where(
        E.account == "creator", E.creator_id == u.id, E.at >= a, E.at < b, E.kind.in_(("tip", "gift", "membership", "digital", "refund")))).one()
    rev = int(net)
    items = [r for r in (_get(db, f"costs:{u.id}") or []) if r["month"] == month]
    spent = sum(r["amount"] for r in items)
    return {"month": month, "revenue": rev, "costs": spent, "net": rev - spent, "fee": int(fee), "items": items,
            "note": "revenue is after the platform fee and refunds"}


class LinkIn(BaseModel):
    title: str = Field(min_length=1, max_length=60); url: str = Field(max_length=300)


@router.put("/me/merch-links", dependencies=SALES)
def set_links(links: list[LinkIn], u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if len(links) > 10: raise HTTPException(400, "Up to 10 links")
    for x in links:
        if not re.match(r"^https://[^\s/]+\.[^\s]+$", x.url): raise HTTPException(400, "Links must start with https://")
    old = {l["url"]: l.get("clicks", 0) for l in (_locked(db, f"merch:{u.id}") or [])}
    _put(db, f"merch:{u.id}", [{"title": x.title, "url": x.url, "clicks": old.get(x.url, 0)} for x in links])
    audit(db, u.id, "merch.set", f"n={len(links)}"); db.commit()
    return _get(db, f"merch:{u.id}")


@router.get("/creators/{cid}/merch", dependencies=SALES)
def get_links(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _open(db, cid, u); ls = _get(db, f"merch:{cid}") or []
    return [{"i": i, "title": l["title"], "url": l["url"], **({"clicks": l["clicks"]} if u.id == cid else {})} for i, l in enumerate(ls)]


@router.post("/creators/{cid}/merch/{i}/click", dependencies=SALES)
def click_link(cid: str, i: int, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _open(db, cid, u)
    r = db.get(M.KV, (NS, f"merch:{cid}"), with_for_update=True)
    ls = list(r.value) if r else []
    if not 0 <= i < len(ls): raise HTTPException(404, "Link not found")
    if u.id != cid: ls[i] = {**ls[i], "clicks": ls[i].get("clicks", 0) + 1}; r.value = ls; db.commit()
    return {"url": ls[i]["url"]}


class CreditIn(BaseModel):
    name: str = Field(default="", max_length=40); show: bool = True


def _supporter(db: Session, cid: str, uid: str) -> bool:
    return bool(db.scalar(select(M.Order.id).where(M.Order.creator_id == cid, M.Order.user_id == uid, M.Order.status.in_(PAID)).limit(1)))


@router.put("/creators/{cid}/credits/me")
def credit_optin(cid: str, b: CreditIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if b.show:       # taking one's own name away is always possible, whatever is switched off and whoever blocked whom
        if not feature(db, u, "creatorSales"): raise HTTPException(404, "Not available")
        _creator(db, cid, u)
        if not _supporter(db, cid, u.id): raise HTTPException(403, "Only supporters who have paid can be named in credits")
    elif not (_get(db, f"credits:{cid}") or {}).get(u.id): return {"shown": False}
    k = kv_lock(db, NS, f"credits:{cid}"); names = dict(k.value or {})
    if b.show: names[u.id] = (b.name.strip() or u.handle or "Supporter")[:40]
    else: names.pop(u.id, None)
    k.value = names; db.commit()
    return {"shown": b.show}


@router.get("/creators/{cid}/credits", dependencies=SALES)
def credits(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _open(db, cid, u); names = _get(db, f"credits:{cid}") or {}
    return {"names": sorted(names.values(), key=str.lower), "mine": names.get(u.id), "canBeNamed": u.id != cid and _supporter(db, cid, u.id)}


# ---------- part 3: exclusive Loop for top supporters (PRD-162) ----------
class TopIn(BaseModel):
    top: int = Field(ge=1, le=50)


@router.post("/me/loops/{lid}/invite-top-supporters", dependencies=SALES)
def invite_top(lid: str, b: TopIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    """Invite (never auto-add) the creator's top paying supporters. Each one joins only by accepting; invites last 7 days."""
    lp = db.get(M.Loop, lid)
    if not lp or lp.owner_id != u.id: raise HTTPException(404, "Loop not found")
    from .routes_loop_extras import live_members, lock_loop, why_not_join
    best = fans(u, db); lock_loop(db, lp, u.id, *(f["userId"] for f in best))
    room = max(0, lp.size_limit - len(live_members(lp)))
    if not room: raise HTTPException(409, "This Loop is full")
    inside = {m["id"] for m in live_members(lp)}
    inv = {k: v for k, v in (_locked(db, f"loopinv:{lid}") or {}).items() if v > M.now_ms()}
    top = [f for f in best if f["userId"] not in inside and f["userId"] not in inv and why_not_join(db, lp, db.get(M.User, f["userId"])) is None][:min(b.top, room)]
    until = M.now_ms() + 7 * 86_400_000
    for f in top:
        inv[f["userId"]] = until
        db.add(M.Notice(user_id=f["userId"], kind="system", title=f"{u.name or u.handle} invited you to a supporters-only Loop",
                        body=lp.title[:120], route="SupporterInvite", params={"id": lp.id}))
    _put(db, f"loopinv:{lid}", inv); audit(db, u.id, "loop.invite_top", f"{lp.id} n={len(top)}"); db.commit()
    return {"invited": len(top), "pending": len(inv), "expiresAt": until}


@router.get("/loops/{lid}/supporter-invite", dependencies=SALES)
def see_invite(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What the invited person says yes or no to. Nobody else learns that the Loop exists."""
    from .routes_loop_extras import why_not_join
    lp = db.get(M.Loop, lid); until = (_get(db, f"loopinv:{lid}") or {}).get(u.id, 0); why = why_not_join(db, lp, u) if lp and until > M.now_ms() else "gone"
    if why not in (None, "full"): raise HTTPException(404, "No open invite")
    o = db.get(M.User, lp.owner_id)
    return {"title": lp.title, "by": o.name or o.handle, "expiresAt": until, "full": why == "full"}


@router.delete("/loops/{lid}/supporter-invite")      # a no is always possible
def decline_invite(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    inv = dict(_locked(db, f"loopinv:{lid}") or {})
    if inv.pop(u.id, None) is not None: _put(db, f"loopinv:{lid}", inv)
    db.commit(); return {"ok": True}


@router.post("/loops/{lid}/accept-supporter-invite", dependencies=SALES)
def accept_invite(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_loop_extras import add_member, live_members, lock_loop, why_not_join
    lp = db.get(M.Loop, lid)
    if lp: lock_loop(db, lp, u.id, lp.owner_id)
    inv = _locked(db, f"loopinv:{lid}") or {}; why = why_not_join(db, lp, u) if lp else "gone"
    if why == "age" and inv.get(u.id, 0) >= M.now_ms(): db.rollback(); from .adult import need_adult; from .routes_loop_extras import AGE; need_adult(u, AGE)
    if not lp or inv.get(u.id, 0) < M.now_ms() or why not in (None, "member", "full"): db.rollback(); raise HTTPException(404, "No open invite")
    if why == "full": raise HTTPException(409, "This Loop is full")
    if why is None: add_member(lp, u, via="supporter")
    inv.pop(u.id, None); _put(db, f"loopinv:{lid}", inv); db.commit()
    return {"joined": True, "members": len(live_members(lp))}


# ---------- part 4: private coaching slot booking (PRD-150) ----------
HOLD_MS = 30 * 60_000  # an unpaid booking holds the slot for 30 minutes


class SlotIn(BaseModel):
    startAt: int = Field(gt=0); minutes: int = Field(ge=15, le=180); price: int = Field(ge=100, le=10_000_000); title: str = Field(default="1:1 session", max_length=60)


def _slot_state(db: Session, s: dict) -> str:
    oid = s.get("orderId")
    if not oid: return "open"
    o = db.get(M.Order, oid)
    if o and o.status == "paid": return "booked"
    if o and o.status in ("creating", "unknown") and o.at > M.now_ms() - 86_400_000: return "held"  # it may have been paid
    from .user_app import setting as _st
    hold = int(_st(db, "limits.bookingHoldMin") or HOLD_MS // 60_000) * 60_000   # R96: admin value
    if o and o.status == "created" and s.get("heldAt", 0) + hold > M.now_ms(): return "held"
    return "open"


@router.post("/me/coaching/slots", dependencies=SALES)
def add_slot(b: SlotIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if b.startAt < M.now_ms() + 3_600_000: raise HTTPException(400, "Slots must start at least 1 hour from now")
    from .price_book import within_range; within_range(db, "session", b.price)      # L865: the admin's range for sessions, when set
    r = kv_lock(db, NS, f"slots:{u.id}", []); now = M.now_ms()      # a booking holds its slot in the same list
    slots = [s for s in (r.value or []) if s["startAt"] > now or s.get("orderId")]      # a past one nobody booked doesn't count
    if sum(s["startAt"] > now for s in slots) >= 100: raise HTTPException(400, "Up to 100 slots")
    end = b.startAt + b.minutes * 60_000
    if any(s["startAt"] < end and b.startAt < s["startAt"] + s["minutes"] * 60_000 for s in slots): raise HTTPException(409, "Overlaps another slot")
    s = {"id": M.nid("slot"), **b.model_dump()}; r.value = [*slots, s]; db.commit()
    return s


def on_coaching_paid(db: Session, o: M.Order):
    """From mark_paid, once per order: both are told. Paid after the time went to somebody else or was taken away: the refund is asked for, staff decide."""
    from .leaving import gone_for
    from .routes_loop_extras import people_first
    people_first(db, o.user_id, o.creator_id)       # who gets a notice, before the row that names them (an erasure takes them in that order)
    db.flush(); r = _slots(db, o.creator_id); now = M.now_ms()      # _slot_state reads this order as paid
    s = next((x for x in r.value or [] if x["id"] == o.ref_id), None)
    if s and s.get("orderId") != o.id and s["startAt"] > now and o.id not in s.get("gaveUp", []) and o.at > s.get("changedAt", 0) and _slot_state(db, s) == "open":      # the payment page outlives the hold: still free, so theirs
        s = {**_free(s), "orderId": o.id, "heldAt": now, "by": o.user_id}; _save(r, s["id"], s)
    if not s or s.get("orderId") != o.id or s["startAt"] <= now:
        from .pay_orders import alert
        from .refund_requests import open_for
        open_for(db, o, "Paid after the session was taken, removed or given back")
        _say(db, o.user_id, "This session isn't free any more", "Your payment arrived after it was taken or removed. Your money was asked back for you.")
        return alert(db, o, "paid, but this session time is no longer theirs: refund it")
    who, c = db.get(M.User, o.user_id), db.get(M.User, o.creator_id); shown = lambda to, x, other: other if not x or (to and gone_for(to, x)) else x.name or x.handle    # a leaving person is named to nobody
    at = dt.datetime.fromtimestamp(s["startAt"] / 1000, dt.timezone(dt.timedelta(hours=5, minutes=30))).strftime("%d-%m-%Y %H:%M")
    if c: db.add(M.Notice(user_id=c.id, kind="system", title=f"{shown(c, who, 'Someone')} booked {s['title']}", body=f"{at} (India time), {s['minutes']} minutes", route="CreatorSales", params={"tab": "sessions"}))
    if who: db.add(M.Notice(user_id=who.id, kind="system", title=f"Booked: {s['title']}", body=f"With {shown(who, c, 'the creator')}, {at} (India time), {s['minutes']} minutes", route="Coaching"))


@router.get("/creators/{cid}/coaching", dependencies=SALES)
def list_slots(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .leaving import gone_for
    _creator(db, cid, u); now = M.now_ms(); out = []
    for s in _get(db, f"slots:{cid}") or []:
        if s["startAt"] < now: continue
        st = _slot_state(db, s)
        row = {k: s[k] for k in ("id", "startAt", "minutes", "price", "title")} | {"state": st}
        if u.id == cid and st == "booked":
            row["bookedBy"] = db.get(M.Order, s["orderId"]).user_id; b = db.get(M.User, row["bookedBy"]); row["bookedName"] = None if not b or gone_for(u, b) else b.name or b.handle
        if s.get("by") == u.id and st in ("booked", "held"): row["mine"] = True
        if st == "open" or u.id == cid or row.get("mine"): out.append(row)
    return out


class BookIn(BaseModel):
    provider: str = Field(default="razorpay", pattern="^(razorpay|cashfree)$")


@router.post("/creators/{cid}/coaching/{sid}/book", dependencies=SALES)
def book(cid: str, sid: str, b: BookIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_money import create_order, gate
    gate(db, u, "tips"); c = _open(db, cid, u)
    if c.id == u.id: raise HTTPException(400, "You can't book yourself")
    if paused(db, cid): raise HTTPException(409, "This creator has paused paid features")
    from . import monetize_eligibility as _ME  # EM-13-115: a coach must be allowed to earn (teen / suspended → never)
    if not _ME.eligible(db, c): raise HTTPException(409, "This creator can't take paid bookings yet")
    from .routes_loop_extras import people_first
    people_first(db, u.id, cid)      # before the slots: an erasure takes the person first
    r = db.get(M.KV, (NS, f"slots:{cid}"), with_for_update=True, populate_existing=True)
    slots = list(r.value) if r else []
    s = next((x for x in slots if x["id"] == sid), None)
    if not s or s["startAt"] < M.now_ms(): raise HTTPException(404, "Slot not found")
    from .pay_orders import replay
    if (same := replay(db, u, "coaching", sid, cid, s["price"], "INR", s["title"][:200])): return same  # your own earlier tap holds the slot
    if _slot_state(db, s) != "open": raise HTTPException(409, "This slot is taken")
    def hold(o):  # under the slot lock and in the order's own transaction: nobody else can take the slot in between
        r.value = [{**x, "orderId": o.id, "heldAt": M.now_ms(), "by": u.id} if x["id"] == sid else x for x in slots]
    res = create_order(db, u, kind="coaching", ref_id=sid, creator_id=cid, amount=s["price"], currency="INR", provider=b.provider,
                       description=f"{s['title']} with {c.handle}", note=s["title"], on_created=hold)
    return res


# What happens to a session after it was put up: change, removal, cancelling, payment that arrives late, reminder. The list of slots is always locked first.
def _slots(db: Session, cid: str) -> M.KV:
    from .routes_loop_extras import people_first
    people_first(db, cid, *(s.get("by") for s in _get(db, f"slots:{cid}") or []))      # whoever may get a notice, before the row that names them (as an erasure takes them)
    return kv_lock(db, NS, f"slots:{cid}", [])

def _one(r: M.KV, sid: str) -> dict:
    s = next((x for x in (r.value or []) if x["id"] == sid), None)
    if not s: raise HTTPException(404, "Slot not found")
    return s

def _save(r: M.KV, sid: str, s: dict | None): r.value = [y for y in (s if x["id"] == sid else x for x in r.value) if y]

def _say(db: Session, uid: str | None, title: str, body: str, coach: bool = False):
    if uid and db.get(M.User, uid): db.add(M.Notice(user_id=uid, kind="coaching", title=title, body=body, **({"route": "CreatorSales", "params": {"tab": "sessions"}} if coach else {"route": "Coaching"})))

def _free(s: dict) -> dict: return {k: v for k, v in s.items() if k not in ("orderId", "heldAt", "by", "movedAt", "reminded")}


class SlotPatch(BaseModel):
    startAt: int | None = Field(default=None, gt=0); minutes: int | None = Field(default=None, ge=15, le=180); price: int | None = Field(default=None, ge=100, le=10_000_000); title: str | None = Field(default=None, min_length=1, max_length=60)


@router.patch("/me/coaching/slots/{sid}", dependencies=SALES)
def change_slot(sid: str, b: SlotPatch, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = _slots(db, u.id); s = _one(r, sid); st = _slot_state(db, s); new = {**s, **b.model_dump(exclude_none=True)}; now = M.now_ms()
    if s["startAt"] <= now: raise HTTPException(409, "This session has started")
    if st == "held": raise HTTPException(409, "Somebody is paying for this session right now. Try again in half an hour")
    if st == "booked" and (new["price"], new["title"]) != (s["price"], s["title"]): raise HTTPException(409, "This session is paid for: only its time can change")
    if new["price"] != s["price"]: from .price_book import within_range; within_range(db, "session", new["price"])
    moved = (new["startAt"], new["minutes"]) != (s["startAt"], s["minutes"])
    if moved:
        if new["startAt"] < now + 3_600_000: raise HTTPException(400, "Slots must start at least 1 hour from now")
        end = new["startAt"] + new["minutes"] * 60_000
        if any(x["id"] != sid and x["startAt"] < end and new["startAt"] < x["startAt"] + x["minutes"] * 60_000 for x in r.value): raise HTTPException(409, "Overlaps another slot")
    if st != "booked": new = {**_free(new), "changedAt": now}      # a payment begun before this was for something else
    elif moved:
        new = {**new, "movedAt": now, "changedAt": now, "reminded": False}
        _say(db, s.get("by"), f"New time: {s['title']}", "Your session was moved. If the new time doesn't suit you, cancel it and your money is asked back for you.")
    _save(r, sid, new); audit(db, u.handle, "coaching.change", f"{sid} {st}"); db.commit(); return {k: v for k, v in new.items() if k in ("id", "startAt", "minutes", "price", "title")}


@router.delete("/me/coaching/slots/{sid}")
def remove_slot(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = _slots(db, u.id); s = _one(r, sid); st = _slot_state(db, s)
    if st == "held": raise HTTPException(409, "Somebody is paying for this session right now. Try again in half an hour")
    if st == "booked":
        if s["startAt"] <= M.now_ms(): raise HTTPException(409, "This session has started")
        from .refund_requests import open_for
        open_for(db, db.get(M.Order, s["orderId"]), "The coach cancelled the session")
        _say(db, s.get("by"), f"Cancelled: {s['title']}", "Your coach cancelled this session. Your money was asked back for you.")
    _save(r, sid, None); audit(db, u.handle, "coaching.remove", f"{sid} {st}"); db.commit(); return {"ok": True, "state": st}


@router.post("/creators/{cid}/coaching/{sid}/cancel")
def cancel_booking(cid: str, sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """By whoever booked it; also across a block. Paid: the slot is free again, and the refund goes by the coach's policy, except when the coach had moved it."""
    r = _slots(db, cid); s = _one(r, sid); st = _slot_state(db, s)
    if s.get("by") != u.id or st == "open": raise HTTPException(404, "Booking not found")
    if s["startAt"] <= M.now_ms(): raise HTTPException(409, "This session has started")
    o = db.get(M.Order, s["orderId"]); asked = False
    if st == "held" and o.status != "created": raise HTTPException(409, "We are checking with the bank whether this was paid. Try again in a few minutes")
    if st == "booked":
        if s.get("movedAt"):
            from .refund_requests import open_for
            asked = open_for(db, o, "The coach moved the session and the new time didn't suit") is not None
        _say(db, cid, f"Cancelled: {s['title']}", "The person who booked this session cancelled it. The time is free again.", True)
    _save(r, sid, {**_free(s), "gaveUp": [*s.get("gaveUp", []), o.id][-20:]}); audit(db, u.handle, "coaching.cancel", f"{sid} {st}"); db.commit()
    return {"ok": True, "paid": st == "booked", "orderId": o.id, "refundAsked": asked}


@router.get("/me/coaching")
def my_coaching(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """My slots, the sessions I booked, and who of the people I follow has free ones."""
    from .leaving import Away
    from .routes_money import feature_on
    from .v2common import followed_by
    now, since, show = M.now_ms(), M.now_ms() - 86_400_000, ("id", "startAt", "minutes", "price", "title")
    name = lambda i: (lambda x: {"id": x.id, "name": x.name, "handle": x.handle} if x else None)(db.get(M.User, i)) if i else None
    mine = []
    for s in sorted(_get(db, f"slots:{u.id}") or [], key=lambda s: s["startAt"]):
        st = _slot_state(db, s)
        if s["startAt"] > since and (s["startAt"] > now or st == "booked"): mine.append({k: s[k] for k in show} | {"state": st, "bookedBy": name(s.get("by")) if st == "booked" else None})
    coaches = set(db.scalars(select(M.Order.creator_id).where(M.Order.user_id == u.id, M.Order.kind == "coaching", M.Order.creator_id.is_not(None))))
    follows = set(followed_by(db, u.id)) - {u.id}; booked, hosts, away = [], [], Away(db, u.id).load(follows)
    keys = [f"slots:{i}" for i in coaches | follows]
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_(keys))) if keys else ():
        cid = r.key.split(":", 1)[1]; free = 0
        for s in r.value or []:
            if s["startAt"] <= since: continue
            st = _slot_state(db, s)
            if s.get("by") == u.id and st in ("booked", "held"): booked.append({k: s[k] for k in show} | {"state": st, "coach": name(cid), "moved": bool(s.get("movedAt"))})
            elif st == "open" and s["startAt"] > now: free += 1
        if free and cid in follows and cid not in away and not paused(db, cid): hosts.append({"coach": name(cid), "free": free})
    return {"mine": mine, "booked": sorted(booked, key=lambda s: s["startAt"]), "hosts": hosts, "paymentsOpen": feature_on(db, u, "tips")}


def remind_sessions(db: Session) -> int:
    """Within the hour before a paid session: both hear it, once. From the hiring loop."""
    now, n = M.now_ms(), 0
    from sqlalchemy import String, cast
    for key, value in db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == NS, M.KV.key.startswith("slots:", autoescape=True), cast(M.KV.value, String).contains('"orderId"', autoescape=True))).all():
        if not any(now < s["startAt"] <= now + 3_600_000 and s.get("orderId") and not s.get("reminded") for s in value or []): continue
        r = _slots(db, key.split(":", 1)[1]); out = []
        for s in r.value:
            if now < s["startAt"] <= now + 3_600_000 and not s.get("reminded") and _slot_state(db, s) == "booked":
                for who, coach in ((key.split(":", 1)[1], True), (s.get("by"), False)): _say(db, who, f"Starting within an hour: {s['title']}", "Your coaching session is about to begin.", coach)
                s = {**s, "reminded": True}; n += 1
            out.append(s)
        r.value = out; db.commit()
    return n



# ---------- part 5: direct fan support inside a Loop (PRD-136) ----------
class LoopTipIn(BaseModel):
    amount: int = Field(ge=100, le=10_000_000); note: str = Field(default="", max_length=120)
    provider: str = Field(default="razorpay", pattern="^(razorpay|cashfree)$")


@router.post("/loops/{lid}/support", dependencies=SALES)
def loop_support(lid: str, b: LoopTipIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A Loop member supports the creator right from the draft they are testing. A normal tip order, tagged with the Loop."""
    from .routes_money import create_order, gate
    gate(db, u, "tips")
    lp = db.get(M.Loop, lid)
    from .routes_loop_extras import _members
    if not lp or u.id not in _members(lp): raise HTTPException(404, "Loop not found")
    if paused(db, lp.owner_id): raise HTTPException(409, "This creator has paused tips")
    c = _open(db, lp.owner_id, u)
    return create_order(db, u, kind="tip", ref_id=c.id, creator_id=c.id, amount=b.amount, currency="INR", provider=b.provider,
                        description=f"Support for {c.handle} · {lp.title[:60]}", note=f"loop:{lid} {b.note.strip()}"[:200])


# ---------- part 6: transparent collaborator revenue split on Store products (PRD-165) ----------
class SplitPart(BaseModel):
    userId: str = Field(max_length=40); bps: int = Field(ge=100, le=9000)  # 1 %–90 % of the creator's share


def lock_split(db: Session, key: str):
    """Leaves no row behind (its name has the person's id)."""
    from sqlalchemy import text
    if db.get_bind().dialect.name == "postgresql": db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": key})


@router.put("/me/store/products/{pid}/split", dependencies=SALES)
def set_split(pid: str, parts: list[SplitPart], u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Each collaborator must accept before their share applies; changes apply to future sales only (past ledger rows never move)."""
    p = db.get(M.Product, pid)
    if not p or p.creator_id != u.id: raise HTTPException(404, "Product not found")
    if len(parts) > 5 or len({x.userId for x in parts}) != len(parts): raise HTTPException(400, "Up to 5 different collaborators")
    if sum(x.bps for x in parts) > 9000: raise HTTPException(400, "Collaborators can share at most 90 % — you keep at least 10 %")
    for x in parts:
        if x.userId == u.id or not (c := db.get(M.User, x.userId)) or c.suspended: raise HTTPException(400, f"{x.userId} can't be a collaborator")
    key = f"split:{u.id}:{pid}"; lock_split(db, key)       # also while there is no row yet: two first saves, and an answer that comes between reading and writing
    old = {x["userId"]: x for x in (_locked(db, key) or [])}
    new = [{"userId": x.userId, "bps": x.bps, "accepted": bool(old.get(x.userId, {}).get("accepted")) and old[x.userId]["bps"] == x.bps} for x in parts]
    for x in new:
        if not x["accepted"]:
            db.add(M.Notice(user_id=x["userId"], kind="system", title=f"{u.handle} wants to share {x['bps'] / 100:g} % of {p.title[:40]} sales with you",
                            body="Say yes or no to it.", route="SaleSplit", params={"id": pid}))
    _put(db, key, new); audit(db, u.id, "split.set", f"{pid} {[(x['userId'], x['bps']) for x in new]}"[:300]); db.commit()
    return new


@router.get("/store/products/{pid}/split")
def get_split(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(M.Product, pid)
    parts = (_get(db, f"split:{p.creator_id}:{pid}") or []) if p else []
    if not p or (u.id != p.creator_id and u.id not in [x["userId"] for x in parts]): raise HTTPException(404, "Product not found")      # between the seller and the people it is shared with
    names = {x.id: x.handle for x in db.scalars(select(M.User).where(M.User.id.in_([x["userId"] for x in parts] or [""])))}
    c = db.get(M.User, p.creator_id)
    return {"creator": p.creator_id, "creatorName": c and (c.name or c.handle), "title": p.title, "parts": [{**x, "handle": names.get(x["userId"])} for x in parts],
            "creatorKeepsBps": 10000 - sum(x["bps"] for x in parts if x["accepted"]), "note": "Shares are of the creator's share, after the platform fee."}


class AnswerIn(BaseModel):
    bps: int | None = Field(default=None, ge=1, le=10_000)   # the share the person was shown: a yes is for that one. A no needs none


@router.post("/store/products/{pid}/split/{action}")
def answer_split(pid: str, action: str, b: AnswerIn | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if action not in ("accept", "decline"): raise HTTPException(404, "Unknown action")
    p = db.get(M.Product, pid)
    r = db.get(M.KV, (NS, f"split:{p.creator_id}:{pid}"), with_for_update=True, populate_existing=True) if p else None
    parts = [dict(x) for x in (r.value if r else [])]
    me = next((x for x in parts if x["userId"] == u.id), None)
    if not me: raise HTTPException(404, "No split for you on this product")
    if action == "accept" and (b is None or b.bps is None): raise HTTPException(422, "Say which share you accept")
    if action == "accept" and b.bps != me["bps"]: raise HTTPException(409, f"The share has changed since you saw it: it is {me['bps'] / 100:g} % now")
    if action == "accept":
        from .realtime import feature
        if not feature(db, u, "creatorSales"): raise HTTPException(404, "Not available")
        me["accepted"] = True
    else: parts = [x for x in parts if x["userId"] != u.id]
    r.value = parts; audit(db, u.id, f"split.{action}", pid); db.commit()
    return {"accepted": action == "accept"}


# ---------- PRD-187 / PRD-189 (vlq #230): Loop → public conversion and cost per verified relationship ----------
@router.get("/me/earn/loop-metrics")
def loop_metrics(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Real numbers only. Conversion = Loops released publicly ÷ Loops that finished testing (released, archived or failed).
    A verified relationship = a supporter who has actually paid you at least once; cost = the costs you logged (/me/earn/costs)."""
    rows = db.execute(select(M.Loop.status, func.count()).where(M.Loop.owner_id == u.id, M.Loop.demo.is_(False)).group_by(M.Loop.status)).all()
    by = {s: n for s, n in rows}; done = sum(n for s, n in by.items() if s != "testing")
    paying = len(fans(u, db)); spent = sum(r["amount"] for r in (_get(db, f"costs:{u.id}") or []))
    return {"loops": {"testing": by.get("testing", 0), "finished": done, "released": by.get("released", 0)},
            "conversionRate": round(by.get("released", 0) / done, 3) if done else None,
            "verifiedRelationships": paying, "costLogged": spent,
            "costPerVerifiedRelationship": round(spent / paying) if paying and spent else None,
            "note": "None = not enough data yet; nothing here is estimated"}
