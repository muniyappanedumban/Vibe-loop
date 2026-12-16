"""The shop's steps for virtual_testers.py (plan .coord/SHOP_PLAN.md, addresses .coord/SHOP_API.md, 16 Dec). Run by it: `--shop` runs only these.
Eight made-up people: two buyers who fight over the last piece, one more buyer, two stores, a packer, a stranger. Money is cash only: no payment is made.
The step numbers (B5, F1 …) are those of the list in .coord/TODO_vibeloop9.md. What is not here is printed as NOT COVERED, never as passed."""
import asyncio, json, uuid

PARTS = ("shop", "shopNormal", "shopQuick", "shopSelfPickup", "shopCash")
WHY = "virtual testers, local copy"
WEEK = {d: [["00:00", "23:59"]] for d in ("mon", "tue", "wed", "thu", "fri", "sat", "sun")}
PIN, STREET, PHONE = "636701", "77 Secret Lane", "9000012345"
LATER = {"drivers (D, E2, E4, E5)": "the drivers' part is not joined yet", "print and Xerox (H)": "no addresses yet", "parcels (G)": "no addresses yet", "wallet, plans, fees (I, C7, D8)": "no addresses yet",
         "bookings": "shape is a draft", "payments: UPI, cards, messages of the payment company (F3, F4, F5)": "closed; needs a local test payment", "no answer in 5 minutes or 24 hours (B10, F6 second half)": "needs the clock moved",
         "other companies' keys (J6)": "not written yet", "every day or week, for later, combos, bulk (B13)": "not written yet", "offers, rewards, reviews (B4, B12)": "not written yet",
         "a real courier, real printing, live map on the road, full-screen job alert": "can't be done by a script"}


def key() -> str: return f"vt-{uuid.uuid4().hex}"


