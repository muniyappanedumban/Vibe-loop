"""The shop's money, kept: wallets, plans, opening amounts, bills, money back, money to stores, the cash book. The sums come from shop_money and shop_papers; nothing is worked out here twice.
Online money (owner, 16 Dec): the payment company holds the buyer's payment, sends LoopVib only its fee and releases the store's share some days after delivery (2 at the start, admin). LoopVib never holds it:
the accounts shop_held and shop_payable only follow what the payment company has to pay out. An open complaint holds that one order. A penalty or a wallet below zero stops new orders, never money that was earned.
Plan .coord/SHOP_PLAN.md (owner, 16 Dec). Everything starts OFF, no amount is filled in, and no payment leaves here: staff write down a transfer they made themselves.

Paying goes through routes_money.create_order, like every other payment (locally that is the sandbox page: a test payment). Three kinds of order:
  shop_order   a buyer's order. The money is held, not earned, until the store delivers      ref = shop_orders.id
  shop_fee     a plan and its opening amounts: our own sale                                  ref = shop_plan_uses.id
  shop_wallet  money a store or driver keeps for LoopVib's plans and fees                    ref = the person
Never behind a part's switch: seeing the wallet, closing it, bills, money back, reports.

  GET  /shop/plans?side=&storeId=                     plans, the one in use, what opening costs, line by line
  POST /shop/plans/{id}/take {key, storeId, pay}      pay: online | wallet. A free trial once for each side
  GET  /shop/wallet?side=                             lines and what is left
  POST /shop/wallet/add {side, amount, key}           a payment page
  POST /shop/wallet/leave {side}                      close it: all that is left goes back
  GET  /shop/stores/{id}/money                        what each order brings, what was sent, what is coming
  GET|POST /shop/stores/{id}/cash                     the cash book
  GET|POST /shop/stores/{id}/offers · POST …/offers/{oid}/stop
  GET  /shop/orders/{id}/bill[?format=pdf] · GET /shop/stores/{id}/orders/{partId}/bill[?format=pdf]
  GET  /shop/stores/{id}/reports/{name}?kind=&day=&to=&format=json|csv|xlsx|pdf"""
import logging
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, cast, func, select, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_money as MO, shop_papers as PA
from .shop_more import own
from .db import get_db
from .kvutil import insert_once, kv_lock, kv_put
from .ratelimit import write_limit
from .security import audit, current_user
from .config_resolver import BASE
from .feature_registry import META

log = logging.getLogger("vibeloop.shop"); router = APIRouter(tags=["shop-money"])
DAY = 86_400_000; SIDES = ("store", "driver", "catering"); Side = Literal["store", "driver", "catering"]      # catering: plans of a caterer or event planner (catering_money.py, 28 Dec), paid like a store's
W, U, PL, SE, P, O = S.ShopWalletLine, S.ShopPlanUse, S.ShopPlan, S.ShopSettlement, S.ShopOrderPart, S.ShopOrder
HELD, OWED_TO, CARRY = "shop_held", "shop_payable", "shop_delivery_cost"      # buyers' money until delivery; what a store is to get; what delivery people earn
# The admin's numbers (desk "plans"). None = not set: nothing is asked and nothing is taken.
SET = {"needPlanStore": (False, "Stores need a plan"), "needPlanDriver": (False, "Delivery people need a plan"), "needWalletStore": (False, "Stores need money in the wallet"), "needWalletDriver": (False, "Delivery people need money in the wallet"),
       "needPlanCatering": (False, "Caterers and event planners need a plan"), "needWalletCatering": (False, "Caterers and event planners need money in the wallet"), "smallestCatering": (None, "Smallest amount in a caterer's wallet"),
       "smallestStore": (None, "Smallest amount in a store's wallet"), "smallestDriver": (None, "Smallest amount in a delivery person's wallet"), "graceDays": (0, "Days a plan still works after its end"), "tellDays": (3, "Days before the end to tell the person"),
       "lostChargeback": ("hand", "Who bears a lost chargeback on a shop order: hand (finance books it), store (taken off the store's share) or loopvib (LoopVib's loss)"),
       "settleFor": ("", "Other days for some: kind:food=1, plan:ID=1, store:ID=3 (the store counts first, then its plan, then its kind)"),
       "liftKeepFee": (False, "Lift: the fee stays when the person cancels it. Off: it always goes back"), "bannerCancelHours": (None, "Hours before its start a paid banner can still be cancelled"), "bannerStopBps": (None, "Money back for the days left when a store stops a running banner, in hundredths of a percent")}

def settings(db: Session) -> dict:
    r = db.get(M.KV, ("shop", "money")); v = r.value if r and isinstance(r.value, dict) else {}
    from .shop_opening import sending
    s = sending(db); return {k: v.get(k, d) for k, (d, _n) in SET.items()} | {"settleDays": s["storeDays"]} | {k: s[k] for k in ("newDays", "goldDays", "driverDays", "least", "stopOwing")}      # the days live in one place: the desk "When money is sent"

def tax_rates(db: Session) -> tuple[int | None, int | None]:
    """(TCS, TDS) from the one place finance sets them with two people: GST & invoices, Tax rules (tax_rules.py). Switch off or not set: nothing is taken off."""
    from . import tax_rules as T
    r = T.get(db) if T.on(db) else {}; return r.get("tcsBps"), r.get("tdsBps")

def lock(db: Session, name: str) -> None: db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": f"shopmoney:{name}"})

def sold(db: Session, who, kind: str) -> bool:
    """May this person see and begin this payment to LoopVib now (owner, 17 Dec: nothing is shown until the admin switched it on)? who: the person or their id. The answer is money_pauses' alone."""
    from . import money_pauses as MP
    if not hasattr(MP, "shown"): return True
    return MP.shown(db, db.get(M.User, who) if isinstance(who, str) else who, kind)

def cash_ok(db: Session, who, what: str, amount: int = 0) -> bool:
    """Cash at the door (delivery) or to the driver, for a NEW order only. What was ordered with cash is finished as agreed."""
    from . import money_pauses as MP
    if not hasattr(MP, "cash"): return True
    return MP.cash(db, db.get(M.User, who) if isinstance(who, str) else who, what, amount)

def rules(db: Session) -> list[dict]:
    from .shop_base import fee_rules
    return fee_rules(db)

def zone_at(db: Session, lat, lng) -> dict:
    """{"zone": key} for a point inside a zone the admin drew, else {}. Read by every price, so a fee or an offer for a zone counts there."""
    from .zone_heat import zone_of
    z = zone_of(db, lat, lng) if db is not None else None; return {"zone": z} if z else {}

def where_of(s: S.ShopStore | None, uid: str, plan: str | None = None) -> dict:
    from sqlalchemy.orm import object_session
    w = {"person": uid} | ({"store": s.id, "state": s.state_code, "city": s.district, "pin": s.pin, "category": s.kind, "brand": s.brand_id, **zone_at(object_session(s), s.lat, s.lng)} if s else {}) | ({"plan": plan} if plan else {})
    return {k: v for k, v in w.items() if v}

def post(db: Session, kind: str, lines: list, idem: str, ref: str, memo: str = "", test: bool = False, by: str = "system") -> None:
    from . import journal
    journal.post(db, kind, lines, idem=idem, ref=ref, memo=memo, test_mode=test, by=by)

def our_gst(db: Session, kind: str = "shop_fee") -> int:
    """The rate finance set for this kind (GST & invoices, Tax rules), else the one GST rate."""
    from . import gst, tax_rules
    if not gst.on(db): return 0
    return tax_rules.rate_for(db, kind) or 0


# ---------------------------------------------------------------- wallets
def wallet(db: Session, uid: str, side: str) -> list[dict]:
    return [{"id": x.id, "kind": x.kind, "amount": x.amount, "key": x.key.split(":", 1)[1], "why": x.why, "by": x.by, "ref": x.ref, "at": x.at} for x in db.scalars(select(W).where(W.owner_id == uid, W.side == side).order_by(W.at, W.id))]

def put(db: Session, uid: str, side: str, kind: str, amount: int, key: str, why: str = "", by: str = "system", ref: str | None = None) -> bool:
    """One line in the wallet, under its lock. False: that key was there already. The caller books it in the journal and commits."""
    if side not in SIDES: raise HTTPException(422, "Whose wallet?")
    lock(db, f"{side}:{uid}"); ls = wallet(db, uid, side); now = max(M.now_ms(), ls[-1]["at"] + 1 if ls else 0)
    n, new = MO.put(ls, kind, amount, key, now, why=why, by=by, ref=ref)
    if new: db.add(W(owner_id=uid, side=side, kind=n["kind"], amount=n["amount"], key=f"{side}:{key}", why=n["why"], by=by, ref=ref, at=now)); db.flush()
    return new

def wallet_test(db: Session, uid: str, side: str) -> bool:
    ts = list(db.scalars(select(M.Order.test_mode).where(M.Order.id.in_(select(W.ref).where(W.owner_id == uid, W.side == side, W.kind == "add", W.key.startswith(f"{side}:order:")))))); return bool(ts) and all(ts)

def to_send_back(db: Session, uid: str, side: str, but: str | None = None) -> int:
    """What still has to go back of a closed wallet: the rest at closing, less what staff wrote down as sent, less top-ups that went (or are going) back through the payment company since, plus those that were counted before and failed. but: a refund being asked now."""
    from .journal import JournalEntry as E, JournalLine as L
    from .models_recon import Refund as RF
    ls = wallet(db, uid, side)
    if not ls or ls[-1]["kind"] != "leave" or db.scalar(select(E.id).where(E.idem == "shopleave:" + ls[-1]["id"])): return 0
    keys = {x["key"] for x in ls}; ids = [x["ref"] for x in ls if x["kind"] == "add" and x["key"].startswith("order:")]; n = -ls[-1]["amount"]; rs = {r.id: r for r in db.scalars(select(RF).where(RF.order_id.in_(ids)).execution_options(populate_existing=True))}
    for r in rs.values():
        counted = f"returned:{r.id}" in keys
        if r.id == but: continue
        if not counted and r.status != "failed": n -= r.amount
        if counted and r.status == "failed" and f"again:{r.id}" not in keys: n += r.amount
    for idem, a in db.execute(select(E.idem, L.amount).join(L, L.entry_id == E.id).where(E.memo.in_([f"back of {i}" for i in ids]), L.account == "shop_wallet")):      # a dispute that was lost has no refund row
        rid = idem.split(":", 1)[1]; n -= 0 if rid in rs or f"returned:{rid}" in keys else a
    return max(0, n)

def take(db: Session, uid: str, side: str, kind: str, amount: int, tax: int, key: str, why: str, by: str = "system", ref: str | None = None) -> bool:
    """A plan or a fee paid from the wallet: now it is earned. A wallet filled with test payments only stays a test in the books."""
    new = put(db, uid, side, kind, amount, key, why, by, ref)
    if new: post(db, "shop_fee", [("shop_wallet", uid, amount), ("revenue_commission", None, tax - amount), ("tax_payable", None, -tax)], f"shopwal:{side}:{uid}:{key}", ref or uid, why, wallet_test(db, uid, side), by)
    return new

def give_back(db: Session, uid: str, side: str, line_key: str, amount: int, key: str, why: str, by: str) -> bool:
    """A wrong fee, or an appeal that was right. The GST inside goes back with it."""
    src = next((x for x in wallet(db, uid, side) if x["key"] == line_key), None); new = put(db, uid, side, "give_back", amount, key, why, by, line_key)
    if new:
        from .journal import JournalEntry as E, JournalLine as L
        first = f"shopwal:{side}:{uid}:{line_key}"; test = bool(db.scalar(select(E.test_mode).where(E.idem == first))); tax = -int(db.scalar(select(func.coalesce(func.sum(L.amount), 0)).join(E, E.id == L.entry_id).where(E.idem == first, L.account == "tax_payable")) or 0); t = MO.half_up(tax * amount, -src["amount"])
        post(db, "shop_fee_back", [("shop_wallet", uid, -amount), ("revenue_commission", None, amount - t), ("tax_payable", None, t)], f"shopwal:{side}:{uid}:{key}", uid, why, test, by)
    return new

