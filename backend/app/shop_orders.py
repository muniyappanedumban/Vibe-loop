"""Orders of the shop: how one is made, the only way its state changes (move), and the clock. Other parts follow in the same transaction through ON_MOVE (bill and money to the store, chat message, driver).

A part goes placed -> accepted -> packed -> picked_up -> delivered; refused, cancelled and came_back are its other ends and turns. Who may do what is in MOVES, nowhere else.
Nothing here takes money: a way to pay online is open only when vibeloop5's closed gateway part registers it in PAY, and paid() is called only from the verified payment path."""
import logging, re, secrets
from datetime import datetime, timedelta
from fastapi import HTTPException
from sqlalchemy import and_, delete, func, or_, select, text, update
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_base as B, shop_cart as C, shop_stock as K
from .crypto_store import decrypt, encrypt
from . import cancel_rules as CR, shop_admin as _SA, shop_cook as _CK, shop_slots as _SL, shop_money as MO
from .config_resolver import BASE as _BASE
from .feature_registry import META as _META

log = logging.getLogger("vibeloop.shop"); O, P, LN = S.ShopOrder, S.ShopOrderPart, S.ShopOrderLine
ON_MOVE: list = []      # f(db, order, part, from_, to): in the same transaction; from_ is "" for a new order
WORDS: list = []        # f(db, order, part, store, to) -> (title, line) instead of SAY, or None (shop_pickup: "Ready, come and collect")
SWEEPS: list = []       # f(db): run by the clock every half minute, each in its own session
PAY: dict = {}          # way -> f(db, u, order) -> what the pay page needs. Empty: every online way is closed
PAY_WAYS = (("gift", "Gift card", "shopGifts", "Pays the whole order"), ("cash", "Cash on delivery", "shopCash", "Pay when it comes"), ("upi", "UPI", "shopUpi", None), ("cards", "Card or bank", "shopCards", None), ("seller_upi", "UPI to the store", "shopUpi", "Paid straight to the store's own UPI ID"))
# (from, to) -> who: B buyer, S store, D driver, T the clock, A staff
MOVES = {("placed", "accepted"): "S", ("placed", "refused"): "S", ("placed", "cancelled"): "BTA", ("accepted", "packed"): "S", ("accepted", "cancelled"): "SBA", ("packed", "picked_up"): "DS", ("packed", "delivered"): "S", ("packed", "cancelled"): "A",
         ("picked_up", "delivered"): "DSB", ("picked_up", "came_back"): "DS", ("came_back", "packed"): "S", ("came_back", "cancelled"): "SA"}
SAY = {"accepted": ("Order accepted", "is getting your order ready"), "packed": ("Packed", "has packed your order"), "picked_up": ("On the way", "has sent your order"), "delivered": ("Delivered", "delivered your order"), "refused": ("The store can't take this order", "said no"),
       "cancelled": ("Order cancelled", "order is cancelled"), "came_back": ("Your order went back to the store", "has it again")}

def event(db: Session, s: S.ShopStore, name: str, what: dict) -> None:
    """For the store's own program, if it has one (Business API webhooks, OFF). Never the buyer's name, address or phone."""
    if s.advertiser_id:
        from .biz_webhooks import enqueue
        enqueue(db, s.advertiser_id, name, {"storeId": s.id, **what})

def _code(n: int) -> str: return f"{secrets.randbelow(10 ** n):0{n}d}"
def _number() -> str: return "LV-" + "-".join("".join(secrets.choice("23456789ABCDEFGHJKLMNPQRSTUVWXYZ") for _ in range(4)) for _ in range(2))
def store_total(o: O, p: P, first: bool) -> int:
    """What is paid at this door: the part, and once the buyer's own LoopVib fee."""
    return (p.total or 0) + (sum(c["amount"] for c in o.costs or [] if c["key"] == "fee") if first else 0)

def pay_ways(db: Session, u: M.User, stores: list[S.ShopStore] = (), amount: int = 0) -> list[dict]:
    """Only what is open now. Online is the start; cash has its own switch, places and highest amount (money_pauses.cash)."""
    from .shop_pay import cash_ok, sold
    out = []; online = sold(db, u, "shop_order")
    for k, n, part, note in PAY_WAYS:
        if not (all(B.on(db, u, part, s) for s in stores) if stores else B.on(db, u, part)): continue
        if k == "gift":
            from .shop_gift import left
            if left(db, u.id) >= amount > 0: out.append({"id": k, "name": n, "note": note, "open": True, "why": None})
            continue
        if k == "seller_upi":      # owner 21 Dec: one store with its own UPI ID, and the admin sent shop orders to the seller's UPI (pay_direct, paySellerUpi OFF)
            from .pay_direct import mode, seller_vpa
            if len(stores) == 1 and mode(db, u, "shop_order") == "seller" and seller_vpa(db, stores[0]): out.append({"id": k, "name": n, "note": note, "open": True, "why": None})
            continue
        if not (cash_ok(db, u, "delivery", amount) if k == "cash" else online): continue
        ok = k == "cash" or k in PAY; out.append({"id": k, "name": n, "note": note, "open": ok, "why": None if ok else "Not open yet"})
    return out


# ---------------------------------------------------------------- making an order
def _reply(code: str, words: str, cart: dict): return HTTPException(409, {"code": code, "message": words, "cart": cart})

def _room(db: Session, pt: dict, js: dict) -> None:
    """Orders an hour for one store (admin, Order limits). Counted under a lock, so two buyers at once can't both take the last place."""
    most = (pt.get("limits") or {}).get("perHour")
    if most is None: return
    sid = pt["store"].id; db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": f"shophour:{sid}"})
    n = db.scalar(select(func.count()).select_from(P).where(P.store_id == sid, P.at > M.now_ms() - B.HOUR, P.state.notin_(("cancelled", "refused")))) or 0
    if n >= most and _SL.on(db, pt["store"]) and pt["way"]: raise _SL.full(db, pt["store"], pt["way"], f"{pt['store'].name} has all the orders it can make this hour", js)
    if n >= most: raise _reply("full", f"{pt['store'].name} has all the orders it can make this hour. Please try again a little later", js)

