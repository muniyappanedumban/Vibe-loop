"""The cart and its whole price. build() makes both from lines, so that a cart, a pay page and an order that comes every week are counted in the same way (shop_money.quote)."""
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_base as B, shop_cook as CK, shop_days as SD, shop_group as SG, shop_money as MO, shop_view as V
from . import cancel_rules as CR, fee_more as FM, shop_more as MR, shop_street as SR
from . import shop_admin as _SA
from .config_resolver import BASE as _BASE
from .feature_registry import META as _META

_SA.PARTS.setdefault("shopAddressReach", ("Delivers to this address?", "When a buyer saves or picks an address, each store in the cart says at once whether it delivers there.", "Extras"))      # vibeloop8 UX
_BASE["features"].setdefault("shopAddressReach", False); _META.setdefault("shopAddressReach", ("core", "vibeloop8", "normal", [_SA.MASTER]))

COSTS = {"packing": "Packing", "delivery": "Delivery", "courier": "Courier", "pickup": "Collecting at the store", "night": "Night", "festival": "Festival", "weather": "Weather", "demand": "Many orders"}

def address_json(a: S.ShopAddress) -> dict: return {"id": a.id, "label": a.label, **{"name": "", "phone": "", "text": "", **B.unseal(a.body)}, "pin": a.pin, "lat": a.lat, "lng": a.lng}
def address_of(db: Session, u: M.User, aid: str | None) -> S.ShopAddress | None:
    if aid and (a := db.get(S.ShopAddress, aid)) and a.user_id == u.id: return a
    return db.scalar(select(S.ShopAddress).where(S.ShopAddress.user_id == u.id).order_by(S.ShopAddress.at.desc()).limit(1))
def point(a: S.ShopAddress | None) -> dict: return {"lat": a.lat, "lng": a.lng, "pin": a.pin} if a else {}

def cart_of(db: Session, u: M.User, lock: bool = False) -> S.ShopCart:
    from .kvutil import insert_once
    insert_once(db, S.ShopCart, user_id=u.id, ways={}, use_points=False, call_on_arrival=False, at=M.now_ms())
    q = select(S.ShopCart).where(S.ShopCart.user_id == u.id); return db.scalar(q.with_for_update().execution_options(populate_existing=True) if lock else q)
def lines_of(db: Session, u: M.User) -> list[dict]:
    ways = db.scalar(select(S.ShopCart.ways).where(S.ShopCart.user_id == u.id))
    return [{"id": l.id, "productId": l.product_id, "variantId": l.variant_id, "qty": l.qty, "seen": l.price_seen, "picks": MR.of_cart(ways, l.product_id, l.variant_id), "cake": MR.cake_of(ways, l.product_id, l.variant_id)} for l in db.scalars(select(S.ShopCartLine).where(S.ShopCartLine.user_id == u.id).order_by(S.ShopCartLine.at, S.ShopCartLine.id))] + SG.in_cart(ways)

def _why(db: Session, u: M.User, code: str | None, q: dict | None, ask: list[dict], where: dict, at: int) -> str | None:
    """A typed code took nothing off: why (switch shopCodeWhy, OFF: nothing is said, as before)."""
    from .realtime import feature
    if not code or not q or feature(db, u, "shopCodeWhy") is not True: return None
    if (cid := db.scalar(select(S.ShopOffer.id).where(S.ShopOffer.code == code))) and any(o["id"] == cid for p in q["parts"] for o in MO.used_offers(p)): return None
    from .code_desk import why_not
    w = why_not(db, u.id, code, [{"goods": p["goods"], "where": {k: a[k] for k in ("store", "service", "brand", "category") if a.get(k)}} for p, a in zip(q["parts"], ask)], where, at); return w["text"] if w else None

