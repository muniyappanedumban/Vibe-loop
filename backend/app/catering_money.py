"""Food, Catering & Events: the money side (vibeloop9, 28 Dec). Owner 28 Dec 11:30: only LoopVib's own income goes to the company account:
the platform fee on both sides, the booking fee, the commission (fixed, %, guest slabs, value slabs; a store's own rule = negotiated; none = zero)
and the plans. Everything else (food, staff, travel, equipment, tips) the customer pays the provider directly, as Home services does.
The prices, the fee kinds (cater_*) and the lines of a booking are catering.py (vibeloop5); this file books what LoopVib earns and keeps
what is still owed. Nothing here has an amount of its own: every rupee comes from a fee rule, a price-book item or a plan the admin typed.

  on_done(db, booking)                     the booking is finished: the provider's part (platform fee + commission) comes from the provider's
                                           store wallet (shop_pay.take, as home_services._fees); a closed wallet leaves it as an open receivable
  fees_order(db, u, booking)               the customer's part (booking fee + platform fee) as one LoopVib payment, order kind cater_fee
  outside(db, booking, which, evidence)    the customer paid the provider outside: the evidence is kept and the provider's part becomes a receivable
                                           until finance reconciles it (admin: /admin/catering/owed)
  registration fees                        join_fee-style orders with the cater_join_* kinds, one for each store (GET /catering/join, POST /catering/join/{kind}/pay)
  plans                                    ShopPlan side "catering" (30 / 180 / 365 days typed by the admin), through the existing /shop/plans; no automatic debit
  Finance desk                             "Catering & Events": the month's registration fees, commission, platform fees, plans, what is owed, rule history
Switches: catering (vibeloop5) and under it cateringFees, cateringPlans; all OFF; per person and per place through the usual checks."""
from datetime import datetime, timezone, timedelta
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import join_fee as JF, models as M, models_shop as S, money_pauses as MP, price_book as PB, shop_admin as SA, shop_base as B, shop_money as MO, shop_pay as SP, shop_pay_desks as SD, shop_plan_limits as PLM
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .security import audit, current_user

SWITCH, FEES_SW, PLANS_SW = "catering", "cateringFees", "cateringPlans"
for _k in (SWITCH, FEES_SW, PLANS_SW): BASE["features"].setdefault(_k, False); META.setdefault(_k, ("shop", "vibeloop5", "normal", ["shop", "shopBookings"] if _k == SWITCH else [SWITCH]))
GROUP, SIDE, KIND = "Catering & Events", "catering", "shop_fee"      # the admin's desk group; the plan side; every LoopVib payment of this part is a shop fee (note "cater:…"), like a plan's
if GROUP not in SA.GROUPS: SA.GROUPS.insert(SA.GROUPS.index("Plans and fees") + 1, GROUP)
# the three switches are shop parts with their plain lines in catering.py (vibeloop5, vl5-catering-1); only pay_cater_fee is written here
OWED, OUTSIDE, PAID_JOIN = "cater_owed", "cater_outside", "cater_join"      # KV: receivables by booking; evidence of payments outside; registration fees paid, by store
US, PROVIDER = "loopvib", "provider"
WALLET_TAG = {"fee_store": "fee", "commission": "share"}      # the wallet key of each of the provider's lines: cater:{bid}:fee / :share
PLAN_DAYS = (30, 180, 365)      # monthly, six months, yearly: the admin types the prices
IST = timezone(timedelta(minutes=330))
router = APIRouter(tags=["catering-money"])

# ---- registration fees: price-book items of the join section, sold by join_fee's own order path; one for each store, the payer always explicit
JOIN = {"cater_join_business": "Catering: business registration", "cater_join_owner": "Catering: owner verification", "cater_join_staff": "Catering: staff member",
        "cater_join_chef": "Catering: chef", "cater_join_server": "Catering: server", "cater_join_temp": "Catering: temporary worker", "cater_renew": "Catering: yearly renewal", "cater_verify": "Catering: verification visit"}