IF_MISSING = ("similar", "call", "remove")
def slot_ok(db: Session, store, at: int) -> None:
    """A later order must start at one of the admin's slots: slotFirst..slotLast, every slotMin minutes, Indian time."""
    from datetime import datetime
    s = store if isinstance(store, S.ShopStore) else db.get(S.ShopStore, store)
    n, f, l = (B.rule(db, k, s) for k in ("slotMin", "slotFirst", "slotLast"))
    if None in (n, f, l): raise HTTPException(409, "Delivery slots are not set yet")
    t = datetime.fromtimestamp(at / 1000, B.IST); m = t.hour * 60 + t.minute
    if t.second or not (f <= m <= l) or (m - f) % n: raise HTTPException(422, "Choose one of the delivery slots")

MISS_RULE = {"similar": "missSimilar", "call": "missCall", "remove": "missRemove"}
def miss_ok(db: Session, u: M.User, s: S.ShopStore, k: str) -> bool:
    return B.on(db, u, "shopIfMissing", s) and B.rule(db, MISS_RULE[k], s) == 1

def slots(db: Session, s: S.ShopStore, days: int | None = None, way: str = "", lead: int = 0) -> list[dict]:
    """The next slots of a store, from one hour from now, for the buyer to choose."""
    if _SL.on(db, s): return _SL.free(db, s, way, days, lead)
    from datetime import datetime, timedelta
    n, f, l = (B.rule(db, k, s) for k in ("slotMin", "slotFirst", "slotLast"))
    if None in (n, f, l): return []
    days = B.rule(db, "slotDays", s) or 0 if days is None else days
    now = M.now_ms(); d0 = datetime.now(B.IST).replace(hour=0, minute=0, second=0, microsecond=0); out = []
    for d in range(days + 1):
        for m in range(f, l + 1, n):
            a = int((d0 + timedelta(days=d, minutes=m)).timestamp() * 1000)
            if a >= now + max(B.HOUR, lead * B.MIN): out.append({"from": a, "to": a + n * 60_000})
    return out

