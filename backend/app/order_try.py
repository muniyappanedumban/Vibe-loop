"""Try a whole order before a fee is published (owner, 26 Dec 2026, spec 27). Beside the try-out of one fee (shop_gap20.py), same switch shopRuleDesk, OFF.

  GET  /admin/shop/order-try     what can be chosen, and the new fees that wait for a second person
  POST /admin/shop/order-try     one order, booking, lift or opening, worked out with today's rules, and with one new fee that is not published yet
Nothing is kept, no person is charged and no counter moves. The sums come from the same functions that make a real order (shop_money.quote, refund, settle, to_open; cancel_rules.stays), never from a second copy."""
from __future__ import annotations
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import cancel_rules as CR, code_desk as CD, makerchecker as MC, models as M, models_shop as S, shop_base as B, shop_money as MO, shop_papers as PA, shop_pay as SP
from .db import get_db
from .perms import perm
router = APIRouter(tags=["shop-money"]); HOUR = 3_600_000
PLACE = ("state", "city", "pin", "zone", "category", "brand", "person", "plan", "account", "payWay")
Word = lambda n=60: Field(None, max_length=n)      # noqa: E731


class Draft(BaseModel): side: Literal["store", "driver", "lift"] = "store"; values: dict = Field(max_length=60)
class OrderIn(BaseModel):
    what: Literal["order", "booking", "lift", "open"] = "order"; store: str | None = Word(40)
    state: str | None = Word(4); city: str | None = Word(90); pin: str | None = Field(None, pattern=r"^(\d{6})?$"); zone: str | None = Word(); category: str | None = Word(40); brand: str | None = Word(40); person: str | None = Word(40); plan: str | None = Word(40); account: str | None = Word(40); payWay: str | None = Word(20)
    way: Literal["loopvib", "outside", "store"] = "loopvib"; service: Literal["standard", "quick", "courier", "collect"] = "standard"; vehicle: Literal["bike", "auto", "car", "way", "parcel"] = "bike"; side: Literal["store", "driver"] = "store"; selfDelivery: bool = False
    at: int | None = Field(None, gt=0); amount: int = Field(0, ge=0, le=MO.MOST); pieces: int = Field(1, ge=1, le=1000); metres: int = Field(0, ge=0, le=10**7); grams: int = Field(0, ge=0, le=10**8); minutes: int = Field(0, ge=0, le=100_000); guests: int = Field(0, ge=0, le=10_000); busy: int = Field(0, ge=0, le=10_000)
    code: str | None = Word(24); gst: bool = True; goodsGstBps: int = Field(0, ge=0, le=4000); tcsBps: int | None = Field(None, ge=0, le=2000); tdsBps: int | None = Field(None, ge=0, le=2000)
    then: Literal["paid", "failed", "part_back", "all_back", "cancelled"] = "paid"; back: int = Field(1, ge=1, le=1000); hoursAfter: int = Field(0, ge=0, le=720)
    draft: Draft | None = None; waiting: str | None = Word(40)


def _rules(db: Session, a: M.User, b: OrderIn, at: int) -> tuple[list[dict], dict | None]:
    """Today's rules, and one new fee as if it were published: typed now, or one that waits for the second person."""
    rs = B.fee_rules(db); side, v = (b.draft.side, b.draft.values) if b.draft else (None, None)
    if b.waiting:
        q = db.get(MC.ApprovalRequest, b.waiting); p = (q.payload or {}) if q else {}
        if not q or q.target != "shop.fee" or q.status != "pending" or p.get("action") != "add": raise HTTPException(404, "This fee doesn't wait any more")
        side, v = p["side"], p["values"]
    if v is None: return rs, None
    from . import gst
    from .shop_pay_desks import read_fee
    kind, rule, _ = read_fee(db, side, v); rule = rule if gst.on(db) else {k: x for k, x in rule.items() if k not in ("gstBps", "gstOnTop")}
    new = {**rule, "id": "new", "kind": kind, "from": max((r.get("from") or 0 for r in rs), default=0) + 1}; new["from"] = min(new["from"], at); return [*rs, new], new

def _where(db: Session, b: OrderIn) -> tuple[dict, S.ShopStore | None]:
    s = db.get(S.ShopStore, b.store) if b.store else None
    if b.store and not s: raise HTTPException(404, "There is no store with this ID")
    w = SP.where_of(s, "") if s else {}; w |= {k: x for k in PLACE if (x := getattr(b, k))}; return {k: x for k, x in w.items() if x and (k != "person" or b.person)}, s