PAYER = {k: ("owner" if k in ("cater_join_business", "cater_join_owner", "cater_renew", "cater_verify") else "person") for k in JOIN}      # who pays: the business owner, or the person who joins the team
for _k, _n in JOIN.items(): JF.SWITCH[_k] = FEES_SW; JF.NAME[_k] = _n; JF.CODE[_k] = PB.code_of("join", _n); JF.KINDS[_k] = KIND
PB.SEED += [("join", PB._A, n, 0, True) for n in JOIN.values() if PB.code_of("join", n) not in {PB.code_of(s, nm) for s, _t, nm, *_ in PB.SEED}]      # no amount: the admin sets it
# ---- plan limits a caterer's plan may carry (counted by shop_plan_limits while its switch is on); typed on the Plans desk like the others
PLM.WHAT.setdefault("caterStaff", ("caterStaffMax", "Team members of a caterer or event planner", "team members")); PLM.WHAT.setdefault("promos", ("promosMax", "Promotions each 30 days", "promotions"))
SD.LIMITS = tuple(dict.fromkeys((*SD.LIMITS, "caterStaffMax", "promosMax")))

def _cater(r: S.ShopBooking) -> dict: return (r.data or {}).get("cater") or {}
def lines_of(r: S.ShopBooking) -> list[dict]: return list((_cater(r).get("price") or {}).get("lines") or [])
def ours(r: S.ShopBooking, payer: str | None = None) -> list[dict]:
    """LoopVib's own lines of a booking: to == loopvib; payer narrows it to the customer's or the provider's."""
    return [l for l in lines_of(r) if l.get("to") == US and (payer is None or l.get("payer") == payer)]
def _sum(ls: list[dict]) -> tuple[int, int]: return sum(int(l.get("amount") or 0) for l in ls), sum(int(l.get("tax") or 0) for l in ls)
def _on(db: Session, u: M.User | None, s: S.ShopStore | None, part: str = FEES_SW) -> bool: return B.on(db, u, SWITCH, s) and B.on(db, u, part, s)
def _need(db: Session, u: M.User, s: S.ShopStore | None, part: str = FEES_SW) -> None:
    if not _on(db, u, s, part): raise HTTPException(404, "Not found")

def wallet_takes(db: Session, s: S.ShopStore) -> bool:
    """May LoopVib take from this provider's wallet today? Not after they left it, and not while wallets are paused (home_services.wallet_open)."""
    ls = SP.wallet(db, s.owner_id, "store")
    return not (ls and ls[-1]["kind"] == "leave") and MP.shown(db, db.get(M.User, s.owner_id), "shop_wallet")

def _owe(db: Session, r: S.ShopBooking, ls: list[dict], why: str, by: str = "system") -> dict:
    """What the provider still owes LoopVib for this booking, as one open receivable. The same booking again adds nothing twice."""
    amount, tax = _sum(ls); x = kv_lock(db, OWED, r.id, {}); v = dict(x.value or {})
    if v.get("state") in ("paid", "waived") or not amount: return v
    v = {"storeId": r.store_id, "bookingId": r.id, "what": r.what, "amount": amount, "tax": tax, "lines": [{"key": l["key"], "amount": l["amount"], "tax": l.get("tax", 0)} for l in ls], "state": "open", "why": why, "at": v.get("at") or M.now_ms(), "by": by, "history": [*(v.get("history") or []), {"state": "open", "at": M.now_ms(), "by": by, "why": why}][-20:]}
    x.value = v; audit(db, by, "cater.owed", f"{r.id} {r.store_id} ₹{amount / 100:g} {why}"); return v

def on_done(db: Session, r: S.ShopBooking, by: str = "system") -> dict:
    """The booking is finished (came): LoopVib's part from the provider, once. From the store wallet when it is open (one line for the platform fee,
    one for the commission, GST inside, booked in the journal by shop_pay.take); otherwise an open receivable finance follows up. The customer's own
    fees were paid through LoopVib before (fees_order); whatever of them is still open is noted on the receivable too, never taken from the provider."""
    s = db.get(S.ShopStore, r.store_id); mine = ours(r, PROVIDER)
    if not s or not mine: return {"taken": 0, "owed": 0}
    if _cater(r).get("pay", {}).get("outside"): return {"taken": 0, "owed": _owe(db, r, mine, "paid outside: awaiting reconciliation", by).get("amount", 0)}
    if not wallet_takes(db, s): return {"taken": 0, "owed": _owe(db, r, mine, "the provider's wallet is closed", by).get("amount", 0)}
    taken = 0
    for l in mine:
        if int(l.get("amount") or 0) > 0 and SP.take(db, s.owner_id, "store", "fee", int(l["amount"]), int(l.get("tax") or 0), f"cater:{r.id}:{WALLET_TAG.get(l['key'], l['key'])}", f"{l.get('name') or l['key']}, {r.what}"[:300], by=by, ref=r.id): taken += int(l["amount"])
    if taken: audit(db, by, "cater.fees", f"{r.id} {s.id} ₹{taken / 100:g} from the wallet")
    return {"taken": taken, "owed": 0}