def make(db: Session, u: M.User, *, key: str, lines: list[dict], ways: dict, addr: S.ShopAddress | None, offer: str | None, pay_way: str, mark: str | None, no_return_ok: bool, order_way: str = "loopvib", later_at: int | None = None, call: bool = False, repeat_id: str | None = None, when: int | None = None, if_missing: str | None = None, cancel_ok: bool = False) -> O:
    """One order with a part for each store, or an error with the fresh cart. The same key gives the same order. The caller holds the cart's row and commits.
    cancel_ok: the app showed the rules for cancelling. An app from before them says nothing, and nobody is held to a rule they could not read: then all comes back, as before."""
    if o := db.scalar(select(O).where(O.buyer_id == u.id, O.key == key)): return o
    from . import shop_plan_limits as PLIM
    from .code_desk import given
    from .shop_cases import must_buy
    from .shop_order_times import rules_for
    from .shop_pay import zone_at
    must_buy(db, u); js, q, parts = C.build(db, u, lines, ways, addr, offer, order_way, later_at if later_at else when, pay_way); js["callOnArrival"] = call
    if not js["parts"]: raise HTTPException(400, "Your cart is empty")
    if q is None: raise _reply("sold_out" if any((l["problem"] or "").startswith(("Sold out", "Only ")) for p in js["parts"] for l in p["lines"]) else "closed", "Something in your cart changed. Please look again", js)
    if any(p["json"].get("limit") for p in parts.values()): raise _reply("limit", "This order is outside the limits of the shop. Please look again", js)
    for sid in sorted(parts):
        _room(db, parts[sid], js)
        if order_way == "loopvib" and not PLIM.take(db, parts[sid]["store"], "orders"): raise _reply("closed", "The store can't take new orders now", js)
        if order_way == "loopvib" and not repeat_id: _CK.check(db, parts[sid], later_at, js)      # an order that comes every week is known to the store
    if mark is not None and mark != q["seen"]: raise _reply("changed", "A price changed. Please look again", js)
    if not no_return_ok and any(p["noReturn"] for p in js["parts"]): raise _reply("no_return", "Confirm that you know which products have no return", js)
    stores = [p["store"] for p in parts.values()]; deliver = [p for p in parts.values() if p["way"] != "collect"]
    if deliver and not addr: raise _reply("no_address", "Add your address first", js)
    if any(C.adults_only(db, l["item"]) for p in parts.values() for l in p["lines"]):
        from .adult import is_known_adult
        if not is_known_adult(u): raise HTTPException(403, "Only for people aged 18 or over")
    if if_missing is not None and (if_missing not in IF_MISSING or not all(miss_ok(db, u, p["store"], if_missing) for p in parts.values())): if_missing = None   # OFF or not allowed there: not kept
    if later_at is not None:
        if not B.on(db, u, "shopLater"): raise HTTPException(404, "Not available")
        plan = {sid for sid, p in parts.items() if _SL.on(db, p["store"])}
        if len(plan) < len(parts) and not M.now_ms() + B.HOUR <= later_at <= M.now_ms() + 30 * B.DAY: raise HTTPException(422, "Choose a time between one hour and 30 days from now")
        for p in parts.values():          # owner 19 Dec, grocery: only a slot start the admin set, where shopSlots is open for that store
            if B.on(db, u, "shopSlots", p["store"]): slot_ok(db, p["store"], later_at)
        for sid in sorted(plan): _SL.take(db, parts[sid]["store"], parts[sid]["way"], later_at, js, parts[sid].get("lead", 0))
        if not all(l["item"].offered_later for p in parts.values() for l in p["lines"]): raise HTTPException(409, "Not everything in the cart can be ordered for later")
    if order_way == "store": pay_way = "store"      # agreed with the store itself
    elif not (w := next((w for w in pay_ways(db, u, stores, q["total"]) if w["id"] == pay_way), None)) or not w["open"]: raise HTTPException(409, {"code": "pay_closed", "message": "This way to pay isn't open", "cart": js})
    online = pay_way in PAY; now = M.now_ms(); number = _number()
    while db.scalar(select(O.id).where(O.number == number)): number = _number()
    zone = zone_at(db, addr.lat, addr.lng).get("zone") if deliver else next((z for p in parts.values() if (z := zone_at(db, p["store"].lat, p["store"].lng).get("zone"))), None)      # where it goes, or for collecting where the store is; it stays as it was today
    o = O(number=number, buyer_id=u.id, key=key, way=order_way, total=q["total"], costs=[{k: c[k] for k in ("key", "name", "amount", "tax", "bps", "kind", *(("stays",) if cancel_ok else ())) if k in c} for c in js["costs"]], pay_way=pay_way, pay_state="waiting" if online else "none", address=B.seal({k: v for k, v in js["address"].items() if k in ("name", "phone", "text")}) if deliver else None,
          place={"pin": addr.pin, "town": addr.town, "district": addr.district, "state": addr.state_code, "lat": addr.lat, "lng": addr.lng} if deliver else {}, call_on_arrival=call, later_at=later_at, repeat_id=repeat_id, zone_id=zone, at=now)
    db.add(o); db.flush(); quotes = {p["store"]: p for p in q["parts"]}; taken = []
    for sid, pt in parts.items():
        s, qp = pt["store"], quotes[sid]; way = pt["way"]
        p = P(order_id=o.id, store_id=sid, seller_id=s.owner_id, service=way, state_at=now, at=now, reach=next((w["note"] or "" for w in next(x for x in js["parts"] if x["store"]["id"] == sid)["ways"] if w["id"] == way), "")[:60] if way != "collect" else "", total=qp["total"], quote=qp,
              collect_code=encrypt(_code(6)) if (rl := _CK.rules(rules_for(db, u, s, way), pt, s))["collect"] else None, door_code=encrypt(_code(4)) if rl["door"] else None); db.add(p); db.flush()
        if qp.get("street"): from . import shop_street as _ST; _ST.used(db, u.id, sid, qp["street"]["run"], o.id)
        ids = [S.line_id(n) for n in range(len(pt["lines"]))]; p.quote = {**qp, **({} if cancel_ok or not qp.get("extra") else {"extra": [{k: v for k, v in l.items() if k != "stays"} for l in qp["extra"]]}), "rules": rl, **({"cancel": cr} if (cr := cancel_ok and pt["json"].get("cancelLater" if later_at else "cancel")) else {}), **({"ifMissing": if_missing} if if_missing else {}), "items": [{**x, "line": n} for x, n in zip(qp["items"], ids)]}      # so money back knows which line it is about      # line_id: the place in the cart rides in the id, lists sort by it
        for l, lid in zip(pt["lines"], ids):
            i, v = l["item"], l["variant"]; inside = [{"productId": a, "variantId": b or None, "qty": n} for a, b, n in ((c["productId"], c.get("variantId"), c["qty"]) for c in i.combo)] if i.combo else []
            db.add(LN(id=lid, part_id=p.id, product_id=i.product_id, variant_id=v.id if v else "", name=l["name"], variant=v.name if v else "", picture=(v.picture if v and v.picture else (i.pictures or [None])[0]), qty=l["qty"], price=l["price"], gst_bps=i.gst_bps, no_return=i.no_return, combo=inside))
            from . import shop_flash as _F; _F.sold(db, i.product_id, l["qty"])      # a flash sale counts its pieces down
            from . import fair_queue as _Q; _Q.used(db, u.id, i.product_id)      # and the turn in its waiting room is over
            from . import shop_bids as _BD; _BD.used(db, u.id, i.product_id, o.id)      # won in live bids
            taken += [(c["productId"], c["variantId"] or "", c["qty"] * l["qty"]) for c in inside] if inside else [(i.product_id, v.id if v else "", l["qty"])]
    for f in sorted((f["id"] for qp in quotes.values() for f in MO.used_offers(qp))):      # always in one order, so two orders never wait for each other
        if not db.execute(update(S.ShopOffer).where(S.ShopOffer.id == f, or_(S.ShopOffer.most_uses.is_(None), S.ShopOffer.used < S.ShopOffer.most_uses)).values(used=S.ShopOffer.used + 1)).rowcount: raise _reply("changed", "This offer has just ended", js)
        if (ru := db.scalar(select(S.ShopOffer.rule).where(S.ShopOffer.id == f))) and ru.get("budget") and given(db, [f]).get(f, 0) > ru["budget"]: raise _reply("changed", "This offer has just ended", js)      # this order is in the sum; the row is locked
        if B.used_up(db, u.id, [x for x in B.offers(db) if x["id"] == f], but=o.id): raise _reply("changed", "You have already used this offer", js)      # counted again behind the lock of the line above: a second order at the same moment waits there
    h = K.key_of(u.id, key)
    try: K.hold(db, u, h, taken, B.setting(db, "holdMin"))
    except HTTPException as e: raise _reply("sold_out", e.detail["message"], js) from None
    db.flush()
    if B.on(db, u, "leadDoors"): from . import shop_doors as _D; _D.ordered(db, u, o, [(p, parts[p.store_id]["store"]) for p in parts_of(db, o)])      # where they came from (OFF)
    if not online: _begin(db, o, h)
    return o

def parts_of(db: Session, o: O) -> list[P]: return list(db.scalars(select(P).where(P.order_id == o.id).order_by(P.at, P.id)))

def _begin(db: Session, o: O, hold_key: str) -> None:
    """From here on the stores see it: the stock is sold, the time to answer runs."""
    K.use(db, hold_key, o.id); now = M.now_ms()
    for p in parts_of(db, o):
        s = db.get(S.ShopStore, p.store_id); p.report_days = B.rule(db, "reportDays", s)
        p.state_at = now; p.answer_by = now + (B.rule(db, "answerQuickMin", s) * B.MIN if p.service == "quick" and not o.later_at else B.rule(db, "answerStandardH", s) * B.HOUR); p.steps = [{"to": "placed", "at": now, "who": "B", "by": o.buyer_id}]
        cnt = sum(db.scalars(select(LN.qty).where(LN.part_id == p.id)))
        for uid in B.people_of(db, s, "orders"): B.tell(db, uid, "New order", f"{o.number}: {cnt} {'product' if cnt == 1 else 'products'}", "ShopStoreOrders", s.id)
        event(db, s, "shop.order.placed", {"partId": p.id, "number": o.number, "service": p.service, "total": p.total})
        for f in ON_MOVE: f(db, o, p, "", "placed")
    db.flush()

