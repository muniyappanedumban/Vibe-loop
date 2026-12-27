"""Kitchen times and big orders (owner 27 Dec, booking list C7; all OFF). The kitchen's own screen stays in shop_store_tools; the times of an order stay in shop_order_times.

  shopDishTimes   the store says how many minutes a dish takes (KV shop_more: makeMin). The longest one in an order is what its times are counted with, and a later order can't be sooner.
                  A kitchen that says how many dishes it can make at once takes no more orders for now than that.
  shopBigOrders   from so many pieces an order needs notice: it is ordered for a later time, with the store's hours to prepare
  shopCookSteps   the buyer sees when the kitchen starts and when it is ready; buyer and store are told once when it runs late
  shopCookFirst   the kitchen puts one order first
The limits: the admin's under All times, the store's own in settings.kitchen {most, bigFrom, bigHours}. Nothing set = no limit. What an order was made with stays with it."""
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_slots as SL, shop_times as T
from .config_resolver import BASE
from .feature_registry import META

TIME, BIG, STEPS, FIRST = "shopDishTimes", "shopBigOrders", "shopCookSteps", "shopCookFirst"; COOK = "shopcook"; O, P, LN = S.ShopOrder, S.ShopOrderPart, S.ShopOrderLine
PARTS = {TIME: ("Time to make a dish", "A store says how long each dish takes and how many it can make at once. Order times follow it.", "Who sells", []),
         BIG: ("Notice for big orders", "From a number of pieces an order needs some hours of notice, so the kitchen can prepare.", "Ways to buy", ["shopLater"]),
         STEPS: ("Being made, seen by the buyer", "The buyer sees when the kitchen starts and when it is ready, and is told once if it runs late.", "Extras", ["shopKitchen"]),
         FIRST: ("Put an order first", "The kitchen marks one order to be made before the others.", "Who sells", ["shopKitchen"])}
for _k, (_n, _l, _g, _needs) in PARTS.items(): SA.PARTS.setdefault(_k, (_n, _l, _g)); BASE["features"].setdefault(_k, False); META.setdefault(_k, ("core", "vibeloop4", "normal", [SA.MASTER, *_needs]))
T.TIMES.update({"cookMost": (None, 1, 100_000, "count", "Most dishes one kitchen makes at once", "Orders"), "bigFrom": (None, 2, 100_000, "count", "A big order starts at so many pieces", "Orders"),
                "bigHours": (24, 1, 720, "hours", "Notice for a big order", "Orders"), "cookLateMin": (10, 1, 240, "min", "Order runs late: buyer and store are told after", "Orders")})

def own(s: S.ShopStore) -> dict: k = (s.settings or {}).get("kitchen"); return k if isinstance(k, dict) else {}
def most(db: Session, s: S.ShopStore) -> int | None:
    """The smaller of the store's number and the admin's."""
    return min((n for n in (own(s).get("most"), B.rule(db, "cookMost", s)) if n), default=None)
def big(db: Session, s: S.ShopStore) -> dict | None:
    """{from, hours}: the store's own number, else the admin's; the longer notice counts."""
    n = own(s).get("bigFrom") or B.rule(db, "bigFrom", s); return {"from": n, "hours": own(s).get("bigHours") or B.rule(db, "bigHours", s) or 24} if n else None

def minutes(db: Session, items: list[S.ShopItem], more: dict | None = None) -> int | None:
    """The longest dish, also inside a set. None: the store said nothing about any of them."""
    from .shop_more import rows
    ids = {i.product_id for i in items} | {c["productId"] for i in items for c in i.combo or []}; have = {k: v for k, v in (more or {}).items() if k in ids}
    if left := ids - have.keys(): have |= rows(db, left)
    return max((v["makeMin"] for v in have.values() if v.get("makeMin")), default=None)

def for_cart(L, s: S.ShopStore, pt: dict) -> None:
    """Into the part: make (minutes), lead (minutes before it can be there at all), and the same for the buyer."""
    n = sum(l["qty"] for l in pt["lines"]); pt["make"] = minutes(L.db, [l["item"] for l in pt["lines"]], L.more) if pt["lines"] and L.on(TIME, s) else None
    b = big(L.db, s) if L.on(BIG, s) else None; b = b if b and n >= b["from"] else None; pt["big"] = b
    pt["lead"] = max(pt["make"] or 0, b["hours"] * 60 if b else 0)
    if pt["make"]: pt["json"]["makeMin"] = pt["make"]
    if b: pt["json"]["big"] = {**b, "ready": L.now + b["hours"] * B.HOUR}

def lead(db: Session, u: M.User, s: S.ShopStore) -> int:
    """For the times to choose from: what this person has in the cart from this store."""
    from . import shop_cart as C
    if not (B.on(db, u, TIME, s) or B.on(db, u, BIG, s)): return 0
    a = C.address_of(db, u, C.cart_of(db, u).address_id); pt = C.build(db, u, C.lines_of(db, u), {}, a, None)[2].get(s.id); return pt.get("lead", 0) if pt else 0