def build(db: Session, u: M.User, lines: list[dict], ways: dict, addr: S.ShopAddress | None, code: str | None, order_way: str = "loopvib", when: int | None = None, pay: str | None = None) -> tuple[dict, dict | None, dict]:
    """(what the buyer sees, the full quote or None while something is wrong, what is needed to make the order: store id -> {store, lines})."""
    from .shop_hubs import route
    lines = route(db, u, lines, addr)      # shopHubs: the nearest hub with the stock, else the main store
    L = V.Look(db, u, point(addr), when); got = V.many(db, u, list({x["productId"] for x in lines})); L.load(got); found = {r[0].product_id: r for r in got}; parts: dict[str, dict] = {}; bad = False
    gone = {p.id: p for p in db.scalars(select(M.Product).where(M.Product.id.in_([x["productId"] for x in lines if x["productId"] not in found])))} if len(found) < len({x["productId"] for x in lines}) else {}
    same: dict = {}      # a list of a chat can hold one product twice, with other wishes: stock, the most per order and the price for many look at all of them
    for x in lines: same[x["productId"], x["variantId"]] = same.get((x["productId"], x["variantId"]), 0) + x["qty"]
    for x in lines:
        n = same[x["productId"], x["variantId"]]; words = ""; r = found.get(x["productId"]); v = next((v for v in L.sizes(x["productId"]) if v.id == x["variantId"]), None) if r and x["variantId"] else None
        if not r:
            i, p, s = None, gone.get(x["productId"]), None
            if not p: continue
            st = db.scalar(select(S.ShopStore).join(S.ShopItem, S.ShopItem.store_id == S.ShopStore.id).where(S.ShopItem.product_id == p.id)); price, left, why = None, None, "This isn't sold any more"; sid, sname = (st.id, st.name) if st and not B.seller_gone(db, u, st) else ("", "Not available")
        else:
            i, p, s = r; price, left = L.price(i, p, v, n), L.left(i, x["variantId"], x["qty"]); words, more, there = MR.picked(L, i, s, x.get("picks") or []); words = ", ".join(w for w in (words, MR.cake_words(x.get("cake"))) if w); price = None if price is None else price + more; sid, sname = s.id, s.name
            why = ("Choose a size" if L.sizes(p.id) and not v else "The store hasn't set a price" if price is None else "Sold out" if left == 0 else f"Only {left} left" if left is not None and left < n
                   else f"At most {i.most_per_order} in one order" if i.most_per_order and n > i.most_per_order else "This store doesn't take orders here" if order_way not in L.order_ways(i, s)
                   else "The store has switched combos off" if i.combo and not L.on("shopCombos", s) else "A choice isn't offered any more. Choose again" if not there else L.wait(i, s))
        most = min([n for n in (left, i.most_per_order if i else None) if n is not None], default=None); bad |= bool(why)
        pt = parts.setdefault(sid, {"store": s, "json": {"store": {"id": sid, "name": sname}, "lines": [], "ways": [], "way": None, "noReturn": []}, "lines": []})
        pt["json"]["lines"].append({"id": x.get("id") or "", "productId": x["productId"], "variantId": x["variantId"] or None, "name": MR.named(p.title, words), "variant": v.name if v else None, "picture": (v.picture if v and v.picture else (i.pictures or [None])[0] if i else None), "qty": x["qty"],
                                    "price": price or 0, "was": (w + more if (w := L.was(i, p, v, None if price is None else price - more)) else None) if i else None, "problem": why, "max": most, "priceWas": x.get("seen") if x.get("seen") is not None and x.get("seen") != price else None, **({"group": True} if x.get("group") else {})})
        if i: pt["store"] = s; pt["lines"].append({"item": i, "product": p, "variant": v, "name": MR.named(p.title, words), "qty": x["qty"], "price": price, "key": x.get("id") or f"{p.id}:{x['variantId']}"}); pt["json"]["noReturn"] += [p.title] if i.no_return else []
    from .code_desk import not_for
    from . import shop_plan_limits as PLIM
    from .shop_pay import may_sell, sold, zone_at
    ask, rules = [], B.fee_rules(db); where = {"person": u.id, **({"pin": addr.pin, "city": addr.district, "state": addr.state_code, **zone_at(db, addr.lat, addr.lng)} if addr else {})}; where |= FM.who(db, u, rules, pay)
    for sid, pt in parts.items():
        s = pt["store"]
        if not s: bad = True; continue
        sets = [{w["id"] for w in L.ways(l["item"], s)} for l in pt["lines"]]; ws = [w for w in L.ways(None, s) if all(w["id"] in x for x in sets)]
        chosen = ways.get(sid) if ways.get(sid) in {w["id"] for w in ws} else next((w["id"] for w in ws if w["open"]), None); far = B.km(*(point(addr).get(k) for k in ("lat", "lng")), s.lat, s.lng); gst = bool(B.gst_no(db, s)) or None
        one = {"store": sid, "ours": sid in L.own, "brand": s.brand_id, "category": pt["lines"][0]["item"].kind_id if pt["lines"] else None, "way": order_way, "gst": gst is True, "selfDelivery": s.self_delivery, "metres": round((far or 0) * 1000), "grams": sum((l["item"].grams or 0) * l["qty"] for l in pt["lines"]),
               "items": [{"id": l["key"], "pid": l["item"].product_id, "name": l["name"], "qty": l["qty"], "price": l["price"], "gstBps": L.bps(l["item"]), **({"step": st} if (st := L.tax_parts(l["item"])[1]) else {}), "hsn": l["item"].hsn, "noReturn": l["item"].no_return} for l in pt["lines"]]}
        ride = L.ride_bps() if order_way == "loopvib" and not s.self_delivery and sid not in L.own else None; fees = MO.riders(rules, ride); food = L.tax_parts(pt["lines"][0]["item"])[0] if order_way == "loopvib" and pt["lines"] else None
        one |= {**({"foodBps": food} if food is not None else {}), **({"rideBps": ride} if ride is not None else {})}      # GST that LoopVib pays itself
        street = None
        for w in ws:
            kind = "courier" if w["id"] == "courier" else "delivery"
            fee = MO.line(fees, kind, {**where, **{k: one[k] for k in ("store", "brand", "category") if one[k]}, "product": [l["item"].product_id for l in pt["lines"]], "way": order_way, "service": w["id"], "own": s.self_delivery}, L.now, base=sum((l["price"] or 0) * l["qty"] for l in pt["lines"]), metres=one["metres"], grams=one["grams"]) if w["id"] != "collect" else None
            if w["id"] == "collect" and (L.on("shopPickupPlan", s) or FM.on(db)): one["pickup"] = True; fee = MO.line(rules, "pickup", {**where, **{k: one[k] for k in ("store", "brand", "category") if one[k]}, "way": order_way, "service": "collect"}, L.now, gst=one["gst"], base=sum((l["price"] or 0) * l["qty"] for l in pt["lines"]), metres=one["metres"], grams=one["grams"])
            w["fee"] = (fee or {}).get("gross", 0) if w["id"] == "collect" else fee["gross"] if fee and not fee.get("notSet") else None
            if w["id"] == SR.WAY and w["fee"] and order_way == "loopvib" and when is None and (run := SR.for_cart(db, u, s, addr, M.now_ms())):      # one fee for a street (shop_street.py)
                full = w["fee"]; pt["json"]["street"] = {**{k: run[k] for k in ("phase", "homes", "at")}, "saved": 0}
                if run["phase"] == "order": w["fee"] = SR.share(db, full, run["homes"]); pt["json"]["street"]["saved"] = full - w["fee"]; street = {"run": run["run"], "homes": run["homes"], "fee": w["fee"]}
        if order_way == "loopvib" and (may_sell(db, s) or PLIM.full(db, s, "orders")): ws = [{**w, "open": False, "why": "The store can't take new orders now"} for w in ws]      # its plan ended, or it owes LoopVib. The reason is told to the store only
        pt["json"] |= {"ways": ws, "way": chosen, "cancelAfterYes": bool((s.settings or {}).get("cancelAfterYes"))}; pt["way"] = chosen      # the store's own rule, said before paying
        CK.for_cart(L, s, pt)
        w = {**where, **{k: one[k] for k in ("store", "brand", "category") if one[k]}, "way": order_way, "service": chosen, "own": s.self_delivery, "busy": busy(db, s, rules)}; base = sum((l["price"] or 0) * l["qty"] for l in pt["lines"]); one["busy"] = w["busy"]
        if order_way == "loopvib" and chosen:
            pt["limits"] = MO.limits(rules, w, L.now); pt["json"]["limit"] = MO.outside(pt["limits"], base, one["metres"], chosen == "collect")
            pt["json"]["next"] = MO.next_step(fees, "delivery", w, L.now, base, one["metres"], one["grams"]) if chosen in ("quick", "standard") and not (street and chosen == SR.WAY) else None
        if L.on("shopAddressReach") and addr is not None: pt["json"]["reach"] = reach_of(pt["json"])
        if not chosen or not next(w for w in ws if w["id"] == chosen)["open"]: bad = True
        ask.append({**one, "service": chosen, **({"street": street} if street and chosen == SR.WAY else {})})
    if not sold(db, u, "shop_fee"): rules = [r for r in rules if r["kind"] not in ("buyer_fee", "convenience")]      # our own fee is not seen and not taken while its payment is off
    offers = [o for o in B.offers(db) if L.on("shopOffers")] if not bad else []; offers = SD.offers(db, offers, parts, L.when or L.now); gone_for_me = B.used_up(db, u.id, offers) | not_for(db, u.id, offers); offers = [o for o in offers if o["id"] not in gone_for_me]
    q = MO.quote(ask, rules, where, L.now, offers, code) if ask and not bad else None; CR.in_cart(db, u, {}, q, parts, where) if q and order_way == "loopvib" else None; goods = sum(l["price"] * l["qty"] for p in parts.values() for l in p["json"]["lines"] if not l["problem"])
    costs = [{"key": "goods", "name": "Products", "amount": q["goods"] if q else goods}]
    if q:
        two = [(p, o) for p in q["parts"] if p.get("offer2") for o in MO.used_offers(p)]; rest = q["off"] - sum(o["off"] for _, o in two)      # shopTwoOffers: each on its own line, with who gives it
        if two: from .shop_papers import rupees; costs += [{"key": "offer", "name": f"{o['name']}, {MO.who_gives(o, parts[p['store']]['json']['store']['name'], lambda n: f'₹{rupees(n)}')}", "amount": -o["off"]} for p, o in two]
        if rest: costs.append({"key": "offer", "name": "Offer", "amount": -rest})
        for k, n in COSTS.items():
            if ls := [l for p in q["parts"] for l in p["extra"] if l["kind"] == k]: costs.append({"key": k, "name": next((l["name"] for l in ls if l.get("name")), n), "amount": sum(l["gross"] for l in ls), **FM.stays(ls)})
        for l in (q["buyerFee"].get("lines") or [q["buyerFee"]]) if q["buyerFee"] else []: costs.append({"key": "fee", "name": l.get("name") or ("Convenience fee" if l["kind"] == "convenience" else "LoopVib fee"), "amount": l["gross"], "tax": l["tax"], "bps": l["bps"], **({"kind": l["kind"]} if l["kind"] != "buyer_fee" else {}), **FM.stays([l])})
    js = {"parts": [p["json"] for p in parts.values()], "costs": costs, "total": q["total"] if q else goods, "mark": q["seen"] if q else "", "gstIncluded": True, "gst": {"before": q["total"] - q["tax"], "tax": q["tax"]} if q else None, "count": sum(x["qty"] for x in lines), "address": address_json(addr) if addr else None, "callOnArrival": False, "offer": code, **({"offerWhy": why} if (why := _why(db, u, code, q, ask, where, L.now)) else {}), "points": None, "ready": q is not None}
    return js, q, parts