def paid(db: Session, order_id: str, pay_order_id: str) -> bool:
    """Only from the verified payment path. False: the pieces were gone when the money came, so all of it must go back (pay_state back_all). Safe to call twice."""
    o = db.scalar(select(O).where(O.id == order_id).with_for_update().execution_options(populate_existing=True))
    if not o: raise HTTPException(404, "Not found")
    if o.pay_state in ("paid", "back_all", "back_part"): return o.pay_state == "paid"
    h = K.key_of(o.buyer_id, o.key); u = db.get(M.User, o.buyer_id); o.pay_order_id = pay_order_id; ps = parts_of(db, o)
    ls = [(c["productId"], c["variantId"] or "", c["qty"] * l.qty) if c else (l.product_id, l.variant_id, l.qty) for l in db.scalars(select(LN).where(LN.part_id.in_([p.id for p in ps]))) for c in (l.combo or [None])]
    try:
        with db.begin_nested(): K.hold(db, u, h, ls, 1)      # the hold may have ended while the bank was thinking
    except HTTPException:
        o.pay_state = "back_all"
        for p in ps:
            p.state, p.state_at, p.door_code, p.collect_code = "cancelled", M.now_ms(), None, None
            for f in MO.used_offers(p.quote): db.execute(update(S.ShopOffer).where(S.ShopOffer.id == f["id"], S.ShopOffer.used > 0).values(used=S.ShopOffer.used - 1))
        B.tell(db, o.buyer_id, "Sold out while you paid", "All of your money goes back.", "ShopOrder", o.id); db.flush(); return False
    o.pay_state = "paid"; _begin(db, o, h); return True

def failed(db: Session, order_id: str) -> None:
    o = db.scalar(select(O).where(O.id == order_id).with_for_update().execution_options(populate_existing=True))
    if not o or o.pay_state != "waiting": return
    o.pay_state = "failed"; K.free(db, K.key_of(o.buyer_id, o.key))
    for p in parts_of(db, o):
        p.state, p.state_at = "cancelled", M.now_ms()
        for f in MO.used_offers(p.quote): db.execute(update(S.ShopOffer).where(S.ShopOffer.id == f["id"], S.ShopOffer.used > 0).values(used=S.ShopOffer.used - 1))
    db.flush()


# ---------------------------------------------------------------- the only way a state changes
def move(db: Session, part_id: str, to: str, by: str, who: str, why: str = "", key: str = "") -> P:
    """by: the person's id. who: B, S, D, T or A. The same step again gives the part as it is. The caller checks that `by` may act for `who`, and commits."""
    p = db.scalar(select(P).where(P.id == part_id).with_for_update().execution_options(populate_existing=True)); o = db.get(O, p.order_id) if p else None
    if not p: raise HTTPException(404, "Not found")
    if p.state == to: return p
    frm = p.state
    if who not in MOVES.get((frm, to), "") or o.pay_state in ("waiting", "failed") or o.way == "outside": raise HTTPException(409, "This can't be done now. Open the order again to see what can")
    s = db.get(S.ShopStore, p.store_id)
    if (frm, to) == ("packed", "delivered") and p.service != "collect": raise HTTPException(409, "Say first that it is on the way")
    if (frm, to) == ("packed", "picked_up") and who == "S" and p.service == "collect": raise HTTPException(409, "The buyer collects this one")
    if (frm, to) == ("accepted", "cancelled") and who == "B" and not may_cancel(o, p, s): raise HTTPException(409, "The store has accepted it. Ask the store to cancel")
    if (to in ("refused", "came_back") or (to == "cancelled" and who in "SA")) and len(why.strip()) < 3: raise HTTPException(422, "Say why")
    now = M.now_ms(); p.state, p.state_at, p.answer_by = to, now, None; p.steps = [*(p.steps or []), {"to": to, "at": now, "who": who, "by": by, **({"why": why.strip()[:300]} if why.strip() else {})}]
    if to in ("refused", "cancelled"):
        K.give_back(db, o.id, p.store_id)
        for f in MO.used_offers(p.quote) if frm == "placed" else []: db.execute(update(S.ShopOffer).where(S.ShopOffer.id == f["id"], S.ShopOffer.used > 0).values(used=S.ShopOffer.used - 1))
    if to == "delivered":
        for l in db.scalars(select(LN).where(LN.part_id == p.id)): db.execute(update(S.ShopItem).where(S.ShopItem.product_id == l.product_id).values(sold=S.ShopItem.sold + l.qty))
    if to in S.OVER: p.door_code = p.collect_code = None
    if who != "D": _driver(db, o, p, s, frm, to)
    for f in ON_MOVE: f(db, o, p, frm, to)
    title, line = next((x for f in WORDS if (x := f(db, o, p, s, to))), SAY[to])
    if who != "B": B.tell(db, o.buyer_id, title, f"{o.number}: {s.name} {line}" + (f". {why.strip()}" if why.strip() and who in "SA" else "") if to != "cancelled" else f"{o.number} from {s.name}" + (". The store didn't answer in time" if who == "T" else f". {why.strip()}"), "ShopOrder", o.id)
    if who in "BTA":
        for uid in B.people_of(db, s, "orders"): B.tell(db, uid, title, o.number + (". It wasn't answered in time" if who == "T" else ""), "ShopStoreOrders", s.id)
    event(db, s, "shop.order.moved", {"partId": p.id, "number": o.number, "state": to}); db.flush(); return p

# ---------------------------------------------------------------- asking to cancel (vibeloop8 UX, shopCancelAsk OFF)
_SA.PARTS.setdefault("shopCancelAsk", ("Ask to cancel", "After the store said yes, a buyer may ask to cancel. The order says “Cancellation asked” until the store says yes or no.", "Extras"))
_BASE["features"].setdefault("shopCancelAsk", False); _META.setdefault("shopCancelAsk", ("core", "vibeloop8", "normal", [_SA.MASTER]))
ASK = "shop_cancel_ask"      # KV, key = the part: {at, why, state: asked | yes | no, answer, answeredAt}. Once per part: a "no" is the store's answer