def rules(rl: dict, pt: dict, s: S.ShopStore) -> dict:
    """The times this order is counted with: the dish's own minutes instead of the store's usual ones."""
    m = pt.get("make")
    if not m: return rl
    return {**rl, "make": m, "pack": m + ((s.settings or {}).get("busyMin") or 0) if pt["way"] in ("quick", "collect") else max(rl["pack"] or 0, m)}

def _making(db: Session, sid: str) -> int:
    ready = select(M.KV.key).where(M.KV.ns == COOK, M.KV.value["ready"].as_float() > 0)
    return int(db.scalar(select(func.coalesce(func.sum(LN.qty), 0)).select_from(LN).join(P, P.id == LN.part_id).join(O, O.id == P.order_id).where(P.store_id == sid, P.state.in_(("placed", "accepted")), O.pay_state.in_(("none", "paid", "waiting", "back_part")),
                         or_(O.later_at.is_(None), O.later_at <= M.now_ms() + 2 * B.HOUR), P.id.not_in(ready))) or 0)

def check(db: Session, pt: dict, at: int | None, js: dict) -> None:
    """While the order is made. The count is taken under a lock of the store: two buyers at once never both get the last free hands."""
    from .shop_orders import _reply
    s, way, now = pt["store"], pt["way"], M.now_ms()
    def no(code: str, words: str, after: int = 0): return SL.full(db, s, way, words, js, pt["lead"], code, after) if SL.on(db, s) and way else _reply(code, words, js)
    if (b := pt.get("big")) and (at or now) < now + b["hours"] * B.HOUR: raise no("notice", f"{s.name} needs {b['hours']} {'hour' if b['hours'] == 1 else 'hours'} of notice for {b['from']} pieces or more. Order it for a later time", at or 0)
    if at and pt.get("make") and at < now + pt["make"] * B.MIN: raise no("late", f"{s.name} needs {pt['make']} minutes to make this. Choose a later time", at)
    if at or not SL.SD.here(db, TIME, s) or not (n := most(db, s)): return
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": f"shopcook:{s.id}"}); have = _making(db, s.id)
    if have and have + sum(l["qty"] for l in pt["lines"]) > n: raise no("full", f"The kitchen of {s.name} has all it can make now. Please try again a little later")

def due(p: P, o: O, cook: dict) -> int | None:
    """When it was to be ready: what the kitchen said, else what the order was made with, else the time that was chosen."""
    if cook.get("from") and cook.get("minutes"): return cook["from"] + cook["minutes"] * B.MIN
    if o.later_at: return o.later_at
    pack = ((p.quote or {}).get("rules") or {}).get("pack"); return p.state_at + pack * B.MIN if pack else None

def sweep(db: Session, now: int | None = None) -> int:
    """Each late order once. The mark lies in the kitchen's own row and goes with it."""
    from .kvutil import kv_lock
    if not SA.live(db, STEPS): return 0
    now = now or M.now_ms(); n = 0; K = M.KV
    rows = db.execute(select(P, O, K.value).join(O, O.id == P.order_id).outerjoin(K, (K.ns == COOK) & (K.key == P.id)).where(P.state == "accepted", O.pay_state.in_(("none", "paid", "back_part")), O.way != "outside", or_(K.key.is_(None), K.value["late"].is_(None) & K.value["ready"].is_(None)),
                      or_(O.later_at < now, K.value["minutes"].as_float() > 0, P.quote["rules"]["pack"].as_float() > 0)).order_by(P.state_at).limit(2000)).all()
    for pid, sid in [(p.id, p.store_id) for p, o, v in rows if (d := due(p, o, v or {})) and d < now]:
        s = db.get(S.ShopStore, sid)
        if not SL.SD.here(db, STEPS, s): continue
        k = kv_lock(db, COOK, pid, {}); p = db.get(P, pid, populate_existing=True); o = db.get(O, p.order_id); v = dict(k.value or {}); d = due(p, o, v)
        if p.state != "accepted":      # it was packed at this moment: no row stays behind
            db.delete(k); db.commit(); continue
        if v.get("late") or v.get("ready") or not d or d + (B.rule(db, "cookLateMin", s) or 10) * B.MIN > now: db.rollback(); continue
        k.value = {**v, "late": now}
        if o.buyer_id: B.tell(db, o.buyer_id, "It takes a little longer", f"{o.number}: {s.name} is still getting it ready", "ShopOrder", o.id)
        for uid in B.people_of(db, s, "orders"): B.tell(db, uid, "This order is late", o.number, "ShopStoreOrders", s.id)
        db.commit(); n += 1
    db.commit(); return n