def _say(l: dict, rs: list[dict], who: str) -> dict:
    return {"kind": l["kind"], "name": l.get("name") or PA.FEES.get(l["kind"], l["kind"]), "gross": l["gross"], "tax": l["tax"], "bps": l["bps"], "who": who, "rule": l.get("rule"), "isNew": l.get("rule") == "new", **({"notSet": True} if l.get("notSet") else {})}

def _part(b: OrderIn, w: dict) -> dict:
    n = b.pieces if b.amount % b.pieces == 0 else 1      # the sum that was typed is the sum that is tried
    return {"store": w.get("store") or "try", "category": w.get("category"), "brand": w.get("brand"), "plan": w.get("plan"), "service": b.service, "way": b.way, "gst": b.gst, "selfDelivery": b.selfDelivery, "metres": b.metres, "grams": b.grams, "busy": b.busy, "pickup": b.service == "collect",
            "items": [{"id": "goods", "name": "Products", "qty": n, "price": b.amount // n, "gstBps": b.goodsGstBps}]}

def _gst(db: Session, b: OrderIn, s) -> dict:
    """GST that LoopVib pays itself, as the cart puts it in (shop_cart.view)."""
    from . import tax_rules as T
    if s and s.id in SP.own(db): return {}
    r = T.shop_rules(db); f = r.get("food"); return {**({"foodBps": f["bps"]} if f and s and s.kind in f["kinds"] else {}), **({"rideBps": r["delivery"]} if r.get("delivery") is not None else {})}

def _step(db: Session, b: OrderIn) -> dict | None:
    from . import tax_rules as T
    return T.step_of(db, T.shop_rules(db), b.category)

def order(db: Session, b: OrderIn, w: dict, s, rs: list[dict], offers: list[dict], at: int) -> dict:
    """One order of the shop: what the buyer pays, and who gets what after it was delivered, sent back or cancelled."""
    if not b.amount: raise HTTPException(422, "Type what the products cost")
    pt = {**_part(b, w), **_gst(db, b, s)}; pt["items"] = [{**i, **({"step": st} if (st := _step(db, b)) else {})} for i in pt["items"]]; q = MO.quote([pt], rs, {k: x for k, x in w.items() if k not in ("store", "brand", "plan", "category")}, at, offers, (b.code or "").strip().upper() or None); p = q["parts"][0]; on = {"base": b.amount, "metres": b.metres}; f = q["buyerFee"]
    ww = {**w, "way": b.way, "service": b.service, "own": b.selfDelivery, "busy": b.busy}; lim = MO.limits(rs, ww, at); lines = [_say(l, rs, "buyer") for l in [*p["extra"], *((f.get("lines") or [f]) if f else [])]] + [_say(l, rs, "store") for l in [*([p["saleFee"]] if p["saleFee"] else []), *(p.get("storePays") or [])]]
    for l in lines:
        r = next((r for r in rs if r.get("id") == l["rule"]), None)
        if r and r.get("steps") and (st := MO.step(r["steps"], on["base"], on["metres"])): l["step"] = st
    o = p["offer"]; of = next((x for x in offers if o and x["id"] == o["id"]), None); given = p["off"] + p["freeDelivery"]; ours = bool(o and o["by"] == "loopvib")
    fee, paid, back, kept, marked = f["gross"] if f else 0, q["total"], None, 0, 0; refunds = []; n = pt["items"][0]["qty"]
    if b.then == "part_back": back = MO.refund(p, {"goods": min(b.back, n)}); refunds = [back]
    if b.then in ("all_back", "cancelled"): back = MO.refund(p, {"goods": n}, extras=True); refunds = [back]
    fee_back = fee if b.then in ("all_back", "cancelled") else 0; gone = (back["gross"] if back else 0) + fee_back
    if b.then == "cancelled":
        marked = sum(l["gross"] for l in p["extra"] if l.get("stays")) + sum(l["gross"] for l in ((f.get("lines") or [f]) if f else []) if l.get("stays")); rule = None
        if CR.on(db): kinds = (("pickup",) if b.service == "collect" else ()) + (("food",) if w.get("category") == "food" else ()) + ("shop",); near = CR._near(db, kinds, w.get("state"), w.get("city")); l = MO.line(rs, "cancel_fee", ww, at, base=p["total"]) if near else None; rule = {**near, "fee": l["gross"] if l else None} if near else None
        kept = CR.stays(rule, gone, at, None, at + b.hoursAfter * HOUR, marked); gone -= kept
    tcs, tds = SP.tax_rates(db); tcs = tcs if b.tcsBps is None else b.tcsBps; tds = tds if b.tdsBps is None else b.tdsBps
    if b.then == "failed": paid = gone = 0
    dead = b.then in ("failed", "all_back", "cancelled"); x = MO.settle(p, refunds=refunds, tcs_bps=tcs, tds_bps=tds); store = 0 if dead or b.way != "loopvib" else x["toStore"]
    pay = MO.pick(rs, "driver_pay", {**ww, "side": "driver"}, at); drives = b.service in ("standard", "quick") and not b.selfDelivery and b.way == "loopvib" and not dead; driver = MO.fee(pay, **on, grams=b.grams) if drives and pay and MO.is_set(pay) else None if drives else 0
    carry = [l for l in p["extra"] if l["kind"] not in MO.HOME and not b.selfDelivery]; taxes = 0 if dead or b.way != "loopvib" else (f["tax"] if f else 0) + x["feeTax"] + sum(l["tax"] for l in carry) + sum(l["tax"] for l in p.get("storePays") or []) + x.get("gstByUs", 0)
    held = (x["tcs"] + x["tds"]) if not dead and b.way == "loopvib" else 0; stays = (paid - gone if b.way == "loopvib" else (0 if dead else fee)) - store - held; out = MO.outside(lim, b.amount, b.metres, b.service == "collect")
    return {"base": q["goods"], "goodsTax": sum(i["tax"] for i in p["items"]), "lines": lines, "off": p["off"], "freeDelivery": p["freeDelivery"], "offer": {"name": of.get("name") or of.get("code") or "Offer", "code": of.get("code"), "store": 0 if ours else given, "loopvib": given if ours else 0} if of and not p.get("offer2") else {"name": " + ".join(x["name"] for x in MO.used_offers(p)), "code": next((x.get("code") for x in offers if x.get("code") and x["id"] in [y["id"] for y in MO.used_offers(p)]), None), "store": MO.of_store(p, given), "loopvib": given - MO.of_store(p, given)} if of else None,
            "code": None if (of or {}).get("code") and (of or {}).get("code") == (b.code or "").strip().upper() else CD.why_not(db, b.person, b.code, [{"goods": b.amount, "where": {**ww}}], ww, at), "total": q["total"], "tax": q["tax"], "notSet": q["notSet"], "notTaken": q.get("notTaken") or [], "limits": lim, "outside": out,
            "paid": paid, "back": gone, "kept": kept, "store": store, "held": held, "driver": driver, "gstToPay": taxes, "loopvib": stays - taxes - (driver or 0), "adds": None if b.way != "loopvib" or b.then != "paid" else stays - taxes == _earned(f, x, carry, p, ours)}

def _earned(f: dict | None, x: dict, carry: list[dict], p: dict, ours: bool) -> int:
    """LoopVib's side counted from the fees up, while order() takes it from what is left of the paid sum: both must be the same number."""
    return (f["gross"] - f["tax"] if f else 0) + x["fee"] - x["feeTax"] + x["forCarrying"] - sum(l["tax"] for l in carry) - sum(l["tax"] for l in p.get("storePays") or []) - x["gift"] - (p["freeDelivery"] if ours else 0)

def other(db: Session, b: OrderIn, w: dict, s, rs: list[dict], at: int) -> dict:
    """A booking fee, the fee of a lift, or what it costs to open a store or to begin as a delivery person."""
    if b.what == "open":
        q = MO.to_open(rs, {**w, "side": b.side}, at); return {"base": 0, "lines": [_say(l, rs, b.side) for l in q["lines"]], "total": q["total"], "tax": q["tax"], "notSet": q["notSet"], "free": q["total"] == 0, "backIfNo": q["backIfNo"], "off": 0, "offer": None, "code": None}
    on = {"base": b.amount, "metres": b.metres, "grams": b.grams, "minutes": b.minutes, "guests": b.guests}
    ks = ("table_fee",) if b.what == "booking" else ("lift_person", "lift_driver"); ww = {**w, "busy": b.busy, **({"service": b.vehicle} if b.what == "lift" else {})}; ls = [l for k in ks if (l := MO.line(rs, k, ww, at, gst=b.gst if b.what == "booking" else True, **on))]; first = next((l for l in ls if l["kind"] == ks[0]), None); full = first["gross"] if first else 0
    rows = [o for o in B.offers(db, "table" if b.what == "booking" else "lift") if b.what == "lift" or not (o.get("scope") or {}).get("store") or o["scope"]["store"] == w.get("store")]; c = (b.code or "").strip().upper() or None; o, off, _ = MO._offer(rows, full, 0, ww, at, c)
    said = [_say(l, rs, "buyer" if l["kind"] == ks[0] else "driver") for l in ls]
    return {"base": full, "lines": said, "off": off, "offer": {"name": o.get("name") or o.get("code") or "Offer", "code": o.get("code"), "store": off if o["by"] == "store" else 0, "loopvib": off if o["by"] == "loopvib" else 0} if o else None, "code": None if o and o.get("code") == c else CD.why_not(db, b.person, b.code, [{"goods": full, "where": ww}], ww, at, "table" if b.what == "booking" else "lift"),
            "total": full - off, "tax": MO.half_up(first["tax"] * (full - off), full) if full else 0, "notSet": [l["kind"] for l in ls if l.get("notSet")]}

def run(db: Session, b: OrderIn, w: dict, s, rs: list[dict], offers: list[dict], at: int) -> dict: return order(db, b, w, s, rs, offers, at) if b.what == "order" else other(db, b, w, s, rs, at)


def cases(db: Session, b: OrderIn, w: dict, s, rs: list[dict], offers: list[dict], at: int) -> list[dict]:
    """The ready questions of the owner's list, asked about this same order. ok None: there is nothing to try, the text says what is missing."""
    out: list[dict] = []; say = lambda n, ok, t: out.append({"name": n, "ok": ok, "text": t}); rs_ = PA.rupees      # noqa: E731
    go = lambda ofs=offers, t=at, ww=w, **k: order(db, b.model_copy(update={"code": None, "then": "paid", **k}), ww, s, rs, ofs, t)      # noqa: E731
    base = go(); lim = base["limits"]
    if n := lim.get("leastOrder"): lo, hi = go(amount=n - 1) if n > 1 else None, go(amount=n); say("Smallest order", bool((not lo or (lo["outside"] or {}).get("why") == "least") and (hi["outside"] or {}).get("why") != "least"), f"Below ₹{rs_(n)} the order is stopped, from there on it goes")
    else: say("Smallest order", None, "No smallest order is set for this place")
    if (n := lim.get("mostMetres")) is not None and b.service != "collect": say("Longest way", bool((go(metres=n)["outside"] or {}).get("why") != "far" and (go(metres=n + 1)["outside"] or {}).get("why") == "far"), f"Up to {n / 1000:g} km it goes, one metre more is stopped")
    else: say("Longest way", None, "No longest way is set for this place")
    zoned = [r for r in rs if (r.get("scope") or {}).get("zone") and MO._live(r, at)]
    if zoned and w.get("zone"): i, o = base, go(ww={k: x for k, x in w.items() if k != "zone"}); used = {l["rule"] for l in o["lines"]}; say("Edge of the zone", not used & {r["id"] for r in zoned}, f"Inside ₹{rs_(i['total'])}, outside ₹{rs_(o['total'])}. A fee of a zone never counts outside it")
    else: say("Edge of the zone", None, "Choose a zone, and set a fee for a zone")
    dated = next((d for r in rs if MO._live(r, at) for d in r.get("days") or [] if d not in MO.DAYS), None)
    if dated: t = PA.period("day", dated)[0] + 12 * HOUR; y, z = go(t=t), go(t=t + 24 * HOUR); say("Special date", True, f"On {dated} ₹{rs_(y['total'])}, the day after ₹{rs_(z['total'])}")
    else: say("Special date", None, "No fee has a date of its own")
    coded = next((o for o in offers if o.get("code") and go(code=o["code"])["off"] + go(code=o["code"])["freeDelivery"]), None)
    if coded: old = [{**o, "until": at} if o["id"] == coded["id"] else o for o in offers]; e = go(ofs=old, code=coded["code"]); say("Code that has ended", (e["offer"] or {}).get("code") != coded["code"], f"{coded['code']} takes nothing off after its end")
    else: say("Code that has ended", None, "No running code fits this order")
    wrong = go(code="NOSUCHCODE000"); say("Wrong code", wrong["total"] == base["total"] and bool(wrong["code"]), "A code that doesn't exist changes nothing, and the buyer is told")
    for side, n in (("store", "Opening a store"), ("driver", "Beginning as a delivery person")): q = MO.to_open(rs, {**w, "side": side}, at); say(n, None if q["notSet"] else q["backIfNo"] == q["total"], "Free: nothing is asked" if not q["total"] and not q["notSet"] else "A fee is there without a price: it can't be asked" if q["notSet"] else f"₹{rs_(q['total'])}, all of it goes back when the answer is no")
    f = go(then="failed"); say("Payment that failed", not any(f[k] for k in ("paid", "back", "store", "held", "gstToPay")), "Nobody paid, nobody gets anything")
    n = b.pieces if b.amount % b.pieces == 0 else 1; a = go(then="all_back"); say("All money back", a["back"] == a["paid"] and a["store"] == 0, f"₹{rs_(a['back'])} of ₹{rs_(a['paid'])} goes back")
    if n > 1: p = MO.quote([_part(b, w)], rs, {k: x for k, x in w.items() if k not in ("store", "brand", "plan", "category")}, at, offers)["parts"][0]; parts = [MO.refund(p, {"goods": 1}, {"goods": i})["gross"] for i in range(n)]; say("Part of the money back", sum(parts) == sum(i["pay"] for i in p["items"]), f"{n} pieces sent back one by one are exactly the whole")
    else: say("Part of the money back", None, "Choose more than one piece")
    t = at + 24 * HOUR; say("Order for later", go(t=t)["total"] >= 0, f"The same order tomorrow at this hour: ₹{rs_(go(t=t)['total'])}")
    c = go(then="cancelled", hoursAfter=b.hoursAfter); say("Order called off", 0 <= c["kept"] <= c["paid"] and c["back"] + c["kept"] == c["paid"], f"₹{rs_(c['back'])} goes back, ₹{rs_(c['kept'])} stays")
    say("The sums add up", base["adds"], "Store, delivery person, GST, tax kept back and LoopVib are together what was paid"); return out


@router.get("/admin/shop/order-try")
def begin(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    from .shop_gap20 import _desk
    _desk(db, a); R = MC.ApprovalRequest
    ws = [{"id": r.id, "name": PA.FEES.get(((r.payload or {}).get("values") or {}).get("kind"), "Fee"), "said": r.summary} for r in db.scalars(select(R).where(R.target == "shop.fee", R.status == "pending").order_by(R.id.desc()).limit(50)) if (r.payload or {}).get("action") == "add"]
    return {"waiting": ws, "fees": [[k, PA.FEES[k]] for k in MO.KINDS if k in PA.FEES and k not in ("banner", "limits", "extra_most") and k not in MO.LIFT], "zones": _zones(db)}

def _zones(db: Session) -> list[list[str]]:
    from .config_resolver import zones
    return [[k, (z.get("name") or k) if isinstance(z, dict) else k] for k, z in sorted(zones(db).items())][:500]

@router.post("/admin/shop/order-try")
def try_order(b: OrderIn, ask: bool = False, a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    """ask=true: also the ready questions. A POST because of the long form; nothing is written."""
    from .shop_gap20 import _desk
    _desk(db, a); at = b.at or M.now_ms(); w, s = _where(db, b)
    from . import shop_admin as SA
    if s and not SA.where_of(db, a).covers(s.state_code, s.district): raise HTTPException(404, "There is no store with this ID")
    rs, new = _rules(db, a, b, at); offers = B.offers(db) if SA.live(db, "shopOffers") else []; out = run(db, b, w, s, rs, offers, at)
    old = run(db, b, w, s, [r for r in rs if r.get("id") != "new"], offers, at) if new else None
    return {**out, "at": at, "place": w, "new": {"name": PA.FEES.get(new["kind"], new["kind"]), "counts": any(l.get("isNew") for l in out["lines"]), "before": old["total"]} if new else None, "cases": cases(db, b, w, s, rs, offers, at) if ask and b.what == "order" else []}