def asked(db: Session, pid: str) -> dict | None:
    r = db.get(M.KV, (ASK, pid)); return dict(r.value) if r and isinstance(r.value, dict) and r.value.get("state") else None

def ask_json(v: dict | None) -> dict | None: return {k: v.get(k) for k in ("state", "at", "why", "answer", "answeredAt")} if v else None

def may_cancel(o: O, p: P, s: S.ShopStore) -> bool: return o.way != "outside" and (p.state == "placed" or (p.state == "accepted" and bool((s.settings or {}).get("cancelAfterYes"))) or CR.part_may(p))

def ask_cancel(db: Session, o: O, pid: str, u: M.User, why: str) -> None:
    """The buyer asks; the store answers. Nothing changes until it does. The caller commits."""
    from .kvutil import kv_lock
    p = db.scalar(select(P).where(P.id == pid).with_for_update().execution_options(populate_existing=True)); s = db.get(S.ShopStore, p.store_id)
    if not B.on(db, u, "shopCancelAsk", s): raise HTTPException(404, "Not available")
    r = kv_lock(db, ASK, p.id, {}); v = r.value or {}
    if v.get("state") == "asked": return      # the same tap again
    if v.get("state"): raise HTTPException(409, "You asked already, and the store answered")
    if o.way == "outside" or p.state != "accepted": raise HTTPException(409, "This can't be asked now. Open the order again to see what can")
    if may_cancel(o, p, s): raise HTTPException(409, "You can cancel it yourself")
    r.value = {"at": M.now_ms(), "why": why.strip()[:300], "state": "asked"}
    for uid in B.people_of(db, s, "orders"): B.tell(db, uid, "A buyer asks to cancel", f"{o.number}. Say yes or no", "ShopStoreOrders", s.id)
    db.flush()

def answer_cancel(db: Session, s: S.ShopStore, o: O, p: P, u: M.User, yes: bool, why: str) -> None:
    """The store's yes cancels the part, and the money goes back as for any cancel (shop_pay.on_move). Its no keeps the order going. The caller commits."""
    from .kvutil import kv_lock
    if not B.on(db, u, "shopCancelAsk", s): raise HTTPException(404, "Not available")
    r = kv_lock(db, ASK, p.id, {}); v = dict(r.value or {})
    if v.get("state") in ("yes", "no") and v["state"] == ("yes" if yes else "no"): return
    if v.get("state") != "asked" or p.state != "accepted": raise HTTPException(409, "There is nothing to answer now. Open the order again")
    if not yes and len(why.strip()) < 3: raise HTTPException(422, "Say why")
    v |= {"state": "yes" if yes else "no", "answer": why.strip()[:300], "answeredAt": M.now_ms()}; r.value = v
    if yes: move(db, p.id, "cancelled", u.id, "S", why.strip() or "The buyer asked to cancel")
    else: B.tell(db, o.buyer_id, "The store can't cancel it", f"{o.number}: {s.name}. {why.strip()}", "ShopOrder", o.id)
    db.flush()

def _driver(db: Session, o: O, p: P, s: S.ShopStore, frm: str, to: str) -> None:
    """vibeloop6's jobs: one for a packed part that LoopVib's people bring, gone when the part ends."""
    try: from . import shop_drivers as D
    except ImportError: return
    if to == "packed" and p.service in ("quick", "standard") and not s.self_delivery and frm == "accepted":
        a = B.unseal(o.address); pl = o.place or {}; first = parts_of(db, o)[0].id == p.id
        from .shop_pay import driver_pay, zone_at
        pay = driver_pay(db, where={"store": s.id, "state": s.state_code, "city": s.district, "pin": s.pin, "category": s.kind, "service": p.service, **zone_at(db, s.lat, s.lng)}, km=B.km(s.lat, s.lng, pl.get("lat"), pl.get("lng")), goods=(p.quote or {}).get("goods") or 0)
        D.make_job(db, order_ref=p.id, pay_paise=pay, work="food" if s.kind == "food" else "stores", from_name=s.name, from_addr=s.address, from_at=(s.lat, s.lng), from_pin=s.pin, to_area=" ".join(x for x in (pl.get("town"), pl.get("pin")) if x), to={"name": a.get("name", ""), "address": a.get("text", ""), "wishes": {"call": o.call_on_arrival}},
                   to_at=(pl.get("lat"), pl.get("lng")), store_id=s.id, sender_id=s.owner_id, buyer_id=o.buyer_id, cash_paise=store_total(o, p, first) if o.pay_way == "cash" else 0, code=decrypt(p.door_code) if p.door_code else "", street=((p.quote or {}).get("street") or {}).get("run"))
    elif to in ("cancelled", "refused"): D.cancel_job(db, p.id)

def on_job(db: Session, job, old: str = "") -> None:
    """vibeloop6's ON_STEP: the part follows its job. A step that doesn't fit any more is left to staff, never an error for the driver."""
    to = {"picked": "picked_up", "delivered": "delivered", "came_back": "came_back"}.get(job.state)
    if not to or not db.get(P, job.order_ref): return
    from .shop_drivers import fail_words
    try: move(db, job.order_ref, to, job.driver_id or "", "D", (fail_words(job.home) or "Nobody could take it") if to == "came_back" else "")
    except HTTPException: log.warning("shop: job %s is %s, its part could not follow", job.id, job.state)

def proof(db: Session, part_id: str, step: str, urls: list[str], u: M.User) -> None:
    for x in B.private_files(db, u, urls, 6, part_id): db.add(S.ShopProof(part_id=part_id, by_id=u.id, step=step, media_url=x))
    db.flush()