def reach_of(p: dict) -> str | None:
    """shopAddressReach (OFF): can this store bring the order to the chosen address? yes, far (the store's own area or the admin's widest distance), collect (only from the store).
    None: the reason is not the address (closed now, nobody free): the ways say it as before."""
    from .shop_zones import TOO_FAR
    go = [w for w in p.get("ways") or [] if w["id"] != "collect"]
    if (p.get("limit") or {}).get("why") == "far": return "far"
    if any(w["open"] for w in go): return "yes"
    if go and all(w.get("why") == TOO_FAR for w in go): return "far"
    return "collect" if not go and any(w["open"] for w in p.get("ways") or []) else None

def busy(db: Session, s: S.ShopStore, rules: list[dict]) -> int:
    """How many packed orders near this store wait for each free delivery person. Counted only when a rule of the admin asks for it."""
    if not any(r.get("busyFrom") is not None for r in rules): return 0
    from . import shop_drivers as D
    wait = db.scalar(select(func.count()).select_from(D.ShopJob).where(D.ShopJob.state == "open", D.ShopJob.from_pin == s.pin)) or 0
    return wait // max(1, len(D.free_drivers(db, s.lat, s.lng, s.pin, "food" if s.kind == "food" else "stores")))

def view(db: Session, u: M.User, c: S.ShopCart | None = None, order_way: str = "loopvib", when: int | None = None, pay: str | None = None) -> tuple[dict, dict | None, dict, S.ShopAddress | None]:
    c = c or cart_of(db, u); a = address_of(db, u, c.address_id); js, q, parts = build(db, u, lines_of(db, u), c.ways or {}, a, c.offer, order_way, when, pay)
    return {**js, "callOnArrival": c.call_on_arrival, **({"group": g} if (g := SG.group_of(c.ways)) else {})}, q, parts, a