def fees_order(db: Session, u: M.User, r: S.ShopBooking) -> dict | None:
    """The customer's part (booking fee + platform fee) as one LoopVib payment, kind cater_fee, when the booking is confirmed. None: nothing to pay.
    The order's id is kept with the booking (data.cater.pay.feeOrder); the same booking asked again returns the open order."""
    s = db.get(S.ShopStore, r.store_id); _need(db, u, s); amount, _tax = _sum(ours(r, "customer"))
    if amount <= 0: return None
    if (oid := _cater(r).get("pay", {}).get("feeOrder")) and (o := db.get(M.Order, oid)) and o.status in ("created", "paid"):
        return {"orderId": o.id, "payUrl": o.pay_url, "amount": o.amount, "paid": o.status == "paid"}
    if not MP.shown(db, u, KIND): raise HTTPException(409, "This payment isn't open now. Nothing was charged")
    from .routes_money import create_order
    def made(o: M.Order) -> None:
        d = dict(r.data or {}); c = dict(d.get("cater") or {}); c["pay"] = {**(c.get("pay") or {}), "feeOrder": o.id, "feeAmount": amount}; d["cater"] = c; r.data = d
    x = create_order(db, u, kind=KIND, ref_id=r.id, creator_id=None, amount=amount, currency="INR", provider=None, description=f"LoopVib fee: {r.what}"[:120], note=f"cater:fees:{r.id}", on_created=made)
    return {"orderId": x["orderId"], "payUrl": x["payUrl"], "amount": amount, "paid": False, "testMode": x["testMode"]}

def outside(db: Session, r: S.ShopBooking, which: str, evidence: dict | str | None, by: str = "system") -> dict:
    """The customer says they paid the provider outside LoopVib (which: advance | final). The words and pictures are kept as evidence; the provider's
    part (platform fee + commission) is an open receivable until finance says yes (reconcile) and marks it paid. Nothing is taken from anybody here."""
    if which not in ("advance", "final"): raise HTTPException(422, "Which payment: advance or final?")
    ev = evidence if isinstance(evidence, dict) else {"text": str(evidence or "")[:500]}
    x = kv_lock(db, OUTSIDE, f"{r.id}:{which}", {}); v = dict(x.value or {})
    if v.get("at"): return v      # the first evidence stays; finance decides on it
    v = {"bookingId": r.id, "storeId": r.store_id, "which": which, "evidence": ev, "state": "open", "at": M.now_ms(), "by": by}; x.value = v
    d = dict(r.data or {}); c = dict(d.get("cater") or {}); c["pay"] = {**(c.get("pay") or {}), "outside": True}; d["cater"] = c; r.data = d
    if mine := ours(r, PROVIDER): _owe(db, r, mine, f"paid outside ({which}): awaiting reconciliation", by)
    audit(db, by, "cater.outside", f"{r.id} {which}"); return v

def reconcile(db: Session, r: S.ShopBooking, which: str, ok: bool, by: str, reason: str) -> dict:
    """Finance looked at the evidence. Yes: the payment outside is accepted, the receivable stays open until it is paid or waived. No: the customer is asked again."""
    x = kv_lock(db, OUTSIDE, f"{r.id}:{which}", {}); v = dict(x.value or {})
    if not v: raise HTTPException(404, "Not found")
    v = {**v, "state": "ok" if ok else "no", "decidedAt": M.now_ms(), "decidedBy": by, "reason": reason[:300]}; x.value = v
    audit(db, by, "cater.outside." + ("yes" if ok else "no"), f"{r.id} {which} {reason[:80]}"); return v