# ---------------------------------------------------------------- what is shown
COOKS = re.compile(r"food|kitchen|restaurant|cafe|bakery|sweet", re.I)      # a store whose kind says that it cooks
class Around:
    """What lies around these parts, asked once for the whole list: lines, stores and their owners, drivers, the last problem, photos."""
    def __init__(self, db: Session, ps: list[P], me: M.User):
        from .models_shop_drivers import LIVE, ShopDriver, ShopJob
        ids = [p.id for p in ps]; self.lines: dict = {}; self.photos: dict = {}
        self.stores = {s.id: s for s in db.scalars(select(S.ShopStore).where(S.ShopStore.id.in_({p.store_id for p in ps})))}
        for l in db.scalars(select(LN).where(LN.part_id.in_(ids)).order_by(LN.id)): self.lines.setdefault(l.part_id, []).append(l)      # by id = the cart's order (models_shop.line_id)
        for x in db.scalars(select(S.ShopProof).where(S.ShopProof.part_id.in_(ids), S.ShopProof.gone_at.is_(None)).order_by(S.ShopProof.at)): self.photos.setdefault(x.part_id, []).append(x)
        self.jobs = {j.order_ref: j for j in db.scalars(select(ShopJob).where(ShopJob.order_ref.in_(ids), ShopJob.state.in_(LIVE)))}
        self.problems = {x.part_id: x for x in db.scalars(select(S.ShopProblem).where(S.ShopProblem.part_id.in_(ids)).order_by(S.ShopProblem.at))}      # the last one stays
        want = {s.owner_id for s in self.stores.values()} | {j.driver_id for j in self.jobs.values() if j.driver_id}
        self.people = {u.id: u for u in db.scalars(select(M.User).where(M.User.id.in_(want)))}      # held here, so db.get() finds them without asking
        from . import shop_order_times as OT
        self.times = {i for i, s in self.stores.items() if B.on(db, me, "shopTimesShown", s)}; self.steps = {i for i, s in self.stores.items() if B.on(db, me, _CK.STEPS, s)}; self.cook = OT.cooks(db, [p.id for p in ps if p.store_id in self.times | self.steps and p.state == "accepted"])
        self.vehicles = dict(db.execute(select(ShopDriver.user_id, ShopDriver.vehicle).where(ShopDriver.user_id.in_([j.driver_id for j in self.jobs.values() if j.driver_id]))).all()) if self.times else {}
        self.away = {i: B.seller_gone(db, me, s) for i, s in self.stores.items()}
        self.refunds = B.on(db, me, "shopRefundSteps")      # vibeloop8 UX: money back step by step (shop_pay.refund_steps)
        from .realtime import feature
        self.fails = feature(db, me, "shopFailReasons") is True      # vibeloop8 UX: the buyer reads why the driver brought it back
        self.warm = feature(db, me, "warmClock") is True      # live engine: only the parts of a kitchen get the clock
        self.asks = {r.key: dict(r.value) for r in db.scalars(select(M.KV).where(M.KV.ns == ASK, M.KV.key.in_(ids or [""])))} if B.on(db, me, "shopCancelAsk") else None

def part_json(db: Session, o: O, p: P, me: M.User, a: Around) -> dict:
    """The buyer's view. Codes only while they are needed."""
    from .leaving import gone_for
    from .shop_order_times import needs, of_part
    from .shop_order_split import packets_of
    from .shop_pay import refund_steps, told
    lines = a.lines.get(p.id, []); s = a.stores[p.store_id]; j = a.jobs.get(p.id); d = a.people.get(j.driver_id) if j and j.driver_id else None; pr = a.problems.get(p.id)
    since = p.state_at if p.state == "delivered" else None; late = since is not None and M.now_ms() > since + (p.report_days or B.rule(db, "reportDays", s)) * B.DAY; away = a.away[s.id]
    tm = of_part(o, p, s, j, a.vehicles.get(j.driver_id) if j else None, a.cook.get(p.id)) if s.id in a.times and o.way != "outside" else None; there = tm["arrive"]["about"] if tm else None
    return {"id": p.id, "store": {"id": s.id, "name": s.name, "chat": None if away else s.owner_id, "lat": s.lat, "lng": s.lng, **({"food": True} if getattr(a, "warm", False) and COOKS.search(s.kind or "") else {})}, "state": p.state, "service": p.service, "reach": p.reach or None, "total": p.total or 0, "answerBy": p.answer_by,
            "lines": [{"id": l.id, "productId": l.product_id, "variantId": l.variant_id or None, "name": l.name, "variant": l.variant or None, "picture": l.picture, "qty": l.qty, "price": l.price, "canReview": p.state == "delivered" and not l.review_id} for l in lines],
            "steps": [{"state": x["to"], "at": x["at"], **({"why": x["why"]} if x.get("why") and (x["who"] in "SA" or (x["who"] == "D" and x["to"] == "came_back" and getattr(a, "fails", False))) else {})} for x in p.steps or []], "collect": {"code": decrypt(p.collect_code), "until": None} if p.collect_code and p.state in ("accepted", "packed") else None,
            "driver": {"name": d.name.split(" ")[0], "minutes": max(1, round((there - M.now_ms()) / B.MIN)) if there and p.state == "picked_up" else None} if d and not gone_for(me, d) else None, "doorCode": decrypt(p.door_code) if p.door_code and p.state in ("packed", "picked_up") else None,
            "missing": dict((p.quote or {}).get("missing") or {}),      # gap part 9 quickStore: lines the store could not find, and a swap to answer
            **packets_of(db, p),
            "canCancel": may_cancel(o, p, s), **({"cancel": CR.preview(db, o, p)} if may_cancel(o, p, s) else {}), "canReport": o.way != "outside" and p.state == "delivered" and not late and (pr is None or pr.state in ("refused", "agreed")), "hasBill": bool(p.bill_no), "times": tm, "needs": {**needs(p), "handover": False},
            **({"making": {"from": k["from"], "ready": k.get("ready")}} if p.state == "accepted" and s.id in getattr(a, "steps", ()) and (k := a.cook.get(p.id) or {}).get("from") else {}),      # shopCookSteps: the kitchen has started
            "problem": {"id": pr.id, "what": pr.what, "state": pr.state, "answer": pr.answer or None, "at": pr.at, **told(db, pr)} if pr else None, "photos": [{"step": x.step, "url": B.shown(db, me, x.media_url), "at": x.at} for x in a.photos.get(p.id, [])],
            **({"refunds": refund_steps(db, p.id)} if getattr(a, "refunds", False) and o.way == "loopvib" else {}),
            **({"cancelAsk": ask_json(a.asks.get(p.id)), "canAskCancel": o.way != "outside" and p.state == "accepted" and p.id not in a.asks and not may_cancel(o, p, s) and B.on(db, me, "shopCancelAsk", s)} if getattr(a, "asks", None) is not None else {})}