async def run(T, a, ps):
    """T: the main script (Bad, Off, need, refused, step, photo). a: the admin. ps: people who are signed in."""
    need, refused, step, Bad = T.need, T.refused, T.step, T.Bad
    have = {x["id"]: x.get("switchOn") for x in (await a.req("GET", "/admin/features/center"))["items"]}
    missing = [k for k in PARTS if k not in have]
    if missing: T.NOT.append(f"the whole shop: this build has no switch {', '.join(missing)}"); return
    T.NOT.extend(f"{k}: {v}" for k, v in LATER.items())
    buyer, rival, third, owner, other, packer, stranger, late = ps[:8]; NO = ("403", "404")

    async def place(values): await a.req("PUT", "/admin/shop/places/IN", {"values": values, "reason": WHY})

    async def closed():
        for path in ("/shop/home", "/shop/cart", "/shop/kinds", "/shop/search?q=a"): await refused(buyer.req("GET", path), NO)
        await refused(buyer.req("POST", "/shop/stores", {"name": "Closed", "kind": "grocery"}), NO); need((await buyer.req("GET", "/shop/mine"))["items"] == [], "a store out of nowhere")      # somebody's own stores stay readable
        need((await buyer.req("GET", "/app-config"))["features"].get("shop") is not True, "the app still gets the shop as ON")
    turned = [k for k in PARTS if not have[k]]
    if not have["shop"]: await step("shop A1: OFF, every address refuses", closed())
    before = ((await a.req("GET", "/admin/shop/places"))["places"] or [{}])[0].get("own") or {}
    for k in turned: await step(f"admin: {k} on", a.turn(k, True))

    async def say_yes(desk: str, rid: str):
        d = await a.req("GET", f"/admin/shop/desks/{desk}/{rid}"); acts = [x["key"] for x in d.get("actions") or []]
        yes = next((k for k in ("yes", "open", "approve", "live") if k in acts), None); need(yes, f"staff can't say yes at {desk}: {acts}")
        await a.req("POST", f"/admin/shop/desks/{desk}/{rid}", {"action": yes, "reason": WHY})

    def open_by_hand(sid: str):
        """The sellers desk isn't in this build: the local database says yes instead, and the desk counts as not covered."""
        import os; from urllib.parse import urlsplit
        if urlsplit(os.environ.get("DATABASE_URL", "")).hostname not in ("127.0.0.1", "localhost"): raise T.Off("DATABASE_URL isn't a database on this machine")
        import sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
        from app import main, models_shop as S  # noqa: F401
        from app.db import SessionLocal
        with SessionLocal() as db: db.get(S.ShopStore, sid).state = "open"; db.commit()

    async def bill(p, oid, part):
        try: return await p.req("GET", f"/shop/orders/{oid}/parts/{part}/bill")
        except Bad as e:
            if not str(e).endswith("404: Not Found"): raise      # FastAPI's own words for an address that doesn't exist
            x = "bill (B5, F8): its address isn't in this build"; T.NOT.append(x) if x not in T.NOT else None

    async def store(p, name) -> str:
        s = await p.req("POST", "/shop/stores", {"name": name, "kind": "grocery", "address": "1 Market Road", "pin": PIN, "lat": 12.12, "lng": 78.16, "hours": WEEK, "services": ["quick", "standard", "collect"], "orderWays": ["loopvib"], "selfDelivery": True, "quickKm": 5})
        await p.req("POST", f"/shop/stores/{s['id']}/send"); need((await mine(p, s["id"]))["state"] == "waiting", "a new store doesn't wait for staff")
        return s["id"]

    async def mine(p, sid): return need(next((x for x in (await p.req("GET", "/shop/mine"))["items"] if x["id"] == sid), None), "the owner doesn't see their store")

    async def product(p, sid, name, stock, price=4500, no_return=False) -> str:
        d = await p.req("POST", f"/shop/stores/{sid}/products", {"name": name, "about": "", "price": price, "was": None, "kindId": "grocery", "pictures": [], "unit": "1 piece", "gstBps": None, "services": None, "noReturn": no_return, "stock": stock, "key": key()})
        if d["state"] != "live": await say_yes("products", d["id"])
        return d["id"]

    async def left(p, sid, pid) -> int:
        """On the shelf and not held for anybody."""
        d = await p.req("GET", f"/shop/stores/{sid}/stock"); r = need(next((x for x in d["items"] if x.get("productId") == pid), None), "the product has no stock line")
        on, held = r.get("onHand", r.get("on_hand")), r.get("held", 0); need(on is not None and on >= held >= 0, f"impossible stock: {on} there, {held} held"); return on - held

    async def empty(p):
        for part in (await p.req("GET", "/shop/cart"))["parts"]:
            for x in part["lines"]: await p.req("PUT", "/shop/cart/lines", {"productId": x["productId"], "variantId": x["variantId"], "qty": 0})

    async def fill(p, *items, service="standard"):
        await empty(p); c = {}
        for pid, qty in items: c = await p.req("PUT", "/shop/cart/lines", {"productId": pid, "variantId": None, "qty": qty})
        if not p.__dict__.get("shop_home"):
            p.shop_home = (await p.req("POST", "/shop/addresses", {"label": "Home", "name": p.name, "phone": PHONE, "text": STREET, "pin": PIN, "lat": 12.121, "lng": 78.161}))["id"]
        c = await p.req("PUT", "/shop/cart", {"addressId": p.shop_home, "ways": {x["store"]["id"]: service for x in c["parts"]}})
        need(sum(x["amount"] for x in c["costs"]) == c["total"], f"M1: the costs don't add up to the total: {c['costs']} and {c['total']}"); need(type(c["total"]) is int, "M1: half a paisa"); return c

    def body(c, k): return {"key": k, "payWay": "cash", "mark": c["mark"], "noReturnOk": True}
    async def buy(p, *items, service="standard"):
        c = await fill(p, *items, service=service); o = await p.req("POST", "/shop/orders", body(c, key()), ok=(200, 201))
        need(o["total"] == c["total"] == sum(x["total"] for x in o["parts"]), f"M1: cart {c['total']}, order {o['total']}, its parts {[x['total'] for x in o['parts']]}"); return o
    async def seen(p, oid, n=0): return (await p.req("GET", f"/shop/orders/{oid}"))["parts"][n]
    async def go(p, sid, part, what, **b): return await p.req("POST", f"/shop/stores/{sid}/orders/{part}/{what}", {"key": key(), **b})
    async def money_back(p, o, sid=None):      # cash: nothing was taken, so nothing may be owed either
        need(all(x["state"] in ("refused", "cancelled") for x in (await p.req("GET", f"/shop/orders/{o['id']}"))["parts"] if sid in (None, x["store"]["id"])), "the part is not ended")

    try:
        await step("admin: services open everywhere (local copy)", place({"shopQuick": True, "shopNormal": True}))
        if not any(x["id"] == "grocery" for x in await a.req("GET", "/shop/kinds")): await step("admin: a kind of product", a.req("PUT", "/admin/shop/desks/kinds", {"values": {"add": "grocery = Grocery"}, "reason": WHY}))
        sid = await step("shop C1: a store waits for staff", store(owner, f"Kaveri {T.RUN}")); sid2 = await step("shop C1: a store waits for staff", store(other, f"Selvi {T.RUN}"))
        if not (sid and sid2): T.NOT.append("every shop step after opening a store: no store could be made"); return

        async def early(): d = await owner.req("POST", f"/shop/stores/{sid}/products", {"name": "Too early", "price": 100, "kindId": "grocery", "stock": 1, "key": key()}); need(d["state"] != "live", "a store without staff's yes has a product on sale")
        await step("shop C1: nothing on sale before staff say yes", early())
        desks = {x["key"] for x in (await a.req("GET", "/admin/shop"))["desks"]}
        if "sellers" not in desks: T.NOT.append("staff say yes to a store (C1, J1): the sellers desk isn't in this build; the local database was used")
        for s in (sid, sid2): await step("shop C1: staff say yes", say_yes("sellers", s) if "sellers" in desks else asyncio.to_thread(open_by_hand, s))
        first = await step("shop C2: add a product", product(owner, sid, f"Ragi mix {T.RUN}", 50)); second = await step("shop C2: add a product", product(other, sid2, f"Blue sari {T.RUN}", 50, 89000)); fresh = await step("shop C2: add a product", product(owner, sid, f"Idli batter {T.RUN}", 50, 4500, True))
        if not (first and second and fresh): T.NOT.append("every step that buys: a product could not be put on sale"); return

        async def many():
            d = await owner.req("POST", f"/shop/stores/{sid}/products/many", {"key": key(), "items": [{"name": "Good row", "price": 1000, "kindId": "grocery", "stock": 3}, {"name": "", "price": -5, "kindId": "grocery"}]}); r = d.get("items") or d.get("rows") or []
            need(len(r) == 2 and r[0].get("ok") and not r[1].get("ok"), f"one bad row: {json.dumps(d)[:120]}")
        await step("shop C2: many at once, the bad row is named", many())
        async def find(): need(first in json.dumps(await buyer.req("GET", f"/shop/search?q=Ragi%20mix%20{T.RUN}")), "the product is not found by its name")
        await step("shop B1: found by name", find())

        async def again():
            """The same order sent twice at the same moment, then once more."""
            was = await left(owner, sid, first); c = await fill(third, (first, 2)); b = body(c, key())
            got = await asyncio.gather(*[third.req("POST", "/shop/orders", b) for _ in range(2)]); got.append(await third.req("POST", "/shop/orders", b))
            need(len({x["id"] for x in got}) == 1, "F2: one press, several orders"); need(await left(owner, sid, first) == was - 2, "M3: the stock went down by something else than 2")
        await step("shop F2: Buy pressed twice makes one order", again())

        async def last(n):
            pid = await product(owner, sid, f"Last {n} {T.RUN}", 1); ca, cb = await asyncio.gather(fill(buyer, (pid, 1)), fill(rival, (pid, 1)))
            got = await asyncio.gather(buyer.req("POST", "/shop/orders", body(ca, key())), rival.req("POST", "/shop/orders", body(cb, key())), return_exceptions=True)
            won = [x for x in got if isinstance(x, dict)]; lost = [x for x in got if not isinstance(x, dict)]
            need(len(won) == 1, f"{len(won)} orders for the last piece: {[str(x)[:90] for x in lost]}"); need(isinstance(lost[0], Bad) and " 409:" in str(lost[0]), f"the second person's answer: {lost[0]}"); need(await left(owner, sid, pid) == 0, "M3: stock is not 0")
        for n in range(20): await step("shop F1: two people buy the last one", last(n))

        async def two_stores():
            o = await buy(buyer, (first, 1), (second, 1)); need(len(o["parts"]) == 2, f"{len(o['parts'])} parts for 2 stores"); x, y = (next(p for p in o["parts"] if p["store"]["id"] == s) for s in (sid, sid2))
            was = await left(other, sid2, second); await go(owner, sid, x["id"], "accept"); await go(other, sid2, y["id"], "refuse", why="Not here today")
            need((await money_parts(o)) == {sid: "accepted", sid2: "refused"}, "B7: refusing one part touched the other"); need(await left(other, sid2, second) == was + 1, "M3: the refused piece is not back"); return o
        async def money_parts(o): return {x["store"]["id"]: x["state"] for x in (await buyer.req("GET", f"/shop/orders/{o['id']}"))["parts"]}
        await step("shop B5, B7: two stores, one says no", two_stores())

        async def cancel():
            was = await left(owner, sid, first); o = await buy(buyer, (first, 3)); part = o["parts"][0]["id"]
            await buyer.req("POST", f"/shop/orders/{o['id']}/parts/{part}/cancel", {}); await money_back(buyer, o); need(await left(owner, sid, first) == was, "M3: cancelled pieces are not back")
            o = await buy(buyer, (first, 1)); part = o["parts"][0]["id"]; await go(owner, sid, part, "accept")
            await refused(buyer.req("POST", f"/shop/orders/{o['id']}/parts/{part}/cancel", {}), ("403", "409")); need((await seen(buyer, o["id"]))["state"] == "accepted", "a refused cancel still changed the order")
        await step("shop B6: cancel before and after the store's yes", cancel())

        async def race():
            o = await buy(buyer, (first, 1)); part = o["parts"][0]["id"]; was = await left(owner, sid, first)
            got = await asyncio.gather(go(owner, sid, part, "accept"), buyer.req("POST", f"/shop/orders/{o['id']}/parts/{part}/cancel", {}), return_exceptions=True)
            need(sum(isinstance(x, dict) for x in got) == 1, f"both or none worked: {[str(x)[:80] for x in got]}"); st = (await seen(buyer, o["id"]))["state"]
            need(st == ("accepted" if isinstance(got[0], dict) else "cancelled"), f"the order says {st}"); need(await left(owner, sid, first) == was + (st == "cancelled"), "M3: stock is wrong after the race")
        for _ in range(5): await step("shop F9: accept and cancel at the same moment", race())

        async def price():
            pid = await product(owner, sid, f"Price {T.RUN}", 9, 1000); c = await fill(buyer, (pid, 1)); await owner.req("PATCH", f"/shop/stores/{sid}/products/{pid}", {"price": 1500})
            await refused(buyer.req("POST", "/shop/orders", body(c, key())), ("409",)); need(await left(owner, sid, pid) == 9, "a refused order took stock")
            c = await buyer.req("GET", "/shop/cart"); o = await buyer.req("POST", "/shop/orders", body(c, key())); need(any(x["price"] == 1500 for x in o["parts"][0]["lines"]), "the new price is not on the order")
        await step("shop B8: the price changes while buying", price())

        async def fresh_rule():
            c = await fill(buyer, (fresh, 1)); await refused(buyer.req("POST", "/shop/orders", {**body(c, key()), "noReturnOk": False}), ("409", "400", "422"))
        await step("shop B2: no return must be agreed to first", fresh_rule())

        async def private(o, part):
            for p, what in ((stranger, "a stranger"), (rival, "another buyer")):
                for path in (f"/shop/orders/{o['id']}", f"/shop/orders/{o['id']}/parts/{part}/bill", f"/shop/stores/{sid}/orders/{part}", f"/shop/stores/{sid}/orders", f"/shop/stores/{sid}/stock", f"/shop/stores/{sid}/staff"): await refused(p.req("GET", path), NO)
            await refused(other.req("GET", f"/shop/stores/{sid}/orders/{part}"), NO); await refused(other.req("GET", f"/shop/stores/{sid2}/orders/{part}"), NO)
            await refused(go(other, sid2, part, "cancel", why="not my order"), NO); await refused(other.req("PATCH", f"/shop/stores/{sid2}/products/{first}", {"price": 1}), NO)

        async def whole():
            o = await buy(buyer, (fresh, 2)); part = o["parts"][0]["id"]
            await step("shop M4: nobody else sees or moves the order", private(o, part))
            d = json.dumps(await owner.req("GET", f"/shop/stores/{sid}/orders/{part}")); need(STREET in d, "the store doesn't get the address of its own order"); need(o["parts"][0].get("doorCode") is None or o["parts"][0]["doorCode"] not in d, "the store can read the buyer's door code")
            await refused(go(owner, sid, part, "picked_up"), ("409",)); await go(owner, sid, part, "accept"); await refused(go(owner, sid, part, "packed"), ("400", "409", "422"))      # no photo yet
            pic = await T.photo(owner); await go(owner, sid, part, "packed", media=[pic]); await go(owner, sid, part, "picked_up", media=[await T.photo(owner)])
            code = need((await seen(buyer, o["id"])).get("doorCode"), "the buyer has no door code"); bad = "0000" if code != "0000" else "1111"
            await refused(go(owner, sid, part, "delivered", code=bad), ("400", "403", "409")); await go(owner, sid, part, "delivered", code=code)
            need((await seen(buyer, o["id"]))["state"] == "delivered", "not delivered for the buyer"); await refused(go(owner, sid, part, "cancel", why="too late"), ("409",))
            await bill(buyer, o["id"], part); need(STREET not in json.dumps(await owner.req("GET", f"/shop/stores/{sid}/orders/{part}")), "M4: the store still reads the address after the delivery")
            await buyer.req("POST", f"/shop/orders/{o['id']}/parts/{part}/problem", {"what": "damaged", "text": "It leaks", "media": [await T.photo(buyer)], "want": "money"})
            need((await seen(buyer, o["id"])).get("problem"), "B9: a damaged 'no return' product can't be reported")
        await step("shop C4, D5, B9: order, photos, door code, damaged", whole())

        async def collect():
            o = await buy(buyer, (first, 1), service="collect"); part = o["parts"][0]["id"]; o2 = await buy(rival, (first, 1), service="collect"); part2 = o2["parts"][0]["id"]
            for x in (part, part2): await go(owner, sid, x, "accept"); await go(owner, sid, x, "packed", media=[await T.photo(owner)])
            code, code2 = (await seen(buyer, o["id"]))["collect"]["code"], (await seen(rival, o2["id"]))["collect"]["code"]; need(code != code2, "two orders, one code")
            await refused(go(owner, sid, part, "delivered", code=code2), ("400", "403", "409")); await go(owner, sid, part, "delivered", code=code); await go(owner, sid, part, "delivered", code=code); need((await seen(buyer, o["id"]))["state"] == "delivered" and (await seen(rival, o2["id"]))["state"] == "packed", "the second scan changed something")
        await step("shop B11: collect with the code, once", collect())

        async def staff():
            await refused(owner.req("PUT", f"/shop/stores/{sid}/staff/{stranger.id}", {"role": "stock"}), NO)      # only a friend can be a helper
            await packer.req("POST", "/friends/request", {"handle": owner.handle}); rid = next(x["id"] for x in (await owner.req("GET", "/friends"))["incoming"] if x["from"]["id"] == packer.id); await owner.req("POST", f"/friends/requests/{rid}/accept")
            await owner.req("PUT", f"/shop/stores/{sid}/staff/{packer.id}", {"role": "stock"}); await packer.req("GET", f"/shop/stores/{sid}/stock")
            for m, path, b in (("GET", f"/shop/stores/{sid}/orders", None), ("PUT", f"/shop/stores/{sid}/staff/{stranger.id}", {"role": "manager"}), ("GET", f"/shop/stores/{sid2}/stock", None)): await refused(packer.req(m, path, b), NO)
            await owner.req("DELETE", f"/shop/stores/{sid}/staff/{packer.id}"); await refused(packer.req("GET", f"/shop/stores/{sid}/stock"), NO)
        await step("shop C6: a helper sees only their own work", staff())

        async def gone():
            pid = await product(owner, sid, f"Runs out {T.RUN}", 2); c = await fill(buyer, (pid, 1)); await owner.req("POST", f"/shop/stores/{sid}/stock", {"productId": pid, "variantId": None, "kind": "out", "qty": 2, "key": key(), "note": "test"})
            await refused(buyer.req("POST", "/shop/orders", body(c, key())), ("409",)); need(await left(owner, sid, pid) == 0, "M3: stock below 0 or not 0")
        await step("shop C3: sold out with one in the cart", gone())

        async def store_closes():
            o = await buy(late, (first, 1)); part = o["parts"][0]["id"]; await go(owner, sid, part, "accept"); c = await fill(stranger, (first, 1)); await owner.req("POST", f"/shop/stores/{sid}/pause", {})
            try:
                await refused(stranger.req("POST", "/shop/orders", body(c, key())), ("409", "404")); await go(owner, sid, part, "packed", media=[await T.photo(owner)]); need((await seen(late, o["id"]))["state"] == "packed", "an accepted order stopped when the store closed")
            finally: await owner.req("POST", f"/shop/stores/{sid}/open")
        await step("shop F6: the store closes during an order", store_closes())

        async def part_off(k, finish=True):
            o = await buy(late, (first, 1)); part = o["parts"][0]["id"]; await go(owner, sid, part, "accept"); c = await fill(stranger, (first, 1)); await a.turn(k, False)
            try:
                await refused(stranger.req("POST", "/shop/orders", body(c, key())), ("404", "409", "403"))
                need((await seen(late, o["id"]))["state"] == "accepted", "the open order can't be seen"); await late.req("GET", "/shop/orders?show=all")
                pic = await T.photo(owner); await go(owner, sid, part, "packed", media=[pic]); await go(owner, sid, part, "picked_up", media=[await T.photo(owner)]); await go(owner, sid, part, "delivered", code=(await seen(late, o["id"]))["doorCode"])
                await bill(late, o["id"], part); await late.req("POST", f"/shop/orders/{o['id']}/parts/{part}/problem", {"what": "missing", "text": "One is missing", "media": [], "want": "money"})
            finally: await a.turn(k, True)
            need((await seen(late, o["id"]))["state"] == "delivered", "the order is lost after ON again")
        for k in ("shopNormal", "shopCash", "shop"): await step(f"shop F8: {k} OFF during an order", part_off(k))
        await step("shop J2: a person can't open the shop's admin", refused(late.req("GET", "/admin/shop"), NO))
    finally:
        await step("admin: places put back", place({k: before.get(k) for k in ("shopQuick", "shopNormal")}))
        for k in reversed(turned): await step("admin: put back", a.turn(k, False))