def owed(db: Session, store_id: str) -> int:
    """Paise this provider still owes LoopVib: open receivables of its bookings plus a wallet below zero. For the provider's desk."""
    rows = db.scalars(select(M.KV).where(M.KV.ns == OWED, M.KV.value["storeId"].as_string() == store_id, M.KV.value["state"].as_string() == "open")).all()
    s = db.get(S.ShopStore, store_id); below = -min(0, MO.left(SP.wallet(db, s.owner_id, "store"))) if s else 0
    return sum(int((x.value or {}).get("amount") or 0) for x in rows) + below

def plan_of(db: Session, s: S.ShopStore) -> dict | None:
    """The plan a caterer runs on now, with what it allows: {id, name, until, days, listed, caterStaffMax, promosMax}. None: no plan (nothing is hidden for it unless the admin says so)."""
    u = SP.plan_now(db, s.owner_id, SIDE, s.id); pl = db.get(S.ShopPlan, u.plan_id) if u else None
    if not u or not pl: return None
    w = pl.what or {}; return {"id": u.id, "planId": pl.id, "name": pl.name, "until": u.until_at, "state": u.state, "days": pl.days, "listed": (w.get("level") or "") != "hidden", "caterStaffMax": w.get("caterStaffMax"), "promosMax": w.get("promosMax")}

def plan_allows(db: Session, s: S.ShopStore, what: str, have: int = 0) -> bool:
    """May this provider have one more of `what` (caterStaff, promos) under its plan? No plan, no limit typed, or the limits switch off: yes."""
    p = plan_of(db, s); key = PLM.WHAT.get(what, (what,))[0]
    return True if not p or not PLM.is_on(db) or not isinstance(p.get(key), int) else have < p[key]

# ---------------------------------------------------------------- registration fees
def _paid_join(db: Session, sid: str) -> dict: r = db.get(M.KV, (PAID_JOIN, sid)); return dict(r.value or {}) if r else {}

def join_view(db: Session, u: M.User, s: S.ShopStore) -> list[dict]:
    """Every registration fee of this store: the amount for this person and place (the admin's price-book price and rules, 0 = free), who pays, and when it was paid."""
    paid = _paid_join(db, s.id); place = {"state": s.state_code, "district": s.district, "pin": s.pin}
    return [{"kind": k, "name": n, "payer": PAYER[k], "amount": JF.amount(db, u, k, place), "paid": paid.get(k)} for k, n in JOIN.items()]