def orders_json(db: Session, os: list[O], me: M.User) -> list[dict]:
    if not os: return []
    ps = list(db.scalars(select(P).where(P.order_id.in_([o.id for o in os])).order_by(P.at, P.id))); a = Around(db, ps, me); of: dict = {}
    for p in ps: of.setdefault(p.order_id, []).append(p)
    return [_order_json(db, o, me, of.get(o.id, []), a) for o in os]

def order_json(db: Session, o: O, me: M.User) -> dict: return orders_json(db, [o], me)[0]

def _order_json(db: Session, o: O, me: M.User, ps: list[P], a: Around) -> dict:
    return {"id": o.id, "number": o.number, "at": o.at, "way": o.way, "payWay": o.pay_way, "payState": o.pay_state, "payOrderId": o.pay_order_id if o.pay_state == "waiting" else None, "total": o.total or 0, "costs": o.costs, "address": {"id": "", "label": "", **B.unseal(o.address), "pin": (o.place or {}).get("pin", ""), "lat": (o.place or {}).get("lat"), "lng": (o.place or {}).get("lng")} if o.address else None,
            "url": o.url, "laterAt": o.later_at, "callOnArrival": o.call_on_arrival, "parts": [part_json(db, o, p, me, a) for p in ps]}

def chat_order(v: dict, name: str) -> dict:
    """An order from before the shop (the cart in a business chat): shown in the same list, changed in its chat."""
    st = {"new": "placed", "accepted": "accepted", "packed": "packed", "ready": "packed", "sent": "picked_up", "out": "picked_up", "delivered": "delivered", "done": "delivered", "declined": "refused", "refused": "refused", "cancelled": "cancelled"}.get(v.get("status"), "accepted")
    return {"id": f"biz-{v['id']}", "number": v["id"][-8:].upper(), "at": v["at"], "way": "store", "payWay": "store", "payState": "none", "total": v["total"], "costs": [{"key": "goods", "name": "Products", "amount": v["total"]}], "address": None, "url": None, "convId": v.get("conv"), "laterAt": None, "callOnArrival": False,
            "parts": [{"id": v["id"], "store": {"id": "", "name": name, "chat": v["shop"], "lat": None, "lng": None}, "state": st, "service": "standard", "reach": None, "total": v["total"], "answerBy": None, "steps": [{"state": "placed", "at": v["at"]}], "collect": None, "driver": None, "doorCode": None, "canCancel": False, "canReport": False, "hasBill": False, "problem": None, "photos": [],
                       "lines": [{"id": "", "productId": x.get("productId") or x.get("id") or "", "name": x.get("title", ""), "variant": x.get("variant"), "picture": x.get("picture"), "qty": x["qty"], "price": x.get("price", 0), "canReview": False} for x in v["items"]]}]}


# ---------------------------------------------------------------- every day or week
def next_time(every: str, days: list[int], minute: int, after: int) -> int:
    """The first time after `after`, in India's time. days: 0 Monday … 6 Sunday."""
    t = datetime.fromtimestamp(after / 1000, B.IST); base = t.replace(hour=0, minute=0, second=0, microsecond=0)
    for k in range(9):
        d = base + timedelta(days=k); at = int(d.timestamp() * 1000) + minute * B.MIN
        if at > after and (every == "day" or d.weekday() in days): return at
    raise HTTPException(422, "Choose a day of the week")

def run_repeat(db: Session, r: S.ShopRepeat) -> None:
    """A new order with today's price. Dearer than the last yes, or something is missing: the person is asked, nothing is bought."""
    from .leaving import gone_for
    u = db.get(M.User, r.user_id); due = r.next_at; r.next_at = next_time(r.every, r.days or [], r.minute, max(due, M.now_ms()))
    if gone_for(None, u): r.state = "ended"; return
    if not B.on(db, u, "shopRepeat"): return      # switched off: it waits, nothing is lost
    lines = [{"productId": x["productId"], "variantId": x.get("variantId") or "", "qty": x["qty"], "id": ""} for x in r.lines]; a = db.get(S.ShopAddress, r.address_id) if r.address_id else None
    if not a: r.state = "paused"; B.tell(db, u.id, "Your repeat order waits for you", "Choose an address first.", "ShopRepeats", r.id); return
    s0 = db.scalar(select(S.ShopStore).join(S.ShopItem, S.ShopItem.store_id == S.ShopStore.id).where(S.ShopItem.product_id == lines[0]["productId"])); op = B.open_now(s0) if s0 else {}; when = op.get("opensAt") if not op.get("open") else None      # the store packs it when it opens
    js, q, parts = C.build(db, u, lines, {}, a, None, when=when); ways = {sid: r.service for sid in parts}
    if set(ways) != {p["store"]["id"] for p in js["parts"] if p["way"] == r.service}: js, q, parts = C.build(db, u, lines, ways, a, None, when=when)
    dear = [l["name"] for p in js["parts"] for l in p["lines"] if l["price"] > next((x["price"] for x in r.lines if x["productId"] == l["productId"] and (x.get("variantId") or None) == l["variantId"]), 0)]
    if q is None or dear:
        r.state = "paused"; B.tell(db, u.id, "Your repeat order waits for you", f"The price of {dear[0]} changed. Say yes to go on." if dear else "Something in it can't be bought today. Have a look.", "ShopRepeats", r.id); return
    try:
        from .routes_trust import assert_not_restricted
        assert_not_restricted(u)
        with db.begin_nested(): make(db, u, key=f"rep-{r.id}-{due}", lines=lines, ways=ways, addr=a, offer=None, pay_way="cash", mark=None, no_return_ok=True, repeat_id=r.id, when=when)
    except HTTPException: r.state = "paused"; B.tell(db, u.id, "Your repeat order waits for you", "It couldn't be placed today. Have a look.", "ShopRepeats", r.id)