def penalise(db: Session, uid: str, side: str, case: dict) -> bool:
    """case: as shop_money.may_penalise reads it. Taken only after two warnings, proof, an answer or 7 days, and a person's decision. Back after an objection: give_back(…, f"penalty:{id}", …)."""
    if no := MO.may_penalise(case, M.now_ms()): raise HTTPException(409, no)
    return take(db, uid, side, "penalty", case["amount"], 0, f"penalty:{case['id']}", case.get("why", ""), case["decidedBy"], case["id"])

def open_jobs(db: Session, uid: str, side: str) -> int:
    if side == "store": return int(db.scalar(select(func.count()).select_from(P).where(P.seller_id == uid, P.state.not_in(S.OVER))) or 0)
    from .models_shop_drivers import LIVE, ShopJob as J
    from .models_lift import HOLDS, LiftOrder as LO
    return int(db.scalar(select(func.count()).select_from(J).where(J.driver_id == uid, J.state.in_(LIVE))) or 0) + int(db.scalar(select(func.count()).select_from(LO).where(LO.driver_id == uid, LO.state.in_(HOLDS))) or 0)

def leave(db: Session, uid: str, side: str, by: str) -> int:
    """Closes the wallet; what is left goes back. Staff send it and write down the reference (desk "wallets")."""
    lock(db, f"{side}:{uid}"); ls = wallet(db, uid, side); n, new = MO.leave(ls, M.now_ms(), open_jobs(db, uid, side), by)
    if new: put(db, uid, side, "leave", -n["amount"], "leave", n["why"], by)
    return -n["amount"] if n else 0

def closing(db: Session, uid: str) -> None:
    """The account is being deleted: money that is left is noted for staff to send back, whatever else is still open."""
    for side in SIDES:
        ls = wallet(db, uid, side)
        if ls and ls[-1]["kind"] != "leave" and (n := MO.left(ls)) > 0: put(db, uid, side, "leave", n, "leave", "The account was deleted: the rest goes back")


# ---------------------------------------------------------------- may this store or driver go online?
def _good(db: Session, uid: str, side: str, store_id: str | None) -> str | None:
    v, Side_ = settings(db), side.capitalize()
    if (n := MO.left(wallet(db, uid, side))) < 0 and v["stopOwing"]: return f"Pay the ₹{PA.rupees(-n)} that is still owed first"
    if store_id and store_id in own(db): return None      # a store of our own pays itself nothing
    if v[f"needPlan{Side_}"] and sold(db, uid, "shop_fee") and not plan_now(db, uid, side, store_id): return "Choose a plan first"
    if v[f"needWallet{Side_}"] and SA.live(db, "shopWallet") and sold(db, uid, "shop_wallet"):
        m = MO.may_open(wallet(db, uid, side), True, v[f"smallest{Side_}"])
        if not m["ok"]: return f"Add ₹{PA.rupees(m['add'])} to your wallet first"
    return None
def may_work(db: Session, uid: str) -> str | None:
    """For shop_drivers.MAY_WORK. A running job is always finished."""
    return _good(db, uid, "driver", None)
def may_sell(db: Session, s: S.ShopStore) -> str | None: return _good(db, s.owner_id, "store", s.id)


# ---------------------------------------------------------------- plans and opening amounts
PAID = "shop_paid"      # KV, key = the plan use: {lines, total, tax, how, back?}. No name in it
NOW = ("trial", "live", "grace")

def plan_now(db: Session, uid: str, side: str, store_id: str | None) -> U | None:
    q = select(U).join(PL, PL.id == U.plan_id).where(U.owner_id == uid, PL.side == side, U.state.in_(NOW))
    return db.scalar((q.where(U.store_id == store_id) if store_id else q).order_by(U.until_at.desc()).limit(1))

def cost(db: Session, uid: str, pl: PL, s: S.ShopStore | None) -> dict:
    """What taking this plan costs now, each line with its GST: opening amounts the first time, the plan, and the late fee after a gap."""
    now = M.now_ms(); rs = rules(db); w = {**where_of(s, uid, pl.id), "side": pl.side}; had = db.scalar(select(U).join(PL, PL.id == U.plan_id).where(U.owner_id == uid, PL.side == pl.side, *([U.store_id == s.id] if s else []), U.state != "waiting").order_by(U.until_at.desc()).limit(1))
    back = bool(had and ((db.get(M.KV, (PAID, had.id)) or M.KV(value={})).value or {}).get("back"))      # they said no and gave it back: opening counts again
    want = ("first", "checking", "opening") if not had or back else ("late_renewal",) if had.state == "ended" else ()
    lines = [l for k in want if (l := MO.line(rs, k, w, now))]; own = MO.line(rs, "plan", w, now, base=pl.price or 0)
    if not own: bps = our_gst(db); own = {"kind": "plan", "gross": pl.price or 0, "tax": MO.tax_in(pl.price or 0, bps), "bps": bps, "rule": None, **({"notSet": True} if pl.price is None else {})}
    lines.append(own); opening = [l for l in lines if l["kind"] in ("first", "checking", "opening")]
    return {"lines": lines, "total": sum(l["gross"] for l in lines), "tax": sum(l["tax"] for l in lines), "notSet": [l["kind"] for l in lines if l.get("notSet")], "backIfNo": sum(l["gross"] for l in lines) if opening else 0}

def trial_left(db: Session, uid: str, pl: PL) -> int:
    """One free trial for each side, ever."""
    if not pl.trial_days: return 0
    return 0 if db.scalar(select(U.id).join(PL, PL.id == U.plan_id).where(U.owner_id == uid, PL.side == pl.side, U.state != "waiting").limit(1)) else pl.trial_days

def _start(db: Session, use: U, pl: PL) -> None:
    """Paid: it runs from now, or from the end of the plan that runs already."""
    now = M.now_ms(); cur = plan_now(db, use.owner_id, pl.side, use.store_id); use.from_at = max(now, cur.until_at) if cur and cur.id != use.id else now
    use.until_at = use.from_at + pl.days * DAY; use.state = "live"
    db.add(M.Notice(user_id=use.owner_id, kind="account", title="Your plan is ready", body=f"{pl.name}, until {PA.day_of(use.until_at)}", route="ShopPlans", params={"side": pl.side})); db.flush()

def use_json(u: U | None, pl: PL | None) -> dict | None: return {"id": u.id, "planId": u.plan_id, "name": pl.name if pl else "", "state": u.state, "from": u.from_at, "until": u.until_at, "storeId": u.store_id} if u else None

def _side(db: Session, u: M.User, side: str, store_id: str | None) -> S.ShopStore | None:
    if side == "driver": return None
    from .shop_base import store_of
    if not store_id: raise HTTPException(422, "Which store?")
    s = store_of(db, u, store_id, "owner")
    return s