@router.get("/catering/join")
def join_fees(storeId: str = Query(max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = B.store_of(db, u, storeId); _need(db, u, s)
    return {"items": join_view(db, u, s), "note": "Registration fees go to LoopVib. Food, staff, travel and tips are paid to the provider directly."}

class JoinPayIn(BaseModel): storeId: str = Field(max_length=40); amount: int = Field(ge=0, le=MO.MOST)

@router.post("/catering/join/{kind}/pay")
def join_pay(kind: str, b: JoinPayIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Pay one registration fee for a store, once. The owner pays the business ones; a team member pays their own. A free fee (0) is marked paid at once."""
    if kind not in JOIN: raise HTTPException(404, "Not found")
    s = B.store_of(db, u, b.storeId, "owner" if PAYER[kind] == "owner" else ()); _need(db, u, s)
    if _paid_join(db, s.id).get(kind): raise HTTPException(409, "This was paid already")
    n = JF.amount(db, u, kind, {"state": s.state_code, "district": s.district, "pin": s.pin})
    if n != b.amount: raise HTTPException(409, "The price is another one now. Please look again")
    if n == 0:
        x = kv_lock(db, PAID_JOIN, s.id, {}); x.value = {**dict(x.value or {}), kind: {"at": M.now_ms(), "by": u.id, "amount": 0, "orderId": None}}
        audit(db, u.handle, "cater.join", f"{s.id} {kind} free"); db.commit(); return {"paid": True, "amount": 0}
    if not MP.shown(db, u, KIND): raise HTTPException(409, "This payment isn't open now. Nothing was charged")
    if o := db.scalar(select(M.Order).where(M.Order.user_id == u.id, M.Order.kind == KIND, M.Order.ref_id == s.id, M.Order.note == f"cater:join:{kind}", M.Order.status == "created", M.Order.pay_url.is_not(None)).limit(1)):
        return {"paid": False, "orderId": o.id, "payUrl": o.pay_url, "amount": o.amount}
    r = JF._order(db, u, kind, s.id, n, f"cater:join:{kind}"); return {"paid": False, **r}

def on_paid(db: Session, o: M.Order) -> None:
    """From shop_pay.on_paid only, once for each shop_fee order with a cater: note: a registration fee is written against its store; a booking's fees are marked paid on the booking."""
    note = (o.note or "").removeprefix("cater:")
    if note.startswith("join:"):
        kind = note[5:]; x = kv_lock(db, PAID_JOIN, o.ref_id, {}); x.value = {**dict(x.value or {}), kind: {"at": M.now_ms(), "by": o.user_id, "amount": o.amount, "orderId": o.id}}
        audit(db, "system", "cater.join", f"{o.ref_id} {kind} ₹{o.amount / 100:g} {o.id}")
    elif note.startswith("fees:") and (r := db.get(S.ShopBooking, o.ref_id, with_for_update=True)):
        d = dict(r.data or {}); c = dict(d.get("cater") or {}); c["pay"] = {**(c.get("pay") or {}), "feesPaid": M.now_ms(), "feeOrder": o.id}; d["cater"] = c; r.data = d
        audit(db, "system", "cater.fees.paid", f"{r.id} ₹{o.amount / 100:g} {o.id}")

def money_gone(db: Session, o: M.Order) -> None:
    """All of the payment went back (shop_pay.fee_returned): a registration fee is no longer paid; a booking's fees are open again."""
    note = (o.note or "").removeprefix("cater:")
    if note.startswith("join:"):
        x = kv_lock(db, PAID_JOIN, o.ref_id, {}); v = dict(x.value or {}); v.pop(note[5:], None); x.value = v; audit(db, "system", "cater.join.back", f"{o.ref_id} {note[5:]} {o.id}")
    elif note.startswith("fees:") and (r := db.get(S.ShopBooking, o.ref_id, with_for_update=True)):
        d = dict(r.data or {}); c = dict(d.get("cater") or {}); p = {**(c.get("pay") or {})}; p.pop("feesPaid", None); p["feesBack"] = M.now_ms(); c["pay"] = p; d["cater"] = c; r.data = d; audit(db, "system", "cater.fees.back", f"{r.id} {o.id}")

# ---------------------------------------------------------------- finance: receivables
FIN_READ, FIN_WRITE = perm("finance.read"), perm("finance")

def _owed_json(x: M.KV) -> dict: return {"bookingId": x.key, **(x.value or {})}

@router.get("/admin/catering/owed")
def owed_list(storeId: str = Query("", max_length=40), state: Literal["", "open", "paid", "waived"] = "", a: M.User = Depends(FIN_READ), db: Session = Depends(get_db)):
    """What providers owe LoopVib after bookings paid outside or with a closed wallet, newest first, with the evidence of the payments outside."""
    q = select(M.KV).where(M.KV.ns == OWED)
    if storeId: q = q.where(M.KV.value["storeId"].as_string() == storeId)
    if state: q = q.where(M.KV.value["state"].as_string() == state)
    rows = sorted((_owed_json(x) for x in db.scalars(q.limit(500))), key=lambda v: -(v.get("at") or 0))
    ev = {x.key: x.value for x in db.scalars(select(M.KV).where(M.KV.ns == OUTSIDE, M.KV.key.in_([f"{v['bookingId']}:{w}" for v in rows for w in ("advance", "final")])))} if rows else {}
    for v in rows: v["outside"] = [ev[k] for k in (f"{v['bookingId']}:advance", f"{v['bookingId']}:final") if k in ev]
    return {"items": rows, "open": sum(v["amount"] for v in rows if v["state"] == "open")}

class OwedStepIn(BaseModel): reason: str = Field(min_length=5, max_length=300); ref: str = Field("", max_length=60)

@router.post("/admin/catering/owed/{bid}/{step}")
def owed_step(bid: str, step: Literal["paid", "waive", "outsideYes", "outsideNo"], b: OwedStepIn, which: Literal["advance", "final"] = Query("final"), a: M.User = Depends(FIN_WRITE), db: Session = Depends(get_db)):
    """paid: the provider settled it (bank reference in ref): booked as LoopVib's income, GST inside. waive: finance lets it go, with the reason. outsideYes / outsideNo: the evidence of a payment outside was accepted or not."""
    r = db.get(S.ShopBooking, bid)
    if not r: raise HTTPException(404, "Not found")
    if step in ("outsideYes", "outsideNo"): v = reconcile(db, r, which, step == "outsideYes", a.handle, b.reason); db.commit(); return v
    x = kv_lock(db, OWED, bid, {}); v = dict(x.value or {})
    if v.get("state") != "open": raise HTTPException(409, "Nothing is open here")
    if step == "paid" and not b.ref.strip(): raise HTTPException(422, "Give the bank or UPI reference of the payment")
    if step == "paid": SP.post(db, "shop_fee", [("bank", None, v["amount"]), ("revenue_commission", None, v["tax"] - v["amount"]), ("tax_payable", None, -v["tax"])], f"caterowed:{bid}", bid, f"Catering receivable settled, {r.what}"[:200], False, a.handle)
    v = {**v, "state": "paid" if step == "paid" else "waived", "ref": b.ref.strip() or None, "reason": b.reason, "decidedAt": M.now_ms(), "decidedBy": a.handle, "history": [*(v.get("history") or []), {"state": "paid" if step == "paid" else "waived", "at": M.now_ms(), "by": a.handle, "why": b.reason}][-20:]}
    x.value = v; audit(db, a.handle, f"cater.owed.{v['state']}", f"{bid} ₹{v['amount'] / 100:g} {b.reason[:80]}"); db.commit(); return _owed_json(x)

# ---------------------------------------------------------------- the Finance desk: Catering & Events
def _month(q: SA.Ask) -> tuple[int, int, str]:
    t = datetime.now(IST); y, m = (int(q.q[:4]), int(q.q[5:7])) if q.q and len(q.q) == 7 and q.q[4] == "-" and q.q[:4].isdigit() and q.q[5:].isdigit() and 1 <= int(q.q[5:]) <= 12 else (t.year, t.month)
    a = datetime(y, m, 1, tzinfo=IST); z = datetime(y + (m == 12), m % 12 + 1, 1, tzinfo=IST); return int(a.timestamp() * 1000), int(z.timestamp() * 1000), f"{y:04d}-{m:02d}"

def _busy(db: Session) -> bool: return bool(db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns.in_((OWED, OUTSIDE, PAID_JOIN)))))

@SA.desk("catering-money", "Catering & Events: money", area="shop_money", group=GROUP, by_place=False, busy=_busy)
def money_desk(db: Session, a: M.User, q: SA.Ask) -> dict:
    """One month of LoopVib's own income from caterers and event planners, what is owed, and the history of the fee rules. Type a month (2026-12) in the search box."""
    tab = q.tab or "month"; start, end, label = _month(q); W = S.ShopWalletLine
    if tab == "owed":
        rows = sorted((_owed_json(x) for x in db.scalars(select(M.KV).where(M.KV.ns == OWED).limit(500))), key=lambda v: -(v.get("at") or 0))
        return {"tabs": [["month", "This month"], ["owed", "Owed to LoopVib"], ["rules", "Rule history"]], "head": ["Booking", "Provider", "Amount", "State", "Why", "Since"], "next": None,
                "rows": [{"id": v["bookingId"], "cells": [v.get("what") or v["bookingId"], v.get("storeId"), {"paise": v["amount"]}, v["state"], v.get("why") or "", {"at": v.get("at")}]} for v in rows],
                "note": "Open rows are settled or waived at /admin/catering/owed. A provider with an open row sees it on its desk as owed."}
    if tab == "rules":
        rs = db.scalars(select(S.ShopFeeRule).where(S.ShopFeeRule.kind.like("cater_%")).order_by(S.ShopFeeRule.from_at.desc()).limit(300)).all()
        return {"tabs": [["month", "This month"], ["owed", "Owed to LoopVib"], ["rules", "Rule history"]], "head": ["Fee", "Rule", "From", "Until", "By", "Ended by"], "next": None,
                "rows": [{"id": r.id, "cells": [PA_FEES().get(r.kind, r.kind), _rule_words(r.rule or {}), {"at": r.from_at}, {"at": r.until_at} if r.until_at else "live", r.by_id, r.ended_by or ""]} for r in rs],
                "note": "A rule is ended and written again, never changed: a booking keeps the rule it was priced with. Negotiated: a rule whose place is one store. Zero: no live rule, or one that is off."}
    fees = db.execute(select(W.kind, func.sum(-W.amount)).where(W.key.like("store:cater:%"), W.at >= start, W.at < end).group_by(W.kind)).all()
    share = db.scalar(select(func.coalesce(func.sum(-W.amount), 0)).where(W.key.like("store:cater:%:share"), W.at >= start, W.at < end)) or 0
    fee_store = db.scalar(select(func.coalesce(func.sum(-W.amount), 0)).where(W.key.like("store:cater:%:fee"), W.at >= start, W.at < end)) or 0
    paid = db.execute(select(M.Order.note, func.sum(M.Order.amount)).where(M.Order.kind == KIND, M.Order.status == "paid", M.Order.at >= start, M.Order.at < end).group_by(M.Order.note)).all()
    joins = sum(n for note, n in paid if (note or "").startswith("join:")); customer = sum(n for note, n in paid if (note or "").startswith("fees:"))
    plans = db.scalar(select(func.count()).select_from(S.ShopPlanUse).join(S.ShopPlan, S.ShopPlan.id == S.ShopPlanUse.plan_id).where(S.ShopPlan.side == SIDE, S.ShopPlanUse.state.in_(SP.NOW))) or 0
    plan_money = db.scalar(select(func.coalesce(func.sum(S.ShopPlan.price), 0)).select_from(S.ShopPlanUse).join(S.ShopPlan, S.ShopPlan.id == S.ShopPlanUse.plan_id).where(S.ShopPlan.side == SIDE, S.ShopPlanUse.state.in_(("live", "grace")), S.ShopPlanUse.from_at >= start, S.ShopPlanUse.from_at < end)) or 0
    open_owed = sum(int((x.value or {}).get("amount") or 0) for x in db.scalars(select(M.KV).where(M.KV.ns == OWED, M.KV.value["state"].as_string() == "open")))
    waiting = db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == OUTSIDE, M.KV.value["state"].as_string() == "open")) or 0
    rows = [("Registration fees paid", joins), ("Booking and platform fees paid by customers", customer), ("Platform fee from providers (wallet)", fee_store), ("Commission from providers (wallet)", share), ("Plans begun (money)", plan_money), ("Still owed by providers (open)", open_owed)]
    return {"tabs": [["month", "This month"], ["owed", "Owed to LoopVib"], ["rules", "Rule history"]], "head": ["What", label], "next": None,
            "rows": [{"id": f"n{i}", "cells": [n, {"paise": v}]} for i, (n, v) in enumerate(rows)] + [{"id": "plans", "cells": ["Plans running now", plans]}, {"id": "outside", "cells": ["Payments outside waiting for a look", waiting]}, *({"id": f"w{k}", "cells": [f"Wallet lines of kind {k}", {"paise": int(v or 0)}]} for k, v in fees if k not in ("fee",))],
            "note": "Only LoopVib's own income is here: registration fees, booking and platform fees, commission and plans. Food, staff, travel, equipment and tips are the provider's and never pass through LoopVib. Prices: Fees (cater_*), the price book (join section) and Plans (side catering)."}

def PA_FEES() -> dict:
    from . import shop_papers as PA
    return PA.FEES

def _rule_words(r: dict) -> str:
    bits = [f"₹{r['amount'] / 100:g}" if r.get("amount") is not None else "", f"{r['bps'] / 100:g}%" if r.get("bps") else "", f"{len(r['steps'])} value steps" if r.get("steps") else "", f"{len(r['guestSteps'])} guest steps" if r.get("guestSteps") else "",
            f"₹{r['perGuest'] / 100:g} a guest" if r.get("perGuest") else "", "one store" if (r.get("scope") or {}).get("store") else "", "" if r.get("on") else "off"]
    return ", ".join(b for b in bits if b) or "nothing set"