# ---------------------------------------------------------------- "tell me when it is back"
def _wants(db: Session, u: M.User) -> bool:
    """The person's own choice on My shop settings (vibeloop8's shop_me)."""
    try: from .shop_me import wants
    except ImportError: return True
    return wants(db, u, "back")
def tell_back(db: Session) -> int:
    """One notification when it can be bought again and the store is open; then the row is gone. Asked by the clock, so every way stock comes back counts."""
    T, I, K_ = S.ShopTell, S.ShopItem, S.ShopStock; now = M.now_ms(); db.execute(delete(T).where(T.until < now)); db.commit()
    opened = {s.id: s for s in db.scalars(select(S.ShopStore).where(S.ShopStore.id.in_(select(T.store_id).distinct()), S.ShopStore.state == "open")) if B.open_now(s, now)["open"]}
    if not opened: return 0
    from .shop_more import not_yet, rows as _more
    rowed = select(K_.id).where(K_.product_id == T.product_id, or_(T.variant_id == "", K_.variant_id == T.variant_id)); there = or_(T.product_id == "", and_(select(I.product_id).where(I.product_id == T.product_id, I.state == "live").exists(), or_(rowed.where(K_.on_hand > K_.held).exists(), ~rowed.exists())))
    n = 0
    for t in list(db.scalars(select(T).where(T.store_id.in_(opened), there, T.product_id.not_in(not_yet(db, now))).order_by(T.at).limit(500).with_for_update(skip_locked=True))):
        u, s = db.get(M.User, t.user_id), opened[t.store_id]; p = db.get(M.Product, t.product_id) if t.product_id else None; db.delete(t)
        if _wants(db, u) and B.on(db, u, "shopBack") and not B.seller_gone(db, u, s): B.tell(db, u.id, ("You can buy it now" if _more(db, [p.id]).get(p.id, {}).get("from") else "It is back") if p else "The store is open", f"{p.title}, {s.name}" if p else s.name, "ShopProduct" if p else "ShopStorePage", p.id if p else s.id); n += 1
    db.commit(); return n


# ---------------------------------------------------------------- the clock
def sweep(db: Session) -> dict:
    """Every half minute. Each order in its own transaction, so one that fails never stops the others."""
    now = M.now_ms(); n = {"holds": K.sweep(db), "unpaid": 0, "unanswered": 0, "repeats": 0, "told": tell_back(db)}; limit = B.setting(db, "holdMin") * B.MIN + 30 * B.MIN
    def each(ids, f, name):
        for i in ids:
            try: f(i); db.commit(); n[name] += 1
            except HTTPException: db.rollback()
            except Exception: db.rollback(); log.exception("shop clock: %s %s", name, i)
    each(list(db.scalars(select(O.id).where(O.pay_state == "waiting", O.at < now - limit).limit(200))), lambda i: failed(db, i), "unpaid")      # money that still comes later: paid() asks the stock again or gives all of it back
    late = list(db.scalars(select(P.id).join(O, O.id == P.order_id).where(P.state == "placed", P.answer_by < now, O.pay_state.in_(("none", "paid"))).limit(200)))
    quick = [p.id for p, s in db.execute(select(P, S.ShopStore).join(O, O.id == P.order_id).join(S.ShopStore, S.ShopStore.id == P.store_id).where(P.state == "placed", P.service == "quick", P.answer_by >= now, O.later_at.is_(None), O.pay_state.in_(("none", "paid"))).limit(500)) if not B.open_now(s, now)["open"]]
    each([*late, *quick], lambda i: move(db, i, "cancelled", "", "T"), "unanswered")
    def rep(i):
        if r := db.scalar(select(S.ShopRepeat).where(S.ShopRepeat.id == i, S.ShopRepeat.state == "on", S.ShopRepeat.next_at <= now).with_for_update(skip_locked=True).execution_options(populate_existing=True)): run_repeat(db, r)
    each(list(db.scalars(select(S.ShopRepeat.id).where(S.ShopRepeat.state == "on", S.ShopRepeat.next_at <= now).limit(200))), rep, "repeats")
    return n

SWEEPS.append(_CK.sweep)
from .shop_street import sweep as _street_sweep  # noqa: E402
SWEEPS.append(_street_sweep)
from .shop_doors import sweep as _door_sweep  # noqa: E402
SWEEPS.append(_door_sweep)
def loop(stop) -> None:
    from .db import SessionLocal
    from .shop_needs import sweep as papers
    from .shop_trial import sweep as trials
    n = 0
    while not stop.wait(30):
        try:
            with SessionLocal() as db:
                sweep(db); n += 1
                if n % 30 == 1: papers(db); trials(db)      # every 15 minutes
            if n % 30 == 2:
                from . import paper_keep, shop_pantry
                with SessionLocal() as db: shop_pantry.sweep(db); paper_keep.sweep(db); db.commit()
            for f in SWEEPS:
                try:
                    with SessionLocal() as db: f(db)
                except Exception: log.exception("shop clock: %s", f.__module__)
            from .shop_book import sweep as book_sweep
            with SessionLocal() as db: book_sweep(db)
            from .mobility import sweep as travel_sweep
            with SessionLocal() as db: travel_sweep(db)
            from .shop_ask import sweep as ask_sweep
            with SessionLocal() as db: ask_sweep(db)
            from .shop_cart_remind import sweep as cart_sweep
            with SessionLocal() as db: cart_sweep(db)
            from .city_jobs import sweep as giving_sweep      # vibeloop15: giving deliveries by itself, in rounds, early (all OFF)
            with SessionLocal() as db: giving_sweep(db)
            from .lift import sweep as lift_sweep
            with SessionLocal() as db: lift_sweep(db)
            from .lift_chat import alerts as lift_alerts
            with SessionLocal() as db: lift_alerts(db)
            from .bookings_all import sweep as booking_sweep
            with SessionLocal() as db: booking_sweep(db)
        except Exception: log.exception("shop clock")