def adults_only(db: Session, i: S.ShopItem) -> bool:
    """Also a set with one thing for adults inside, whenever that mark was set."""
    return i.age18 or bool(i.combo and db.scalar(select(S.ShopItem.product_id).where(S.ShopItem.product_id.in_([c["productId"] for c in i.combo]), S.ShopItem.age18.is_(True)).limit(1)))

def put_line(db: Session, u: M.User, pid: str, variant: str, qty: int, picks: list[str] | None = None, cake: dict | None = None) -> None:
    """picks: the choices of a dish; None = as they are. cake: {write, eggless} at a store that has "Cakes your way" on; None = as it is."""
    c = cart_of(db, u, True); T = S.ShopCartLine; l = db.scalar(select(T).where(T.user_id == u.id, T.product_id == pid, T.variant_id == variant))
    if not qty:
        MR.keep(c, pid, variant, None); MR.keep_cake(c, pid, variant, None)
        if l: db.delete(l)
        db.flush(); return
    r = V.one(db, u, pid)
    if not r: raise HTTPException(404, "This isn't sold any more")
    i, p, s = r; L = V.Look(db, u).load([r]); sizes = L.sizes(pid); v = next((v for v in sizes if v.id == variant), None)
    if s.owner_id == u.id: raise HTTPException(400, "This is your own product")
    if sizes and not v: raise HTTPException(400, "Choose a size first")
    if variant and not v: raise HTTPException(404, "That size isn't sold any more")
    if adults_only(db, i):
        from .adult import is_known_adult
        if not is_known_adult(u): raise HTTPException(403, "Only for people aged 18 or over")
    if not {"loopvib", "store"} & set(L.order_ways(i, s)): raise HTTPException(409, "Buy this on the store's own page")
    if (price := L.price(i, p, v, qty)) is None: raise HTTPException(409, "The store hasn't set a price yet. Ask the store")
    if why := L.wait(i, s): raise HTTPException(409, why)
    ids = list(dict.fromkeys(MR.of_cart(c.ways, pid, variant) if picks is None else picks)); words, more, there = MR.picked(L, i, s, ids); price += more
    if picks is not None:
        if not there: raise HTTPException(409, "A choice isn't offered any more. Choose again")
        if len(words) > MR.NAMES: raise HTTPException(409, "That is too much for one dish. Take fewer choices")
        MR.keep(c, pid, variant, ids)
    if cake is not None:
        if not B.on(db, u, "shopCake", s): raise HTTPException(403, "This store doesn't take cake wishes")
        if not V.cake_like(db, i, p): raise HTTPException(409, "This isn't a cake, so it takes no cake wishes")
        from .shop_gap20 import cake_day
        MR.keep_cake(c, pid, variant, cake_day(db, u, s, cake, qty))
    if l: l.qty, l.price_seen = qty, price
    else:
        if len(lines_of(db, u)) >= B.setting(db, "cartMost"): raise HTTPException(409, "Your cart is full")
        db.add(T(user_id=u.id, product_id=pid, variant_id=variant, qty=qty, price_seen=price))
    c.at = M.now_ms(); db.flush()