@router.get("/shop/plans")
def plans(side: Side, storeId: str | None = Query(None, max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .shop_plan_limits import told
    s = _side(db, u, side, storeId); cur = plan_now(db, u.id, side, s.id if s else None); SA.need(db, u, "shopDrivers" if side == "driver" else SA.MASTER) if not cur else None
    out = [{"id": p.id, "name": p.name, "days": p.days, "price": p.price, "what": p.what or {}, "limits": told(db, p.what or {}) if side == "store" else [], "trialDays": trial_left(db, u.id, p), "cost": cost(db, u.id, p, s)} for p in db.scalars(select(PL).where(PL.side == side, PL.active.is_(True)).order_by(PL.pos, PL.id))]
    return {"items": out, "now": use_json(cur, db.get(PL, cur.plan_id) if cur else None), "wallet": MO.left(wallet(db, u.id, side)), "mayOpen": _good(db, u.id, side, s.id if s else None)}

class TakeIn(BaseModel): key: str = Field(min_length=8, max_length=60); storeId: str | None = Field(None, max_length=40); pay: Literal["online", "wallet"] = "online"; total: int | None = Field(None, ge=0)

@router.post("/shop/plans/{pid}/take")
def take_plan(pid: str, b: TakeIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    pl = db.get(PL, pid)
    if not pl or not pl.active: raise HTTPException(404, "Not found")
    SA.need(db, u, "shopDrivers" if pl.side == "driver" else SA.MASTER); s = _side(db, u, pl.side, b.storeId)
    from .adult import need_adult; need_adult(u, "Plans are for people aged 18 or over")
    lock(db, f"plan:{u.id}"); old = db.scalar(select(U).where(U.owner_id == u.id, U.key == b.key))
    if old and old.state != "waiting": return {"use": use_json(old, pl), "payUrl": None}
    if old and old.plan_id != pl.id: raise HTTPException(409, "This was already used for something else")
    now = M.now_ms(); free = trial_left(db, u.id, pl)
    use = old or U(owner_id=u.id, store_id=s.id if s else None, plan_id=pl.id, state="waiting", from_at=now, until_at=now, key=b.key)
    if free:
        use.state, use.until_at = "trial", now + free * DAY; db.add(use); db.flush(); kv_put(db, PAID, use.id, {"lines": [], "total": 0, "tax": 0, "how": "trial"}); audit(db, u.handle, "shop.plan", f"{use.id} trial {pl.id}"); db.commit()
        return {"use": use_json(use, pl), "payUrl": None}
    c = cost(db, u.id, pl, s)
    if "plan" in c["notSet"]: raise HTTPException(409, "This plan has no price yet")
    if b.total is not None and b.total != c["total"]: raise HTTPException(409, "The price changed. Look at it again before you pay")
    if c["total"] and not sold(db, u, "shop_fee"): raise HTTPException(409, "This payment isn't open now. Nothing was charged")      # from the wallet too: a renewal is a new payment
    db.add(use); db.flush(); kv_put(db, PAID, use.id, {**c, "how": b.pay})
    if c["total"] == 0: _start(db, use, pl); db.commit(); return {"use": use_json(use, pl), "payUrl": None}
    if b.pay == "wallet":
        SA.need(db, u, "shopWallet")
        if MO.left(wallet(db, u.id, pl.side)) < c["total"]: raise HTTPException(409, "Not enough in the wallet")
        for l in c["lines"]:
            if l["gross"]: take(db, u.id, pl.side, "plan" if l["kind"] == "plan" else "late_renewal" if l["kind"] == "late_renewal" else "fee", l["gross"], l["tax"], f"{use.id}:{l['kind']}", PA.FEES[l["kind"]], ref=use.id)
        _start(db, use, pl); audit(db, u.handle, "shop.plan", f"{use.id} {pl.id} {c['total']} from the wallet"); db.commit(); return {"use": use_json(use, pl), "payUrl": None}
    from .routes_money import create_order
    r = create_order(db, u, kind="shop_fee", ref_id=use.id, creator_id=None, amount=c["total"], currency="INR", provider=None, description=f"LoopVib shop: {pl.name}", on_created=lambda o: setattr(use, "pay_order_id", o.id))
    return {"use": use_json(use, pl), "payUrl": r["payUrl"], "orderId": r["orderId"], "testMode": r["testMode"]}

def _paid(db: Session, uid: str, side: str, store_id: str | None) -> list[tuple]:
    """This store's or driver's plans, the newest first, each with what was paid for it. Kept for this change."""
    return [(x, kv_lock(db, PAID, x.id)) for x in db.scalars(select(U).join(PL, PL.id == U.plan_id).where(U.owner_id == uid, PL.side == side, *([U.store_id == store_id] if store_id else []), U.state.in_(("trial", "live", "grace", "ended"))).order_by(U.from_at.desc()).with_for_update(of=U))]

def opened(db: Session, uid: str, side: str, store_id: str | None) -> None:
    """Staff said yes: the opening is used. A later no, after a new address for example, gives nothing back."""
    for _, r in _paid(db, uid, side, store_id):
        if not (r.value or {}).get("opened"): r.value = {**(r.value or {}), "opened": M.now_ms()}

def _back(db: Session, uid: str, side: str, store_id: str | None, by: str, why: str) -> tuple[int, int]:
    """(goes back, of it to be sent by hand). By hand: it was paid from a wallet that is closed now, and a closed wallet takes nothing."""
    rows = _paid(db, uid, side, store_id); total = hand = 0; ls = wallet(db, uid, side); shut = bool(ls and ls[-1]["kind"] == "leave")
    if any((r.value or {}).get("opened") for _, r in rows): return 0, 0
    for use, r in rows:      # a plan that was renewed while we were still looking could never be used either
        v = dict(r.value or {})
        if not v.get("lines") or v.get("back") or not v.get("total"): continue
        use.state = "stopped"; n = v["total"]
        if v["how"] != "wallet":
            from .models_recon import Refund
            n = db.get(Refund, rid).amount if (rid := start_refund(db, use.pay_order_id, n, why)) else 0      # 0: staff sent it back already
        elif shut: hand += n; audit(db, "system:shop", "shop.opening.byhand", f"{use.id} {side} {n}")
        else:
            for l in v["lines"]:
                if l["gross"]: give_back(db, uid, side, f"{use.id}:{l['kind']}", l["gross"], f"back:{use.id}:{l['kind']}", why, by)
            db.add(M.Notice(user_id=uid, kind="account", title="Your money is back", body=f"₹{PA.rupees(n)} is in your wallet again", route="ShopPlans", params={"side": side}))
        total += n; r.value = {**v, "back": v["total"], "backAt": M.now_ms(), "why": why[:300], **({"byHand": True} if v["how"] == "wallet" and shut else {})}
    db.flush(); return total, hand

def opening_back(db: Session, uid: str, side: str, store_id: str | None, by: str, why: str) -> int:
    """Staff said no to the store or driver before it ever opened: the whole sum goes back, plan and opening amounts. Safe to call twice. Returns what goes back."""
    return _back(db, uid, side, store_id, by, why)[0]

def _answer(db: Session, uid: str, side: str, store_id: str | None, yes: bool | None, why: str) -> str:
    """The staff's yes or no about the opening. Returns what they should know about the money, or nothing."""
    if yes: opened(db, uid, side, store_id)
    if yes is not False: return ""
    n, hand = _back(db, uid, side, store_id, "staff", why or "Not accepted")
    return (f"₹{PA.rupees(n)} goes back to them" + (f". Their wallet is closed: send ₹{PA.rupees(hand)} by hand" if hand else "")) if n else ""
def on_store(db: Session, s: S.ShopStore, action: str) -> str:
    """For shop_desks.ON_STORE: the plans page says "If we say no, it comes back to you"."""
    return _answer(db, s.owner_id, "store", s.id, {"yes": True, "no": False}.get(action), s.reason)
def on_driver(db: Session, d, action: str) -> str:
    """For shop_drivers.ON_DRIVER."""
    return _answer(db, d.user_id, "driver", None, {"open": True, "refuse": False}.get(action), d.reason)


# ---------------------------------------------------------------- the wallet's addresses
WORDS = {"add": "Money added", "give_back": "Given back", "plan": "Plan", "fee": "Fee", "self_delivery": "Own delivery", "penalty": "Penalty", "late_renewal": "Late renewal", "paper_fee": "Checking a paper again", "leave": "Closed: the rest goes back", "returned": "Sent back to you"}

@router.get("/shop/wallet")
def my_wallet(side: Side, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    ls = wallet(db, u.id, side); v = settings(db); k = side.capitalize()
    if not ls: SA.need(db, u, "shopWallet")      # money in it: always shown
    return {"left": MO.left(ls), "closed": bool(ls and ls[-1]["kind"] == "leave"), "canAdd": SA.on(db, u, "shopWallet"), "smallest": v[f"smallest{k}"], "needed": v[f"needWallet{k}"],
            "lines": [{"id": x["id"], "what": WORDS.get(x["kind"], x["kind"]), "why": x["why"], "amount": x["amount"], "at": x["at"]} for x in reversed(ls[-200:])]}

class AddIn(BaseModel): side: Side; amount: int = Field(ge=100, le=10_000_000); key: str = Field(min_length=8, max_length=60)

@router.post("/shop/wallet/add")
def add(b: AddIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    SA.need(db, u, "shopWallet"); from .adult import need_adult; need_adult(u, "The wallet is for people aged 18 or over")
    if (ls := wallet(db, u.id, b.side)) and ls[-1]["kind"] == "leave": raise HTTPException(409, "This wallet is closed")
    from .routes_money import create_order
    r = create_order(db, u, kind="shop_wallet", ref_id=u.id, creator_id=None, amount=b.amount, currency="INR", provider=None, description="LoopVib shop wallet", note=f"{b.side}:{b.key}")
    return {"payUrl": r["payUrl"], "orderId": r["orderId"], "testMode": r["testMode"]}

class LeaveIn(BaseModel): side: Side

@router.post("/shop/wallet/leave")
def close_wallet(b: LeaveIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    n = leave(db, u.id, b.side, u.id); audit(db, u.handle, "shop.wallet.leave", f"{b.side} {n}"); db.commit(); return {"goesBack": n}


# ---------------------------------------------------------------- the payment came (routes_money.mark_paid), or went back (ledger.record_refund)
def pay_order(db: Session, u: M.User, o: O) -> dict:
    """shop_orders.PAY: the payment page of a buyer's order."""
    from .routes_money import create_order
    r = create_order(db, u, kind="shop_order", ref_id=o.id, creator_id=None, amount=o.total, currency="INR", provider=None, description=f"LoopVib shop {o.number}", on_created=lambda x: setattr(o, "pay_order_id", x.id))
    return {"payUrl": r["payUrl"], "orderId": r["orderId"], "testMode": r["testMode"]}

def online(db: Session) -> bool:
    """Is any payment company ready? (Locally and on the test server: the sandbox page.)"""
    from . import sandbox
    from .providers.adapters import ADAPTERS
    from .routes_money import usable
    from .pay_direct import can
    return can(db, None, "shop_order") or sandbox.enabled() or any(usable(db, p) for p in ADAPTERS)

def on_paid(db: Session, o: M.Order) -> bool:
    """True: booked here, this money isn't ours (yet). Called once for each order, under its lock."""
    from .journal import till
    if o.kind == "shop_wallet":
        side, key = (o.note or "store:").split(":", 1)
        if side == "gift":
            from .shop_gift import on_paid as _gift; _gift(db, o, key); return True
        post(db, "shop_wallet", [(till(o), None, o.amount), ("shop_wallet", o.user_id, -o.amount)], f"shopadd:{o.id}", o.id, "money added to a shop wallet", o.test_mode)
        try: put(db, o.user_id, side, "add", o.amount, f"order:{o.id}", "Test payment" if o.test_mode else "", ref=o.id)
        except HTTPException: start_refund(db, o.id, o.amount, "The wallet was closed before this payment came")
        return True
    if o.kind == "shop_order":
        from . import shop_orders as SO
        post(db, "shop_order", [(till(o), None, o.amount), (HELD, None, -o.amount)], f"shoporder:{o.id}", o.id, "a shop order, held until it is delivered", o.test_mode)
        x = db.get(O, o.ref_id)
        if not x or (x.pay_order_id and x.pay_order_id != o.id and x.pay_state == "paid") or not SO.paid(db, o.ref_id, o.id): start_refund(db, o.id, o.amount, "Sold out while the payment was made")
        return True
    if o.kind == "lift_fee":
        from .lift_money import on_paid as _lift; return _lift(db, o)
    if o.kind == "shop_banner":
        from .shop_banner_money import on_paid as _banner; _banner(db, o); return False
    if o.kind == "shop_fee":
        if (o.note or "").startswith("cater:"):      # a caterer's registration fee or a booking's LoopVib fees (catering_money.py), not a plan
            from .catering_money import on_paid as _cater; _cater(db, o); return False
        use = db.get(U, o.ref_id, with_for_update=True, populate_existing=True); pl = db.get(PL, use.plan_id) if use else None
        if use and pl and use.state == "waiting": use.pay_order_id = o.id; _start(db, use, pl)
        else: start_refund(db, o.id, o.amount, "This plan was already paid")
    return False

def start_refund(db: Session, order_id: str | None, amount: int, why: str) -> str | None:
    """Asks for a refund on the refunds page; staff send it. Never more than is left of the order."""
    if order_id and order_id.startswith("gift:"):      # paid with a gift card: back to the gift balance at once
        from .shop_gift import back; return back(db, order_id, amount, why)
    from . import models_recon as RR
    from .pay_orders import locked
    from .routes_recon import LIVE, refunded_sum
    o = locked(db, order_id) if order_id else None; n = min(amount, o.amount - refunded_sum(db, o.id, LIVE)) if o and o.status == "paid" else 0
    if n <= 0: return None
    r = RR.Refund(order_id=o.id, amount=n, reason=f"Shop: {why}"[:200], requested_by="system:shop"); db.add(r); db.flush(); audit(db, "system:shop", "refund.request", f"{r.id} order {o.id} amount {n}"); from .pay_notices import tell; tell(db, o, "asked", key=f"{r.id}:asked"); return r.id

def wallet_refund(db: Session, o: M.Order | None, r, live: bool, ask: bool = False) -> None:
    """Staff send a top-up back: the money leaves the wallet when it is asked for, and returns when the refund fails. From a closed wallet only what staff have not sent yet."""
    if not o or o.kind != "shop_wallet" or o.status == "voided": return      # voided: that money never reached the wallet
    side = (o.note or "store:").split(":", 1)[0]; ls = wallet(db, o.user_id, side); mine = f"returned:{r.id}"
    if ask: lock(db, f"{side}:{o.user_id}"); ls = wallet(db, o.user_id, side)
    if ls and ls[-1]["kind"] == "leave":
        if ask and live and any(x["key"] == f"order:{o.id}" for x in ls) and (n := to_send_back(db, o.user_id, side, r.id)) < r.amount: raise HTTPException(409, f"This wallet was closed. Still to send back: ₹{PA.rupees(n)}. Look at the Wallets page first")
        return
    if live:
        if ask and MO.left(ls) < r.amount: raise HTTPException(409, f"Only what is left can be sent back: ₹{PA.rupees(max(0, MO.left(ls)))}")
        put(db, o.user_id, side, "returned", r.amount, mine, "Sent back to you", ref=r.id)
    elif any(x["key"] == mine for x in ls): put(db, o.user_id, side, "add", r.amount, f"again:{r.id}", "It could not be sent back", ref=r.id)

def returned(db: Session, o: M.Order, rid: str, amount: int) -> None:
    """The money did go back (a refund, or a dispute that was lost)."""
    from .journal import JournalEntry as E, JournalLine as L, till
    gone = -int(db.scalar(select(func.coalesce(func.sum(L.amount), 0)).join(E, E.id == L.entry_id).where(E.memo == f"back of {o.id}", E.idem != f"refund:{rid}", L.account == till(o))) or 0); n = max(0, min(amount, o.amount - gone))
    if n < amount:
        from .pay_orders import alert; alert(db, o, f"{amount - n} paise of {rid} went back beyond the order ({o.amount}); they are not in the books. Decide with the accountant")
    if not n: return
    post(db, "refund", [(till(o), None, -n), (("shop_wallet", o.user_id, n) if o.kind == "shop_wallet" else (HELD, None, n))], f"refund:{rid}", rid, f"back of {o.id}", o.test_mode)
    if o.kind == "shop_wallet":
        side = (o.note or "store:").split(":", 1)[0]; ls = wallet(db, o.user_id, side)
        if not (ls and ls[-1]["kind"] == "leave") and not any(x["key"] == f"returned:{rid}" for x in ls): put(db, o.user_id, side, "returned", n, f"returned:{rid}", "A dispute took it back", ref=rid)
    elif (x := db.get(O, o.ref_id)) and x.pay_order_id == o.id: x.pay_state = "back_all" if gone + n >= o.amount else "back_part"

def fee_returned(db: Session, o: M.Order) -> None:
    """All of a plan's payment went back: the plan ends now."""
    if o.kind == "lift_fee":
        from .lift_money import returned as _lift; return _lift(db, o)
    if o.kind == "shop_fee" and (o.note or "").startswith("cater:"):
        from .catering_money import money_gone; return money_gone(db, o)
    use = db.get(U, o.ref_id) if o.kind == "shop_fee" else None
    if use and use.pay_order_id == o.id and use.state in NOW: use.state = "stopped"


# ---------------------------------------------------------------- bills
BILL, BACK = "shop_bill", "shop_back"      # KV, key = the part. The buyer's name and address aren't in it: they are read from the order, and go when the buyer leaves
STORE_NO = "shop_bill_no"

def _number(db: Session, s: S.ShopStore, kind: str, at: int) -> str:
    """The store's own numbers, one after the other in a tax year."""
    from .gst_series import fmt, fy
    r = kv_lock(db, STORE_NO, f"{s.id}:{kind}:{fy(at)}", {"n": 0}); n = int((r.value or {}).get("n", 0)) + 1; r.value = {"n": n}; return fmt("B" if kind == "inv" else "C", fy(at), n, 5)

def _ours(db: Session) -> dict:
    from . import gst
    g = gst.seller_now(db); return {"name": g["legalName"], "address": g["address"] or "", "gstin": (g["gstin"] or None) if gst.on(db) else None, "state": g["stateCode"] or ""}

def _state2(code: str | None) -> str:
    from .gst import STATE_BY_NAME
    return STATE_BY_NAME.get(code or "", "")

def make_bills(db: Session, o: O, p: P) -> None:
    """Once, when the part is packed: the store's bill, and LoopVib's for its fee and for bringing it."""
    r = kv_lock(db, BILL, p.id); q = p.quote or {}
    if r.value or o.way != "loopvib" or not q.get("items"): return
    if k := db.get(M.KV, (BACK, p.id)): q = MO.after(q, (k.value or {}).get("refunds") or [])      # taken out or weighed lighter before it was packed: the bill says what is sold
    from . import buyer_gst, gst_series
    from .shop_base import gst_no
    s = db.get(S.ShopStore, p.store_id); now = M.now_ms(); t = test_mode(db, o); first = not db.scalar(select(P.id).where(P.order_id == o.id, P.id != p.id, P.bill_no.is_not(None)).limit(1))
    fee = _fee(o) if first else None; b = buyer_gst.of(db, o.buyer_id)
    sellers = {s.id: _ours(db) if s.id in own(db) else {"name": s.name, "address": ", ".join(x for x in (s.address, s.town, s.pin) if x), "gstin": gst_no(db, s) if q.get("gst") else None, "state": _state2(s.state_code)}, "loopvib": _ours(db)}
    part = {**q, "extra": [l for l in q["extra"]]}; whole = {"parts": [part], "buyerFee": {"kind": "buyer_fee", "gross": fee["amount"], "tax": fee.get("tax") or 0, "bps": fee.get("bps") or 0, **({"lines": [{"kind": c.get("kind") or "buyer_fee", "name": c["name"], "gross": c["amount"], "tax": c.get("tax") or 0, "bps": c.get("bps") or 0} for c in fee["lines"]]} if fee.get("lines") else {})} if fee else None}
    if not sellers["loopvib"]["gstin"]:      # no GST number of our own yet: our lines carry no GST
        whole["buyerFee"] = whole["buyerFee"] and {**whole["buyerFee"], "tax": 0, "bps": 0, "lines": [{**l, "tax": 0, "bps": 0} for l in whole["buyerFee"].get("lines") or []]}; part["extra"] = [l if l["kind"] in MO.HOME or q["selfDelivery"] else {**l, "tax": 0, "bps": 0} for l in q["extra"]]
    if not sellers[s.id]["gstin"]: part["items"] = [i if MO.by_us(i) else {**i, "tax": 0, "bps": 0} for i in q["items"]]; part["extra"] = [{**l, "tax": 0, "bps": 0} if (l["kind"] in MO.HOME or q["selfDelivery"]) and not MO.by_us(l) else l for l in part["extra"]]
    n = _number(db, s, "inv", now); numbers = {s.id: n if sellers[s.id]["gstin"] else None, "loopvib": gst_series.assign(db, f"shop:{p.id}", "inv", now, t)}
    papers = PA.bills(whole, o.number, now, sellers, {"gstin": (b or {}).get("gstin"), "state": _state2((o.place or {}).get("state"))}, numbers, t)
    for d in papers: d["storeNo"] = n if d["who"] == s.id else None
    r.value = {"papers": papers}; p.bill_no = n; db.flush()

def test_mode(db: Session, o: O) -> bool: x = db.get(M.Order, o.pay_order_id) if o.pay_order_id else None; return bool(x and x.test_mode)

def _till(db: Session, o: O) -> str:
    """Where this order's money is: with the payment company, or in our bank (paid to our own UPI ID)."""
    from .journal import till
    return till(db.get(M.Order, o.pay_order_id) if o.pay_order_id else None)

def papers(db: Session, p: P) -> list[dict]: r = db.get(M.KV, (BILL, p.id)); return (r.value or {}).get("papers", []) if r else []

def _buyer(db: Session, o: O, d: dict) -> dict:
    from .shop_base import unseal
    a = unseal(o.address); return {**d, "buyer": {**d["buyer"], "name": a.get("name") or "", "address": ", ".join(x for x in (a.get("text"), (o.place or {}).get("town"), (o.place or {}).get("pin")) if x)}}

def bill_json(db: Session, o: O, ps: list[P]) -> dict:
    ds = [d for p in ps for d in papers(db, p)]
    if not ds: raise HTTPException(404, "The bill comes when the order is packed")
    return {"order": o.number, "payWay": o.pay_way, "papers": [{"number": d["number"] or d.get("storeNo") or o.number, "title": d["title"], "soldBy": d["seller"]["name"], "gstin": d["seller"].get("gstin"), "at": d["at"], "order": o.number, "lines": [{"name": r["name"], "qty": r["qty"], "full": r["full"], "off": r["off"], "amount": r["gross"]} for r in d["rows"]], **({"offers": d["offers"]} if d.get("offers") else {}),
            "taxes": d["taxes"], "total": d["total"], "tax": d["tax"], "words": PA.words(d), "credit": d["kind"] == "credit", "test": d["test"]} for d in ds], "pdf": f"/shop/orders/{o.id}/bill?format=pdf"}

def _bill(db: Session, o: O, ps: list[P], fmt: str):
    if fmt == "json": return bill_json(db, o, ps)
    ds = [_buyer(db, o, d) for p in ps for d in papers(db, p)]
    if not ds: raise HTTPException(404, "The bill comes when the order is packed")
    from .paper_files import bill
    return bill(ds, fmt, o.number)

@router.get("/shop/orders/{oid}/bill")
def my_bill(oid: str, format: Literal["json", "pdf", "xlsx", "png"] = "json", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    o = db.get(O, oid)
    if not o or o.buyer_id != u.id: raise HTTPException(404, "Not found")
    return _bill(db, o, list(db.scalars(select(P).where(P.order_id == o.id).order_by(P.at, P.id))), format)

@router.get("/shop/stores/{sid}/orders/{pid}/bill")
def store_bill(sid: str, pid: str, format: Literal["json", "pdf", "xlsx", "png"] = "json", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The store's own bill of one order. LoopVib's bill to the buyer isn't part of it, and the buyer's address is only on it while the order runs."""
    from .shop_base import store_of
    store_of(db, u, sid, ("orders", "accounts")); p = db.get(P, pid)
    if not p or p.store_id != sid: raise HTTPException(404, "Not found")
    o = db.get(O, p.order_id); ds = [d for d in papers(db, p) if d["who"] == sid]
    if not ds: raise HTTPException(404, "The bill comes when the order is packed")
    if format != "json":
        from .paper_files import bill
        return bill([_buyer(db, o, d) if p.state not in S.OVER else d for d in ds], format, o.number)
    j = bill_json(db, o, [p]); return {**j, "papers": [x for x, d in zip(j["papers"], papers(db, p)) if d["who"] == sid], "pdf": f"/shop/stores/{sid}/orders/{pid}/bill?format=pdf"}


# ---------------------------------------------------------------- money to stores, and money back
def _cash(o: O, p: P) -> str: return "store" if o.pay_way == "seller_upi" else "gateway" if o.pay_way != "cash" else "store" if p.service == "collect" or (p.quote or {}).get("selfDelivery") or (p.quote or {}).get("cashTo") == "store" else "driver"

def _fee(o: O) -> dict | None:
    """What LoopVib takes from the buyer for this order: one line, or the sum of the fee and the convenience fee (lines)."""
    ls = [c for c in o.costs or [] if c["key"] == "fee" and c["amount"]]
    return None if not ls else ls[0] if len(ls) == 1 else {"key": "fee", "name": ls[0]["name"], "amount": sum(c["amount"] for c in ls), "tax": sum(c.get("tax") or 0 for c in ls), "bps": 0, "lines": ls}
def _fee_at(db: Session, o: O, p: P) -> int:
    """Cash: our fee is paid at the first door (shop_orders.store_total)."""
    f = _fee(o); return f["amount"] if f and db.scalar(select(P.id).where(P.order_id == o.id).order_by(P.at, P.id).limit(1)) == p.id else 0

def _booked(x: dict, q: dict, backs: list[dict], cash: str) -> dict:
    """The journal's lines of one delivered part. They add up to nothing, with and without money back. GST of the delivery: what stands on the bill, so nothing for the part that an offer made free."""
    ours = bool(q["offer"] and q["offer"]["by"] == "loopvib"); gone = sum(b["gross"] for b in backs); carry = x["forCarrying"]; pays = x.get("storePays") or 0; carry_tax = sum(l["tax"] for l in q.get("storePays") or []) + MO.half_up(sum(l["tax"] for l in q["extra"] if l["kind"] not in MO.HOME) * (carry - pays - q["freeDelivery"]), sum(l["gross"] for l in q["extra"] if l["kind"] not in MO.HOME) or 1) if carry else 0
    paid = q["total"] - gone; gift = x["gift"] + (q["freeDelivery"] if ours else 0)
    lines = {"offer_funding": gift, OWED_TO: -x["toStore"], "revenue_commission": -(x["fee"] - x["feeTax"] + carry - carry_tax), "tax_payable": -(x["feeTax"] + carry_tax + x["tcs"] + x["tds"] + x.get("gstByUs", 0))}
    if cash != "store": lines[HELD if cash == "gateway" else "receivable"] = paid
    return lines

def _our_gst(x: dict, q: dict) -> dict:
    """GST in this part that LoopVib pays itself: {food, delivery}. It is in _booked too; here it is told apart for its own line in the tax report."""
    carry = [l for l in q["extra"] if l["kind"] not in MO.HOME]; pays = x.get("storePays") or 0; n = 0
    if x["forCarrying"]: n = sum(l["tax"] for l in q.get("storePays") or [] if MO.by_us(l)) + MO.half_up(sum(l["tax"] for l in carry if MO.by_us(l)) * (x["forCarrying"] - pays - q["freeDelivery"]), sum(l["gross"] for l in carry) or 1)
    return {"food": x.get("gstByUs", 0), "delivery": n}

def _by_hand(backs: list[dict], cash: str) -> tuple[int, dict]:
    """Money back of a cash order that staff wrote down as paid: (what it changes for the store, the lines of the journal). The store had the cash and paid it back itself: nothing changes."""
    store, lines = 0, {}
    for b in backs:
        n, who = b["gross"], (b.get("paid") or {}).get("by")
        if not who or cash == "gateway": continue
        if cash == "driver" and who == "store": store += n; lines["receivable"] = lines.get("receivable", 0) + n      # from its own pocket: we owe it to the store
        elif cash == "driver": lines["receivable"] = lines.get("receivable", 0) + n; lines["bank"] = lines.get("bank", 0) - n
        elif who == "loopvib": store -= n; lines["bank"] = lines.get("bank", 0) - n      # the store has the buyer's cash and we paid it back
    return store, lines

def settle(db: Session, o: O, p: P) -> SE | None:
    """What the store gets for this part, worked out again from the order each time; the journal gets only the difference. Called when it is delivered and after money back."""
    q = p.quote or {}
    if o.way != "loopvib" or not q.get("items"): return None
    lock(db, f"settle:{p.id}"); v = settings(db); tcs, tds = tax_rates(db); cash = _cash(o, p); backs = (kv_lock(db, BACK, p.id).value or {}).get("refunds", [])
    x = MO.settle(q, cash_with=cash, refunds=backs, tcs_bps=tcs, tds_bps=tds); fee = _fee_at(db, o, p) if cash == "store" else 0      # the store took our fee with the cash
    row = db.scalar(select(SE).where(SE.part_id == p.id).with_for_update())
    old = (row.sums or {}) if row else {}; had = old.get("booked", {}); now_ = _booked(x, q, backs, cash); hand, more = _by_hand(backs, cash); now_[OWED_TO] -= hand; x = {**x, "tookCash": x["tookCash"] + fee, "toStore": x["toStore"] - fee + hand, "paidBack": hand}
    for k, n_ in more.items(): now_[k] = now_.get(k, 0) + n_
    n = old.get("times", 0) + 1; sent = old.get("sent", 0)
    diff = [(a, p.store_id if a == OWED_TO else None, now_.get(a, 0) - had.get(a, 0)) for a in {*now_, *had}]
    if sum(d for *_, d in diff): log.error("shop money of %s doesn't add up: %s", p.id, diff); raise HTTPException(500, "The sums of this order don't add up. Nothing was booked")
    own = _our_gst(x, q); was = old.get("ourGst") or {}; f, d_ = own["food"] - was.get("food", 0), own["delivery"] - was.get("delivery", 0)
    if f or d_:      # GST that LoopVib pays itself is its own entry in the books (gst.platform_pays)
        apart = {OWED_TO: f, "revenue_commission": d_, "tax_payable": -(f + d_)}; diff = [(a, w, n_ - apart.get(a, 0)) for a, w, n_ in diff]
        post(db, "shop_gst", [(a, p.store_id if a == OWED_TO else None, n_) for a, n_ in apart.items() if n_], f"shopgst:{p.id}:{n}", p.id, o.number, test_mode(db, o))
    if any(d for *_, d in diff): post(db, "shop_settle", diff, f"shopset:{p.id}:{n}", p.id, o.number, test_mode(db, o))
    comes = old.get("comes") or money_sending.next_day(money_sending.days_of(db, "store", p.store_id), M.now_ms() + settle_days(db, v, db.get(S.ShopStore, p.store_id)) * DAY)
    sums = {**x, "comes": comes, "booked": now_, "times": n, "sent": sent, "cashWith": cash, "till": _till(db, o), "test": test_mode(db, o), **({"ourGst": own} if any(own.values()) or was else {})}; left = x["toStore"] - sent
    if row: row.sums, row.amount, row.state = sums, left, row.state if row.state == "held" else "paid" if sent and not left else "ready" if sent else row.state
    else: row = SE(part_id=p.id, store_id=p.store_id, sums=sums, amount=left, state="waiting"); db.add(row)
    db.flush(); return row

HIGH = ("gold", "platinum", "diamond")
def settle_days(db: Session, v: dict, s: S.ShopStore) -> int:
    """The nearest rule counts: the list on the plans page, a value for one store, plan, kind or place (Times and limits), the first month, a Gold plan, and then the days for everyone."""
    from .shop_times import near
    own = read_days(v["settleFor"]); cur = plan_now(db, s.owner_id, "store", s.id) if any(k.startswith("plan:") for k in own) else None
    n = next((own[k] for k in (f"store:{s.id}", f"plan:{cur.plan_id}" if cur else "", f"kind:{s.kind}") if k in own), None) if own else None
    if n is None: n = near(db, "storeDays", s)
    if n is None and M.now_ms() < (s.decided_at or s.at or 0) + 30 * DAY: n = v["newDays"]
    if n is None and v["goldDays"] is not None and (cur := cur or plan_now(db, s.owner_id, "store", s.id)) and str((db.get(PL, cur.plan_id).what or {}).get("level") or "").strip().lower() in HIGH: n = v["goldDays"]
    return n if n is not None else v["settleDays"] or 0

def read_days(text_: str | None) -> dict[str, int]:
    out = {}
    for x in (y.strip() for y in (text_ or "").split(",") if y.strip()):
        k, _, n = x.partition("="); k, n = k.strip(), n.strip()
        if k.partition(":")[0] not in ("store", "plan", "kind") or not k.partition(":")[2] or not n.isascii() or not n.isdigit() or int(n) > 90: raise HTTPException(422, f"{x[:40]}: write it like kind:food=1, up to 90 days")
        out[k] = int(n)
    return out

def chargeback_lost(db: Session, o_pay: M.Order, amount: int, did: str) -> str:
    """A lost chargeback on a shop order (disputes.resolve), by the admin's rule lostChargeback. hand: nothing here, finance books it (as before).
    store: the parts are given back as money the bank already took, so the store's share goes down. loopvib: the store keeps its share; LoopVib books the loss."""
    how = settings(db).get("lostChargeback") or "hand"; o = db.scalar(select(O).where(O.pay_order_id == o_pay.id))
    if how == "hand" or not o: return "hand"
    if how == "store":
        for p in db.scalars(select(P).where(P.order_id == o.id, P.state.not_in(("refused", "cancelled")))):
            if (p.quote or {}).get("items"): money_back(db, p.id, None, "The buyer's bank took the payment back (chargeback lost)", f"chargeback:{did}"[:120], "disputes", extras=True, bank_took=True)
        return "store"
    post(db, "shop_chargeback", [("adjustments_expense", None, amount), (_till(db, o), None, -amount)], f"shopcb:{did}"[:120], o.id, o.number, test_mode(db, o)); return "loopvib"

def complaint(): return select(S.ShopProblem.part_id).where(S.ShopProblem.state.in_(("open", "staff")))

def ready_rows(db: Session, store_id: str, hold: bool = False) -> list[SE]:
    """The orders whose money can go out now. The desk, the question to a second person and send() all read this one list."""
    from .disputes import open_orders      # a chargeback on the buyer's payment holds that order's money too, until it is won or lost (owner 19 Dec, one order path)
    held = open_orders(db); q = select(SE).where(SE.store_id == store_id, SE.state == "ready", SE.part_id.not_in(complaint()), *([SE.part_id.not_in(select(P.id).join(O, O.id == P.order_id).where(O.pay_order_id.in_(held)))] if held else [])).order_by(SE.id); return list(db.scalars(q.with_for_update().execution_options(populate_existing=True) if hold else q))

def too_small(db: Session, n: int) -> str | None:
    least = settings(db)["least"]; return f"₹{PA.rupees(n)} is less than the smallest amount to send (₹{PA.rupees(least)}). It waits for the next orders" if least and 0 < n < least else None

def told(db: Session, r: S.ShopProblem) -> dict:
    """What both sides read after a yes or no: who decided, and how the money goes back. by hand: it was paid in cash, so the store gives it back itself."""
    x = next((x for x in ((db.get(M.KV, (BACK, r.part_id)) or M.KV(value={})).value or {}).get("refunds", []) if x["key"] == f"problem:{r.id}"), None) if r.state == "agreed" and r.want == "money" else None
    return {"want": r.want, "byStaff": r.state in ("agreed", "refused") and any(l.startswith("LoopVib: ") for l in (r.answer or "").splitlines()), "back": {"amount": x["gross"] + x.get("buyerFee", 0) - x.get("kept", 0), "byHand": x["state"] != "asked"} if x else None}

SA.PARTS.setdefault("shopRefundSteps", ("Refund steps", "A buyer sees money going back step by step: asked, on the way, refunded, each with its day.", "Extras"))
BASE["features"].setdefault("shopRefundSteps", False); META.setdefault("shopRefundSteps", ("core", "vibeloop8", "normal", [SA.MASTER]))

def refund_steps(db: Session, part_id: str) -> list[dict]:
    """shopRefundSteps (OFF): each money back of this part as it stands. asked: the store or staff said yes; sent: the refund went to the bank; done: it reached the bank; failed: it was not sent.
    A day the server doesn't know stays empty. Cash: the store gives it back by hand, so there are no bank steps."""
    from . import models_recon as RR
    xs = [x for x in ((db.get(M.KV, (BACK, part_id)) or M.KV(value={})).value or {}).get("refunds", []) if x.get("state") in ("asked", "by hand")]
    rs = {r.id: r for r in db.scalars(select(RR.Refund).where(RR.Refund.id.in_([x["refundId"] for x in xs if x.get("refundId")] or [""])))}
    sent: dict[str, int] = {}
    if live := [i for i, r in rs.items() if r.status in ("processing", "processed")]:
        from sqlalchemy import or_
        a, z = min(rs[i].at for i in live), max(rs[i].processed_at or M.now_ms() for i in live)      # only the days of these refunds: the audit log is long
        for d, at in db.execute(select(M.Audit.detail, M.Audit.at).where(M.Audit.at.between(a, z + 60_000), M.Audit.action.in_(("refund.sending", "refund.sent")), or_(*[M.Audit.detail.startswith(f"{i} ", autoescape=True) for i in live])).order_by(M.Audit.at)): sent.setdefault(d.split(" ", 1)[0], at)
    out = []
    for x in xs:
        r = rs.get(x.get("refundId") or ""); st = r.status if r else None; hand = x.get("state") == "by hand"
        out.append({"amount": int(x.get("gross") or 0) + int(x.get("buyerFee") or 0) - int(x.get("kept") or 0), "asked": x.get("at"), "byHand": hand,
                    "sent": (sent.get(r.id) or (r.processed_at if st == "processed" else None)) if r and st in ("processing", "processed") else None,
                    "done": r.processed_at if st == "processed" else None, "stopped": st in ("failed", "rejected"), "stoppedAt": r.processed_at if st in ("failed", "rejected") else None})
    return out

def on_problem(db: Session, o: O, p: P, r: S.ShopProblem) -> None:
    """routes_shop_store.ON_PROBLEM: the store (or our staff) said yes, and the buyer wanted the money."""
    if r.state != "agreed" or r.want != "money" or o.way != "loopvib": return
    it = next((i for i in (p.quote or {}).get("items", []) if i.get("line") == r.line_id), None) if r.line_id else None; done = ((db.get(M.KV, (BACK, p.id)) or M.KV(value={})).value or {}).get("done", {})
    if r.line_id and not it: raise HTTPException(409, "That product can't be found in the bill. Ask our staff")
    if it and it["qty"] <= done.get(it["id"], 0): return
    money_back(db, p.id, {it["id"]: it["qty"] - done.get(it["id"], 0)} if it else None, {"damaged": "It came damaged", "wrong": "The wrong product came", "missing": "It didn't come", "spoilt": "It was spoilt"}.get(r.what, "The store agreed"), f"problem:{r.id}", "store", extras=it is None or len(p.quote["items"]) == 1)

def money_back(db: Session, part_id: str, back: dict[str, int] | None, why: str, key: str, by: str, extras: bool = False, bank_took: bool = False, person_left: bool = False, weighed: tuple[str, int, int] | None = None) -> dict:
    """For a problem, a refusal or a cancelled part. back: {product id of the quote: pieces}, None = all that is left. extras: packing and delivery too (never came, or our or the store's fault).
    Writes the credit notes, asks for the refund when it was paid in LoopVib, and lowers what the store gets. The same key again gives the same answer. person_left: the buyer cancelled it, so the rule kept on the order says what stays (cancel_rules.py). weighed: (product id of the quote, grams, grams ordered), a loose product that was lighter. The caller commits."""
    p = db.scalar(select(P).where(P.id == part_id).with_for_update()); o = db.get(O, p.order_id) if p else None
    if not p or not (p.quote or {}).get("items"): raise HTTPException(404, "Not found")
    r = kv_lock(db, BACK, p.id); v = r.value or {}; done, refunds = dict(v.get("done") or {}), list(v.get("refunds") or [])
    if old := next((x for x in refunds if x["key"] == key), None): return old
    q = p.quote; every = back is None; back = {i["id"]: i["qty"] - done.get(i["id"], 0) for i in q["items"] if i["qty"] > done.get(i["id"], 0)} if every else back
    extras = extras and not any(x["extra"] for x in refunds)
    if not back and not extras and not weighed: raise HTTPException(409, "All of it went back already")
    x = MO.lighter(q, *weighed, refunds) if weighed else MO.refund(q, back, done, extras, refunds); order_paid = o.pay_state in ("paid", "back_part"); fee = 0
    if every and p.state != "delivered" and not db.scalar(select(P.id).where(P.order_id == o.id, P.id != p.id, P.state.not_in(("refused", "cancelled"))).limit(1)): fee = sum(c["amount"] for c in o.costs or [] if c["key"] == "fee")      # nothing of the order is left: our fee goes back too
    now = M.now_ms(); s = db.get(S.ShopStore, p.store_id); x = {**x, "store": p.store_id, "key": key, "why": why[:300], "at": now, "by": by, "buyerFee": fee, "state": "taken by the bank" if bank_took else "asked" if order_paid else "by hand" if p.state == "delivered" else "nothing was paid"}
    b = db.get(M.KV, (BILL, p.id), with_for_update=True, populate_existing=True)
    if b and b.value:
        from . import gst_series
        ds = list(b.value["papers"])
        for d in [d for d in ds if d["kind"] == "bill"]:
            no = None
            if d["number"]: no = _number(db, s, "cn", now) if d["who"] == p.store_id else gst_series.assign(db, f"shopback:{p.id}:{len(refunds)}", "cn", now, d["test"])
            c = PA.credit_note(d, {**x, "extra": x["extra"] + ([{"kind": c.get("kind") or "buyer_fee", "gross": c["amount"], "tax": c.get("tax") or 0, "bps": 0} for c in o.costs if c["key"] == "fee" and c["amount"]] if fee else [])}, now, no, why if len(why.strip()) >= 3 else "Money back", [y for y in ds if y["kind"] == "credit" and y["who"] == d["who"]])
            if c: ds.append(c)
        b.value = {"papers": ds}
    if person_left and order_paid and not bank_took:
        from . import cancel_rules as CR
        if n := CR.part_stays(o, p, x["gross"] + fee, bool(fee), now): x["kept"] = n; CR.book(db, o, p, n)
    if order_paid and (send_ := x["gross"] + fee - x.get("kept", 0)) and not bank_took: x["refundId"] = start_refund(db, o.pay_order_id, send_, f"{o.number}. {why}")
    for k, n in back.items(): done[k] = done.get(k, 0) + n
    r.value = {"done": done, "refunds": [*refunds, x]}; db.flush()
    if p.state == "delivered": settle(db, o, p)
    return x

def less(db: Session, o: O, p: P, line_id: str, why: str, key: str, by: str, qty: int = 0, grams: tuple[int, int] | None = None) -> dict | None:
    """Before it leaves the store: pieces of one line taken out, or grams (weighed, ordered). The one way for money back, so the refund, the bill and what the store gets agree. Lowers the sums of the order too. None: an order without a price sheet."""
    if o.pay_state in ("waiting", "failed"): raise HTTPException(409, "The payment isn't finished yet. Try again when it is")      # the sum that is being paid stays as it is
    q = p.quote or {}
    if o.way != "loopvib" or not q.get("items"): return None
    if not (i := next((x for x in q["items"] if x.get("line") == line_id), None)): raise HTTPException(409, "That product can't be found in the bill. Ask our staff")
    x = money_back(db, p.id, {} if grams else {i["id"]: qty}, why, key, by, weighed=(i["id"], *grams) if grams else None); lower(o, p, x["gross"]); return x

def lower(o: O, p: P, n: int) -> None:
    if p.total is not None: p.total = max(0, p.total - n)
    if o.total is not None: o.total = max(0, o.total - n)

def less_sum(q: dict | None) -> int:
    """What was taken out or weighed lighter before this part left the store."""
    return sum(x.get("paise", 0) for x in (q or {}).get("cut", [])) + sum(x.get("back", 0) for x in ((q or {}).get("weighed") or {}).values())

def left_of(db: Session, o: O, p: P) -> tuple[int, bool]:
    """(what would go back if this part ended now, was it the last one). The same sums as money_back."""
    v = (db.get(M.KV, (BACK, p.id)) or M.KV(value={})).value or {}; done = v.get("done") or {}; back = {i["id"]: i["qty"] - done.get(i["id"], 0) for i in (p.quote or {}).get("items", []) if i["qty"] > done.get(i["id"], 0)}
    more = not any(x["extra"] for x in v.get("refunds") or []); n = MO.refund(p.quote, back, done, more, v.get("refunds") or [])["gross"] if back or more else 0
    last = not db.scalar(select(P.id).where(P.order_id == o.id, P.id != p.id, P.state.not_in(("refused", "cancelled"))).limit(1)); return n + (sum(c["amount"] for c in o.costs or [] if c["key"] == "fee") if last else 0), last

def on_move(db: Session, o: O, p: P, frm: str, to: str) -> None:
    """shop_orders.ON_MOVE, in the same transaction."""
    if o.way != "loopvib": return
    if to == "packed": make_bills(db, o, p)
    elif to == "delivered":
        from . import shop_drivers as D; from .models_shop_drivers import ShopJob as J
        if o.pay_way == "cash" and (j := db.scalar(select(J).where(J.order_ref == p.id))) and D.cash_to(j) == "store": p.quote = {**(p.quote or {}), "cashTo": "store"}      # kept on the order: a later change of the rule changes nothing
        settle(db, o, p); fee = _fee(o); cash = _cash(o, p)
        if fee and (cash == "gateway" or _fee_at(db, o, p)):
            t = fee.get("tax") or 0; post(db, "shop_buyer_fee", [(HELD, None, fee["amount"]) if cash == "gateway" else (OWED_TO, p.store_id, fee["amount"]) if cash == "store" else ("receivable", None, fee["amount"]), ("revenue_commission", None, t - fee["amount"]), ("tax_payable", None, -t)], f"shopfee:{o.id}", o.id, o.number, test_mode(db, o))
    elif to in ("refused", "cancelled") and (o.pay_state in ("paid", "back_part") or papers(db, p)):
        money_back(db, p.id, None, (p.steps or [{}])[-1].get("why") or "The order was cancelled", f"move:{to}", "system", extras=True, person_left=to == "cancelled" and frm != "placed" and (p.steps or [{}])[-1].get("who") == "B")

@router.get("/shop/stores/{sid}/money")
def store_money(sid: str, cursor: int | None = None, limit: int = Query(50, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .shop_base import store_of
    store_of(db, u, sid, "accounts"); sums = dict(db.execute(select(SE.state, func.sum(SE.amount)).where(SE.store_id == sid).group_by(SE.state)).all()); now = sum(x.amount for x in ready_rows(db, sid)); more = sum(f.value["n"] for f in money_sending.fixes(db, "store", sid))
    rows = list(db.execute(select(SE, O.number).join(P, P.id == SE.part_id).join(O, O.id == P.order_id).where(SE.store_id == sid, *([SE.at < cursor] if cursor else [])).order_by(SE.at.desc()).limit(limit)))
    return {"coming": int(sums.get("waiting") or 0) + int(sums.get("held") or 0) + int(sums.get("ready") or 0) - now, "ready": now + more, "next": rows[-1][0].at if len(rows) == limit else None,
            "items": [{"id": x.id, "order": n, "partId": x.part_id, "state": x.state, "at": x.at, "ref": x.ref, "left": x.amount, **{k: x.sums.get(k) for k in ("comes", "sentAt", "sold", "packing", "delivery", "fee", "feeTax", "tcs", "tds", "gstByUs", "tookCash", "storePays", "toStore", "sent")}} for x, n in rows]}

NO_BANK = "Their bank account or UPI ID isn't checked yet. Check it on Payouts, then send"
def bank_ok(db: Session, uid: str) -> bool:
    """Were this person's payout details checked by our staff (payouts.py, the one place for it)? The only way round is the one that was there: finance switches the check off for everyone, with two people."""
    from .payouts import kyc_ok
    return kyc_ok(db, uid)

def send(db: Session, store_id: str, ref: str, by: str) -> int:
    """Everything that is ready for this store went out together: released by the payment company, or sent by hand for cash our delivery people took. What the store owes us is counted off first; an order with an open complaint waits."""
    lock(db, f"send:{store_id}"); rows = ready_rows(db, store_id, True); test = bool(rows) and all((x.sums or {}).get("test") for x in rows); fs = [] if test else money_sending.fixes(db, "store", store_id, True); n = sum(x.amount for x in rows) + sum(f.value["n"] for f in fs)      # a correction is real money: never beside test orders
    if n <= 0: raise HTTPException(409, "Nothing is ready to send")
    if h := money_sending.held(db, "store", store_id): raise HTTPException(409, f"All money of this store is held: {h['why']}")
    if (no := too_small(db, n)) and db.get(S.ShopStore, store_id).state == "open": raise HTTPException(409, no)      # a store that closed gets its last money, however small
    if not test and any((x.sums or {}).get("test") for x in rows): raise HTTPException(409, "Test orders and real ones are mixed here. Hold the test ones first")
    if by != "sandbox" and not bank_ok(db, db.get(S.ShopStore, store_id).owner_id): raise HTTPException(409, NO_BANK)      # sandbox: pretended money of the test server only
    if db.scalar(select(SE.id).where(SE.ref == ref).limit(1)) or money_sending.sent_row(db, "store", store_id, ref): raise HTTPException(409, "This reference was used before")
    online_ = sum(x.amount for x in rows if x.sums.get("cashWith") == "gateway" and x.sums.get("till") != "bank")      # paid to our own UPI ID: it goes out of our bank, as the cash does
    money_sending.keep(db, "store", store_id, ref, by, [[x.id, x.amount] for x in rows], fs, online_, test)
    for x in rows: x.sums = {**x.sums, "sent": x.sums.get("sent", 0) + x.amount, "sentAt": M.now_ms()}; x.amount, x.state, x.ref = 0, "paid", ref
    post(db, "shop_payout", [(OWED_TO, store_id, n), ("gateway_clearing", None, -online_), ("bank", None, online_ - n)], f"shopsend:{store_id}:{ref}", store_id, ref, test, by); s = db.get(S.ShopStore, store_id)
    db.add(M.Notice(user_id=s.owner_id, kind="payment", title="Money sent to your store", body=f"₹{PA.rupees(n)}, reference {ref}", route="ShopStoreMoney", params={"id": store_id})); db.flush(); return n


# ---------------------------------------------------------------- money of delivery people
def driver_rows(db: Session, uid: str | None, a: int, b: int) -> list[dict]:
    """Finished jobs with what they bring, when it comes, and the reference once it was sent."""
    from .journal import JournalEntry as E
    from .models_shop_drivers import ShopJob as J
    from .shop_times import near
    every = int(settings(db)["driverDays"] or 0); own: dict = {}; now = M.now_ms(); held = set(db.scalars(complaint()))
    js = list(db.execute(select(J.id, J.driver_id, J.order_ref, J.pay_paise, J.over_at, E.memo, J.store_id).outerjoin(E, E.idem == "shopjob:" + J.id).where(J.state == "delivered", J.over_at >= a, J.over_at < b, *([J.driver_id == uid] if uid else [J.driver_id.is_not(None)])).order_by(J.over_at).limit(20_000)))
    for sid in {x[6] for x in js if x[6]}: own[sid] = near(db, "driverDays", s) if (s := db.get(S.ShopStore, sid)) else None      # other days for one store or place
    on_ = money_sending.days_of(db, "driver"); came = lambda t, sid: money_sending.next_day(on_, t + (every if own.get(sid) is None else own[sid]) * DAY)  # noqa: E731
    again = money_sending.turns(db, uid); memo = dict(db.execute(select(E.idem, E.memo).where(E.idem.in_([f"shopjob:{i}:{k}" for i, k in again.items()]))).all()) if again else {}      # the pay came back from the bank: only what was sent after that counts
    out = []
    for i, d, o, n, t, m, sid in js:
        if i in again: m = memo.get(f"shopjob:{i}:{again[i]}")
        c = came(t, sid); out.append({"id": i, "driver": d, "job": i[-8:].upper(), "at": t, "earned": n, "comes": c, "state": "Sent" if m else "Waits for a complaint" if o in held else "Not set" if n is None else "Ready" if c <= now else "Coming", "reference": m or ""})
    return out

def send_driver(db: Session, uid: str, ref: str, by: str) -> int:
    """Everything that is ready for this delivery person was sent. Never less because of a penalty: earned money is always released."""
    lock(db, f"senddriver:{uid}"); rows = [x for x in driver_rows(db, uid, 0, M.now_ms() + 1) if x["state"] == "Ready" and x["earned"]]; fs = money_sending.fixes(db, "driver", uid, True); more = sum(f.value["n"] for f in fs); n = sum(x["earned"] for x in rows) + more
    if n <= 0: raise HTTPException(409, "Nothing is ready to send")
    if len(ref.strip()) < 4: raise HTTPException(422, "Write the reference")
    if h := money_sending.held(db, "driver", uid): raise HTTPException(409, f"All money of this person is held: {h['why']}")
    if not bank_ok(db, uid): raise HTTPException(409, NO_BANK)
    if (no := too_small(db, n)) and (w := db.get(M.User, uid)) and not w.suspended and SA.live(db, "shopDrivers"): raise HTTPException(409, no)
    if money_sending.sent_row(db, "driver", uid, ref): raise HTTPException(409, "This reference was used before")
    from .models_shop_drivers import ShopJob as J
    tests = test_jobs(db, [x["id"] for x in rows]); turn = money_sending.turns(db, uid)
    held = set(db.scalars(select(J.id).join(P, P.id == J.order_ref).join(O, O.id == P.order_id).join(M.Order, M.Order.id == O.pay_order_id).where(J.id.in_([x["id"] for x in rows]), O.pay_way.not_in(("cash", "seller_upi")), M.Order.provider != "upi_direct")))      # the payment company has this money; everything else goes out of our bank
    kept, due = [], booked_jobs(db, [x["id"] for x in rows])
    for x in rows:
        k = turn.get(x["id"], 0); till = "gateway_clearing" if x["id"] in held else "bank"; own = ("driver_payable", uid) if x["id"] in due else (CARRY, None); kept.append([x["id"], x["earned"], till, k, own[0]])      # a job delivered before earned() was there has its cost booked only now
        post(db, "shop_job_pay", [(*own, x["earned"]), (till, None, -x["earned"])], f"shopjob:{x['id']}" + (f":{k}" if k else ""), uid, ref, x["id"] in tests, by)
    if more: post(db, "shop_fix_pay", [("driver_payable", uid, more), ("bank", None, -more)], f"shopfixpay:{uid}:{ref}"[:120], uid, ref, False, by)
    money_sending.keep(db, "driver", uid, ref, by, kept, fs, 0, bool(rows) and len(tests) == len(rows))
    db.add(M.Notice(user_id=uid, kind="payment", title="Your money was sent", body=f"₹{PA.rupees(n)}, reference {ref}", route="ShopDriverMoney")); db.flush(); return n

def earned(db: Session, j, old: str) -> None:
    """shop_drivers.ON_STEP. The moment a job is delivered its pay is LoopVib's cost and owed to the person, not first on the day it is sent. Once for each job."""
    if j.state == "delivered" and j.driver_id and j.pay_paise: db.flush(); post(db, "shop_job_earned", [(CARRY, None, j.pay_paise), ("driver_payable", j.driver_id, -j.pay_paise)], f"shopearn:{j.id}", j.driver_id, j.id[-8:].upper(), j.id in test_jobs(db, [j.id]))

def booked_jobs(db: Session, ids: list[str]) -> set[str]:
    from .journal import JournalEntry as E
    return {i.split(":")[1] for i in db.scalars(select(E.idem).where(E.idem.in_([f"shopearn:{i}" for i in ids] or [""])))}

def test_jobs(db: Session, ids: list[str]) -> set[str]:
    """Which of these jobs were for a test payment."""
    from .models_shop_drivers import ShopJob as J
    return set(db.scalars(select(J.id).join(P, P.id == J.order_ref).join(O, O.id == P.order_id).join(M.Order, M.Order.id == O.pay_order_id).where(J.id.in_(ids or [""]), M.Order.test_mode.is_(True))))

def driver_pay(db: Session, *, where: dict, km: float | None, grams: int = 0, goods: int = 0) -> int | None:
    """What a delivery person gets for this delivery, by the admin's rule "driver_pay" (desk Delivery people's fees). Kept on the job when it is made, so a later rule changes nothing. None: not set."""
    r = MO.pick(rules(db), "driver_pay", {**where, "side": "driver"}, M.now_ms()); return MO.fee(r, base=goods, metres=round((km or 0) * 1000), grams=grams) if r and MO.is_set(r) else None

def cash_with(db: Session, uid: str | None = None) -> dict[str, int]:
    """LoopVib's cash that delivery people still have: what they took at doors, less what staff wrote down as come in."""
    from .journal import JournalEntry as E, JournalLine as L
    from .models_shop_drivers import ShopJob as J
    took = dict(db.execute(select(J.driver_id, func.sum(J.cash_taken)).where(J.cash_taken > 0, ~cast(J.steps, JSONB).contains([{"cashTo": "store"}]), *([J.driver_id == uid] if uid else [J.driver_id.is_not(None)])).group_by(J.driver_id)).all())
    came = dict(db.execute(select(E.ref, func.sum(L.amount)).join(L, L.entry_id == E.id).where(E.kind == "shop_driver_cash", L.account == "bank", *([E.ref == uid] if uid else [])).group_by(E.ref)).all())
    return {d: left for d, n in took.items() if (left := int(n) - int(came.get(d) or 0))}

def on_job(db: Session, j, old: str) -> None:
    """shop_drivers.ON_STEP. Who gets the cash is settled when the job is taken: a person who works for this store only gives it to the store when the admin says so (Times and limits, ownDriverCash)."""
    from .models_shop_drivers import ShopDriver
    if j.work == "parcels" or not j.cash_paise or j.state not in ("taken", "open"): return
    keep = [{k: v for k, v in s.items() if k != "cashTo"} for s in j.steps or []]; d = db.get(ShopDriver, j.driver_id) if j.state == "taken" and j.driver_id else None
    if d and d.store_id and d.store_id == j.store_id:
        from .shop_base import rule
        if rule(db, "ownDriverCash", db.get(S.ShopStore, j.store_id)) == 1: keep[-1] = {**keep[-1], "cashTo": "store"}
    if keep != j.steps: j.steps = keep

PAID_BY = {"loopvib": "LoopVib", "store": "The store", "driver": "The delivery person"}; HOW = {"cash": "Cash", "upi": "UPI", "bank": "Bank transfer"}
def owed_back(db: Session, p: P) -> list[dict]:
    """Money back of a delivered cash order that nobody has written down as paid."""
    r = db.get(M.KV, (BACK, p.id)); return [x for x in ((r.value if r else None) or {}).get("refunds", []) if x["state"] == "by hand" and x["gross"] > 0]

def may_pay_back(db: Session, pid: str, key: str, n: int, by: str, how: str, day: str, ref: str) -> tuple[O, P, dict, str | None]:
    p = db.get(P, pid); o = db.get(O, p.order_id) if p else None; x = next((y for y in owed_back(db, p) if y["key"] == key), None) if p else None
    if not x: raise HTTPException(409, "This is written down already, or it isn't there")
    if by not in PAID_BY or how not in HOW: raise HTTPException(422, "Say who paid it back, and how")
    if n != x["gross"]: raise HTTPException(409, f"The buyer gets ₹{PA.rupees(x['gross'])}, not ₹{PA.rupees(n)}")
    if how != "cash" and len(ref) < 4: raise HTTPException(422, "Write the reference")
    at, end = PA.period("day", day)
    if at > M.now_ms() or end <= x["at"]: raise HTTPException(422, "Write the day it was paid, like 2026-12-20")
    who = None
    if by == "driver":
        from .models_shop_drivers import ShopJob as J
        who = db.scalar(select(J.driver_id).where(J.order_ref == p.id)) if _cash(o, p) == "driver" else None
        if not who: raise HTTPException(409, "LoopVib's delivery person didn't take this cash. Choose the store or LoopVib")
        if cash_with(db, who).get(who, 0) < n: raise HTTPException(409, "They have handed over that cash already. Choose LoopVib or the store")
    return o, p, x, who

def pay_back(db: Session, pid: str, key: str, n: int, by: str, how: str, day: str, ref: str, staff: str) -> int:
    """Written down once: on the refund, in the books (settle), and for the buyer. From the cash a driver still has: that cash counts as come in and gone out again."""
    db.scalar(select(P.id).where(P.id == pid).with_for_update()); kv = kv_lock(db, BACK, pid); o, p, x, who = may_pay_back(db, pid, key, n, by, how, day, ref)
    if who: lock(db, f"senddriver:{who}"); may_pay_back(db, pid, key, n, by, how, day, ref); post(db, "shop_driver_cash", [("bank", None, n), ("receivable", None, -n)], f"shopcash:{who}:back:{pid}:{key}", who, f"{o.number}, paid back to the buyer", False, staff)
    kv.value = {**kv.value, "refunds": [{**y, "state": "paid back", "paid": {"by": by, "how": how, "day": day, "ref": ref, "at": M.now_ms(), "staff": staff}} if y["key"] == key else y for y in kv.value["refunds"]]}; db.flush(); settle(db, o, p)
    db.add(M.Notice(user_id=o.buyer_id, kind="payment", title="Your money is back", body=f"₹{PA.rupees(n)} for {o.number}, {HOW[how].lower() if how != 'upi' else 'UPI'}" + (f", reference {ref}" if ref else ""), route="ShopOrder", params={"id": o.id})); db.flush(); return n

def may_come_in(db: Session, uid: str, n: int, ref: str) -> None:
    from .journal import JournalEntry as E
    has = cash_with(db, uid).get(uid, 0)
    if db.scalar(select(E.id).where(E.idem == f"shopcash:{uid}:{ref}")): raise HTTPException(409, "This reference was used before")
    if not 0 < n <= has: raise HTTPException(409, f"They have ₹{PA.rupees(max(0, has))} of our cash")

def cash_in(db: Session, uid: str, n: int, ref: str, by: str) -> int:
    """Cash of cash orders and parcels came in from a delivery person. Their earnings are another thing and stay as they are."""
    lock(db, f"senddriver:{uid}"); may_come_in(db, uid, n, ref); post(db, "shop_driver_cash", [("bank", None, n), ("receivable", None, -n)], f"shopcash:{uid}:{ref}", uid, ref, False, by)
    db.add(M.Notice(user_id=uid, kind="payment", title="We have the cash", body=f"₹{PA.rupees(n)}, reference {ref}", route="ShopDriverMoney")); db.flush(); return n

@router.get("/shop/driver/money")
def driver_money(day: str = Query(..., max_length=10), kind: str = Query("day", max_length=10), format: Literal["json", "csv", "xlsx", "pdf"] = "json", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The statement of a day, week or month. Never asks a switch: earned is earned."""
    a, b = PA.period(kind, day); rs = driver_rows(db, u.id, a, b)
    if format == "json": return {"items": [{k: v for k, v in x.items() if k != "driver"} for x in rs], "ready": sum(x["earned"] or 0 for x in rs if x["state"] == "Ready"), "coming": sum(x["earned"] or 0 for x in rs if x["state"] in ("Coming", "Waits for a complaint")), "sent": sum(x["earned"] or 0 for x in rs if x["state"] == "Sent"), "cash": cash_with(db, u.id).get(u.id, 0)}
    return file("to_drivers", [{**x, "driver": u.name} for x in rs], format, f"money-{day}")

def sweep(db: Session) -> dict:
    """Once an hour: plans that end, and money that is ready. One row at a time, so two workers never meet."""
    now, v = M.now_ms(), settings(db); n = {"told": 0, "ended": 0, "ready": 0}; grace = int(v["graceDays"] or 0) * DAY
    for use, pl in db.execute(select(U, PL).join(PL, PL.id == U.plan_id).where(U.state.in_(NOW), U.until_at < now + int(v["tellDays"] or 0) * DAY).limit(1000).with_for_update(of=U, skip_locked=True)):
        if use.until_at > now:
            if insert_once(db, M.KV, ns="shop_told", key=use.id, value={"at": now}): db.add(M.Notice(user_id=use.owner_id, kind="account", title="Your plan ends soon", body=f"{pl.name} ends on {PA.day_of(use.until_at)}", route="ShopPlans", params={"side": pl.side})); n["told"] += 1
        elif use.until_at + grace > now and use.state != "trial": use.state = "grace"
        else:
            use.state = "ended"; n["ended"] += 1
            if not plan_now(db, use.owner_id, pl.side, use.store_id): db.add(M.Notice(user_id=use.owner_id, kind="account", title="Your plan has ended", body=f"{pl.name}. Open orders go on to the end.", route="ShopPlans", params={"side": pl.side}))
    db.commit()
    for x in db.scalars(select(SE).where(SE.state == "waiting", func.coalesce(cast(SE.sums["comes"].as_string(), BigInteger), 0) <= now, SE.part_id.not_in(complaint())).order_by(SE.at).limit(5000).with_for_update(skip_locked=True)):
        x.state = "ready"; n["ready"] += 1
    db.flush(); from . import sandbox
    if sandbox.enabled():      # local and test server only: the pretended payment company releases test money by itself
        for sid in list(db.scalars(select(SE.store_id).where(SE.state == "ready").distinct().limit(500))):
            ids = ready_rows(db, sid)
            if ids and not money_sending.held(db, "store", sid) and all(x.sums.get("test") for x in ids) and (m := sum(x.amount for x in ids)) > 0 and not too_small(db, m): send(db, sid, sandbox.ref("SH", ",".join(sorted(x.id + str(x.sums.get("times")) for x in ids))), "sandbox")
    db.commit()
    from .shop_fee_papers import sweep as fee_papers
    n["feePapers"] = fee_papers(db); return n


# ---------------------------------------------------------------- the cash book
class CashIn(BaseModel): kind: Literal["cash_in", "cash_out", "we_owe", "owes_us", "we_paid", "paid_us"]; amount: int = Field(gt=0, le=MO.MOST); who: str = Field("", max_length=60, pattern=r"^[^\n]*$"); note: str = Field("", max_length=120, pattern=r"^[^\n]*$"); key: str = Field(min_length=8, max_length=60)

def cash_rows(db: Session, sid: str, end: int | None = None) -> list[dict]:
    out = []
    for x in db.scalars(select(S.ShopCashLine).where(S.ShopCashLine.store_id == sid, *([S.ShopCashLine.at < end] if end else [])).order_by(S.ShopCashLine.at, S.ShopCashLine.id)):
        who, _, note = x.note.partition("\n"); out.append({"id": x.id, "kind": x.kind, "amount": x.amount, "who": who, "note": note, "at": x.at})
    return out

@router.get("/shop/stores/{sid}/cash")
def cash(sid: str, day: str = Query(..., max_length=10), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .shop_base import store_of
    store_of(db, u, sid, "accounts"); a, b = PA.period("day", day); ls = cash_rows(db, sid, b)
    return {**MO.cash_day(ls, a, b), "lines": [x for x in ls if x["at"] >= a]}

@router.post("/shop/stores/{sid}/cash")
def add_cash(sid: str, b: CashIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    """A line is never changed: a mistake gets a line the other way."""
    from .shop_base import need, store_of
    s = store_of(db, u, sid, "accounts"); need(db, u, SA.MASTER, s)
    if b.kind not in ("cash_in", "cash_out") and not b.who.strip(): raise HTTPException(422, "Say who")
    insert_once(db, S.ShopCashLine, id=M.nid("sca"), store_id=sid, kind=b.kind, amount=b.amount, key=b.key, note=f"{b.who.strip()}\n{b.note.strip()}", by_id=u.id, at=M.now_ms()); x = db.scalar(select(S.ShopCashLine).where(S.ShopCashLine.store_id == sid, S.ShopCashLine.key == b.key))
    if (x.kind, x.amount) != (b.kind, b.amount): raise HTTPException(409, "This was already used for something else")
    db.commit(); return {"id": x.id, "kind": x.kind, "amount": x.amount, "who": b.who.strip(), "note": b.note.strip(), "at": x.at}


# ---------------------------------------------------------------- a store's offers
class OfferIn(BaseModel): name: str = Field(min_length=2, max_length=60); text: str = Field("", max_length=300); code: str | None = Field(None, min_length=3, max_length=24, pattern=r"^[A-Za-z0-9]+$"); rule: dict = Field(max_length=12); fromAt: int | None = None; untilAt: int | None = None; mostUses: int | None = Field(None, ge=1, le=1_000_000)

def offer_json(x: S.ShopOffer) -> dict: return {"id": x.id, "storeId": x.store_id, "code": x.code, "name": x.name, "text": x.text, "rule": {k: v for k, v in x.rule.items() if k != "tag"}, "from": x.from_at, "until": x.until_at, "mostUses": x.most_uses, "used": x.used, "state": x.state}

def new_offer(db: Session, b: OfferIn, store_id: str | None, state: str) -> S.ShopOffer:
    from sqlalchemy.exc import IntegrityError
    rule = MO.check_offer(b.rule, own=store_id is not None)
    if (rule.get("tiers") or rule.get("buy")) and not SA.live(db, "shopOfferMore"): raise HTTPException(409, "Offers in steps and free pieces are switched off")
    now = M.now_ms(); a = b.fromAt or now
    if b.untilAt is not None and b.untilAt <= max(a, now): raise HTTPException(422, "It ends before it starts")
    from .code_desk import free_or_409
    free_or_409(db, b.code)
    x = S.ShopOffer(store_id=store_id, code=b.code.upper() if b.code else None, name=b.name.strip(), text=b.text.strip(), rule=rule, from_at=a, until_at=b.untilAt, most_uses=b.mostUses, state=state)
    try:
        with db.begin_nested(): db.add(x); db.flush()
    except IntegrityError: raise HTTPException(409, "This code is taken. Choose another one") from None
    return x

@router.get("/shop/stores/{sid}/offers")
def offers(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .code_desk import asked
    from .shop_base import store_of
    store_of(db, u, sid, ("products", "accounts")); return {"items": [offer_json(x) for x in db.scalars(select(S.ShopOffer).where(S.ShopOffer.store_id == sid).order_by(S.ShopOffer.at.desc()).limit(200))], "asked": asked(db, sid)}

class ShareIn(BaseModel): yes: bool
@router.post("/shop/stores/{sid}/offers/{oid}/share")
def share_offer(sid: str, oid: str, b: ShareIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    """The owner answers a shared offer of LoopVib: it is the store's money, so nobody who only works there can."""
    from .code_desk import asked, shared
    from .shop_base import need, store_of
    s = store_of(db, u, sid, "owner"); need(db, u, "shopOffers", s) if b.yes else None; shared(db, u, sid, oid, b.yes); db.commit(); return {"asked": asked(db, sid)}

@router.post("/shop/stores/{sid}/offers")
def add_offer(sid: str, b: OfferIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    from .shop_base import need, store_of
    s = store_of(db, u, sid, "products"); need(db, u, "shopOffers", s); x = new_offer(db, b, sid, "waiting"); audit(db, u.handle, "shop.offer", f"{x.id} {sid}"); db.commit(); return offer_json(x)

@router.post("/shop/stores/{sid}/offers/{oid}/stop")
def stop_offer(sid: str, oid: str, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    from .shop_base import store_of
    store_of(db, u, sid, "products"); x = db.get(S.ShopOffer, oid, with_for_update=True)
    if not x or x.store_id != sid: raise HTTPException(404, "Not found")
    x.state = "ended"; audit(db, u.handle, "shop.offer.stop", oid); db.commit(); return offer_json(x)


# ---------------------------------------------------------------- reports of one store
MINE = ("store_sales", "store_fees", "to_stores", "gst", "money_back", "cash_book", "plans", "opening", "pickups")

def file(name: str, rows: list[dict], fmt: str, filename: str): return file_of(PA.table(name, rows), fmt, filename)
def file_of(t: dict, fmt: str, filename: str):
    if fmt == "json": return t
    if fmt == "pdf":
        from .invoice_pdf import render_table
        return Response(render_table(t), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{filename}.pdf"', "Cache-Control": "no-store"})
    if fmt == "png":
        from .paper_files import table_png
        try: return Response(table_png(t), media_type="image/png", headers={"Content-Disposition": f'attachment; filename="{filename}.png"', "Cache-Control": "no-store"})
        except ValueError: raise HTTPException(409, "Too long for one picture. Take the PDF or Excel, or fewer days")
    from .csv_safe import as_asked, sheet
    return as_asked(Response("﻿" + sheet([t["header"], *t["rows"], t["total"]]), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{filename}.csv"', "Cache-Control": "no-store"}), fmt)

@router.get("/shop/stores/{sid}/reports/{name}")
def store_report(sid: str, name: str, day: str = Query(..., max_length=10), kind: str = Query("month", max_length=10), to: str | None = Query(None, max_length=10), format: Literal["json", "csv", "xlsx", "pdf", "png"] = "json", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .shop_base import store_of
    from .shop_reports import rows
    s = store_of(db, u, sid, "owner" if name in ("plans", "opening") else "accounts")
    if name not in MINE: raise HTTPException(404, "No such report")
    a, b = PA.period(kind, day, to); return file(name, rows(db, name, a, b, store=s), format, f"{name}-{day}")


def ready() -> None:
    """Joins the other parts. Called once from main, after they are there."""
    try:
        from . import shop_orders as SO
        if on_move not in SO.ON_MOVE: SO.ON_MOVE.append(on_move)
        SO.PAY.update(upi=pay_order, cards=pay_order)
        from .routes_shop_store import BEFORE_OPEN, ON_PROBLEM
        if on_problem not in ON_PROBLEM: ON_PROBLEM.append(on_problem)
        if may_sell not in BEFORE_OPEN: BEFORE_OPEN.append(may_sell)      # a plan or a fee first, when the admin asks for one
        from .shop_desks import ON_STORE
        if on_store not in ON_STORE: ON_STORE.append(on_store)
    except ImportError: pass
    try:
        from . import shop_drivers as D
        if may_work not in D.MAY_WORK: D.MAY_WORK.append(may_work)
        if on_job not in D.ON_STEP: D.ON_STEP.append(on_job)
        if earned not in D.ON_STEP: D.ON_STEP.append(earned)
        if on_driver not in D.ON_DRIVER: D.ON_DRIVER.append(on_driver)
    except ImportError: pass

def loop(stop) -> None:
    from .db import SessionLocal
    while not stop.wait(3600):
        try:
            with SessionLocal() as db: sweep(db)
        except Exception: log.exception("shop money clock")

from . import money_sending  # noqa: E402  sending days, holds, corrections, payments that came back, questions
from . import shop_pay_desks, shop_banner_money, code_desk  # noqa: E402,F401  the admin's desks, and the prices of banners


# ---------------------------------------------------------------- from a payment back to the same order (order_open.py, vibeloop6)
def _see_order(db: Session, o: M.Order):
    return "ShopOrder", {"id": o.ref_id}, "store" if db.scalar(select(P.id).where(P.order_id == o.ref_id, P.state == "placed").limit(1)) else None
def _see_plan(db: Session, o: M.Order):
    use = db.get(U, o.ref_id); pl = db.get(PL, use.plan_id) if use else None
    return ("ShopPlans", {"side": pl.side, **({"id": use.store_id} if use.store_id else {})}, None) if pl else None
def _see_wallet(db: Session, o: M.Order): return "ShopPlans", {"side": "driver" if (o.note or "").startswith("driver:") else "store"}, None
def _see_banner(db: Session, o: M.Order): b = db.get(S.ShopBanner, o.ref_id); return ("ShopMyBanners", {"id": b.store_id}, None) if b else None
try: __import__("app.order_open", fromlist=["SEE"]).SEE.update({"shop_order": _see_order, "shop_fee": _see_plan, "shop_wallet": _see_wallet, "shop_banner": _see_banner})
except ImportError: pass      # the payment page without "See your order"
