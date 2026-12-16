"""The shop's steps for virtual_testers.py (plan .coord/SHOP_PLAN.md, addresses .coord/SHOP_API.md, 16 Dec). Run by it: `--shop` runs only these.
Eight made-up people: two buyers who fight over the last piece, one more buyer, two stores, a packer, a stranger. No real payment is made.
Wallet, plans and UPI go through LoopVib's own test pay page (sandbox, never in production).
The step numbers (B5, F1 …) are those of the list in .coord/TODO_vibeloop9.md. What is not here is printed as NOT COVERED, never as passed."""
import asyncio, json, uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

PARTS = ("shop", "shopNormal", "shopQuick", "shopSelfPickup", "shopCash")
MORE = ("shopWallet", "shopUpi", "shopOffers", "shopPrint", "shopBookings")      # steps of their own: left out when the build doesn't have the switch
OPEN = ("shopPrint",)      # closed in a place until opened there
WHY = "virtual testers, local copy"
WEEK = {d: [["00:00", "23:59"]] for d in ("mon", "tue", "wed", "thu", "fri", "sat", "sun")}
PIN, STREET, PHONE = "636701", "77 Secret Lane", "9000012345"
LATER = {"drivers (D, E2, E4, E5)": "the drivers' part is not joined yet", "parcels (G)": "no addresses yet", "fees, GST of LoopVib, a plan that ends, money to stores after its days (I, C7, D8)": "needs the clock moved",
         "cards and the five real payment companies, their own messages": "only LoopVib's test pay page is used", "no answer in 5 minutes or 24 hours (B10, F6 second half)": "needs the clock moved",
         "other companies' keys (J6)": "not written yet", "every day or week, for later, combos, bulk (B13)": "not written yet", "rewards, reviews (B12)": "not written yet",
         "a real courier, real printing, live map on the road, full-screen job alert": "can't be done by a script"}


def key() -> str: return f"vt-{uuid.uuid4().hex}"


def papers_by_hand(admin_id: str) -> None:
    """Only on this machine: made-up papers, so that the shop may be turned on here."""
    import os, sys
    if urlsplit(os.environ.get("DATABASE_URL", "")).hostname not in ("127.0.0.1", "localhost"): raise RuntimeError("DATABASE_URL isn't a database on this machine")
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
    from app import main, models as M, models_shop as S, shop_opening as SO      # noqa: F401
    from app.crypto_store import encrypt
    from app.db import SessionLocal
    from app.kvutil import kv_put
    from app.legal_settings import settings
    said = {"values": {"who": "Virtual testers", "day": SO._today(), "ref": "made up", "paper": "/media/none.jpg"}, "by": "@testers", "at": M.now_ms()}
    with SessionLocal() as db:
        kv_put(db, SO.NS, SO.OPENED, {**SO._kv(db, SO.OPENED), **{k: said for k in ("law", "messages", "phones")}})
        kv_put(db, "legal", "settings", {**settings(db), "businessName": "Virtual Testers Pvt Ltd", "grievanceOfficer": {"name": "Test Officer", "email": "officer@example.com"}})
        kv_put(db, "legal", "account", {"holder": "Virtual Testers Pvt Ltd", "bank": "No Bank", "number": encrypt("000000000000"), "last4": "0000", "ifsc": "TEST0000000", "by": "@testers", "approvedBy": "@testers", "at": M.now_ms()})
        for side in ("store", "driver"): db.add(S.ShopPlan(side=side, name="Test plan", days=30, price=9900, what={}, active=False))
        db.commit()


async def run(T, a, ps):
    """T: the main script (Bad, Off, need, refused, step, photo). a: the admin. ps: people who are signed in."""
    need, refused, step, Bad = T.need, T.refused, T.step, T.Bad
    have = {x["id"]: x.get("switchOn") for x in (await a.req("GET", "/admin/features/center"))["items"]}
    missing = [k for k in PARTS if k not in have]
    if missing: T.NOT.append(f"the whole shop: this build has no switch {', '.join(missing)}"); return
    T.NOT.extend(f"{k}: {v}" for k, v in LATER.items())
    buyer, rival, third, owner, other, packer, stranger, late = ps[:8]; fan, pal = (ps[8:10] + [third, late])[:2]; NO = ("403", "404")

    async def place(values): await a.req("PUT", "/admin/shop/places/IN", {"values": values, "reason": WHY})

    async def closed():
        for path in ("/shop/home", "/shop/cart", "/shop/kinds", "/shop/search?q=a"): await refused(buyer.req("GET", path), NO)
        await refused(buyer.req("POST", "/shop/stores", {"name": "Closed", "kind": "grocery"}), NO); need((await buyer.req("GET", "/shop/mine"))["items"] == [], "a store out of nowhere")      # somebody's own stores stay readable
        need((await buyer.req("GET", "/app-config"))["features"].get("shop") is not True, "the app still gets the shop as ON")
    turned = [k for k in PARTS if not have[k]]
    if not have["shop"]: await step("shop A1: OFF, every address refuses", closed())
    extra = [k for k in MORE if k in have]; turned += [k for k in extra if not have[k]]; T.NOT.extend(f"{k}: this build has no such switch" for k in MORE if k not in have)
    before = ((await a.req("GET", "/admin/shop/places"))["places"] or [{}])[0].get("own") or {}
    async def papers():      # "Before the shop opens": amounts through the admin's own desk; what only people can bring, in the local database
        open_ = [r for r in (await a.req("GET", "/admin/shop/desks/opening"))["rows"] if "Not given" in json.dumps(r["cells"])]
        if open_: await refused(a.turn("shop", True), ("409",))
        else: T.NOT.append("the shop can't open before its list is done: this database already has the list filled"); return
        for rid, v in (("stores", {"opening": 4900, "sale": 2}), ("delivery", {"buyer": 500, "quick": 2500, "quickKm": 600, "normal": 4000, "normalKg": 1000})):
            await a.req("POST", f"/admin/shop/desks/opening/{rid}", {"action": "fill", "values": v, "reason": WHY})
        await asyncio.to_thread(papers_by_hand, a.id)
    if "shop" in turned:
        await step("shop: can't open before its list is done, then the list is filled", papers())
        T.NOT.append("the papers before the shop opens (lawyer, SMS account, company account, grievance officer, a plan, phones tried): made up in the local database; the desks for them are tested in backend/tests")
    for k in list(turned):
        try: await a.turn(k, True); await step(f"admin: {k} on", asyncio.sleep(0))
        except Bad as e:
            if k in PARTS or "Still needed" not in str(e): await step(f"admin: {k} on", a.turn(k, True)); continue
            extra.remove(k); turned.remove(k); T.NOT.append(f"{k}: {str(e)[:200]}")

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
        try: return await p.req("GET", f"/shop/orders/{oid}/bill")
        except Bad as e:
            if not str(e).endswith("404: Not Found"): raise      # FastAPI's own words for an address that doesn't exist
            x = "bill (B5, F8): its address isn't in this build"; T.NOT.append(x) if x not in T.NOT else None

    async def store(p, name) -> str:
        s = await p.req("POST", "/shop/stores", {"name": name, "kind": "grocery", "address": "1 Market Road", "pin": PIN, "lat": 12.12, "lng": 78.16, "hours": WEEK, "services": ["quick", "standard", "collect"], "orderWays": ["loopvib"], "selfDelivery": True, "quickKm": 5})
        await p.req("POST", f"/shop/stores/{s['id']}/send"); need((await mine(p, s["id"]))["state"] in ("waiting", "open"), "a sent store neither waits nor is open")      # a kind that RAJI may open alone opens at once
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

    def fee_of(o): return sum(x["amount"] for x in o["costs"] if x["key"] == "fee")      # LoopVib's own fee is a line of the order, not of a store's part
    def all_of(o): return sum(x["total"] for x in o["parts"]) + fee_of(o)
    def body(c, k): return {"key": k, "payWay": "cash", "mark": c["mark"], "noReturnOk": True}
    async def buy(p, *items, service="standard"):
        c = await fill(p, *items, service=service); o = await p.req("POST", "/shop/orders", body(c, key()), ok=(200, 201))
        need(o["total"] == c["total"] == all_of(o), f"M1: cart {c['total']}, order {o['total']}, its parts {[x['total'] for x in o['parts']]}, our fee {fee_of(o)}"); return o
    async def seen(p, oid, n=0): return (await p.req("GET", f"/shop/orders/{oid}"))["parts"][n]
    async def go(p, sid, part, what, **b): return await p.req("POST", f"/shop/stores/{sid}/orders/{part}/{what}", {"key": key(), **b})
    async def money_back(p, o, sid=None):      # cash: nothing was taken, so nothing may be owed either
        need(all(x["state"] in ("refused", "cancelled") for x in (await p.req("GET", f"/shop/orders/{o['id']}"))["parts"] if sid in (None, x["store"]["id"])), "the part is not ended")

    try:
        await step("admin: services open everywhere (local copy)", place({"shopQuick": True, "shopNormal": True, **{k: True for k in extra if k in OPEN}}))
        if not any(x["id"] == "grocery" for x in await a.req("GET", "/shop/kinds")): await step("admin: a kind of product", a.req("PUT", "/admin/shop/desks/kinds", {"values": {"add": "grocery = Grocery"}, "reason": WHY}))
        sid = await step("shop C1: a store is sent", store(owner, f"Kaveri {T.RUN}")); sid2 = await step("shop C1: a store is sent", store(other, f"Selvi {T.RUN}"))
        if not (sid and sid2): T.NOT.append("every shop step after opening a store: no store could be made"); return

        async def early(): d = await owner.req("POST", f"/shop/stores/{sid}/products", {"name": "Too early", "price": 100, "kindId": "grocery", "stock": 1, "key": key()}); need(d["state"] != "live", "a store without staff's yes has a product on sale")
        waits = [x for p, x in ((owner, sid), (other, sid2)) if (await mine(p, x))["state"] == "waiting"]
        if sid in waits: await step("shop C1: nothing on sale before staff say yes", early())
        else: T.NOT.append("nothing on sale before staff say yes (C1): this kind of store opens at once in this build")
        desks = {x["key"] for x in (await a.req("GET", "/admin/shop"))["desks"]}
        if waits and "sellers" not in desks: T.NOT.append("staff say yes to a store (C1, J1): the sellers desk isn't in this build; the local database was used")
        for s in waits: await step("shop C1: staff say yes", say_yes("sellers", s) if "sellers" in desks else asyncio.to_thread(open_by_hand, s))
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
                for path in (f"/shop/orders/{o['id']}", f"/shop/orders/{o['id']}/bill", f"/shop/stores/{sid}/orders/{part}", f"/shop/stores/{sid}/orders", f"/shop/stores/{sid}/stock", f"/shop/stores/{sid}/staff"): await refused(p.req("GET", path), NO)
            await refused(other.req("GET", f"/shop/stores/{sid}/orders/{part}"), NO); await refused(other.req("GET", f"/shop/stores/{sid2}/orders/{part}"), NO)
            await refused(go(other, sid2, part, "cancel", why="not my order"), NO); await refused(other.req("PATCH", f"/shop/stores/{sid2}/products/{first}", {"price": 1}), NO)

        async def whole():
            o = await buy(pal, (fresh, 2)); part = o["parts"][0]["id"]
            await step("shop M4: nobody else sees or moves the order", private(o, part))
            d = json.dumps(await owner.req("GET", f"/shop/stores/{sid}/orders/{part}")); need(STREET in d, "the store doesn't get the address of its own order"); need(o["parts"][0].get("doorCode") is None or o["parts"][0]["doorCode"] not in d, "the store can read the pal's door code")
            await refused(go(owner, sid, part, "picked_up"), ("409",)); await go(owner, sid, part, "accept"); await refused(go(owner, sid, part, "packed"), ("400", "409", "422"))      # no photo yet
            pic = await T.photo(owner); await go(owner, sid, part, "packed", media=[pic]); await go(owner, sid, part, "picked_up", media=[await T.photo(owner)])
            code = need((await seen(pal, o["id"])).get("doorCode"), "the pal has no door code"); bad = "0000" if code != "0000" else "1111"
            await refused(go(owner, sid, part, "delivered", code=bad), ("400", "403", "409")); await go(owner, sid, part, "delivered", code=code)
            need((await seen(pal, o["id"]))["state"] == "delivered", "not delivered for the pal"); await refused(go(owner, sid, part, "cancel", why="too late"), ("409",))
            await bill(pal, o["id"], part); need(STREET not in json.dumps(await owner.req("GET", f"/shop/stores/{sid}/orders/{part}")), "M4: the store still reads the address after the delivery")
            await pal.req("POST", f"/shop/orders/{o['id']}/parts/{part}/problem", {"what": "damaged", "text": "It leaks", "media": [await T.photo(pal)], "want": "money"})
            need((await seen(pal, o["id"])).get("problem"), "B9: a damaged 'no return' product can't be reported")
        await step("shop C4, D5, B9: order, photos, door code, damaged", whole())

        async def collect():
            o = await buy(fan, (first, 1), service="collect"); part = o["parts"][0]["id"]; o2 = await buy(late, (first, 1), service="collect"); part2 = o2["parts"][0]["id"]
            for x in (part, part2): await go(owner, sid, x, "accept"); await go(owner, sid, x, "packed", media=[await T.photo(owner)])
            code, code2 = (await seen(fan, o["id"]))["collect"]["code"], (await seen(late, o2["id"]))["collect"]["code"]; need(code != code2, "two orders, one code")
            await refused(go(owner, sid, part, "delivered", code=code2), ("400", "403", "409")); await go(owner, sid, part, "delivered", code=code); await go(owner, sid, part, "delivered", code=code); need((await seen(fan, o["id"]))["state"] == "delivered" and (await seen(late, o2["id"]))["state"] == "packed", "the second scan changed something")
        await step("shop B11: collect with the code, once", collect())

        async def staff():
            await refused(owner.req("PUT", f"/shop/stores/{sid}/staff/{stranger.id}", {"role": "stock"}), NO)      # only a friend can be a helper
            await packer.req("POST", "/friends/request", {"handle": owner.handle}); rid = next(x["id"] for x in (await owner.req("GET", "/friends"))["incoming"] if x["from"]["id"] == packer.id); await owner.req("POST", f"/friends/requests/{rid}/accept")
            await owner.req("PUT", f"/shop/stores/{sid}/staff/{packer.id}", {"role": "stock"}); await packer.req("GET", f"/shop/stores/{sid}/stock")
            for m, path, b in (("GET", f"/shop/stores/{sid}/orders", None), ("PUT", f"/shop/stores/{sid}/staff/{stranger.id}", {"role": "manager"}), ("GET", f"/shop/stores/{sid2}/stock", None)): await refused(packer.req(m, path, b), NO)
            await owner.req("DELETE", f"/shop/stores/{sid}/staff/{packer.id}"); await refused(packer.req("GET", f"/shop/stores/{sid}/stock"), NO)
        await step("shop C6: a helper sees only their own work", staff())

        async def gone():
            pid = await product(owner, sid, f"Runs out {T.RUN}", 2); c = await fill(pal, (pid, 1)); await owner.req("POST", f"/shop/stores/{sid}/stock", {"productId": pid, "variantId": None, "kind": "out", "qty": 2, "key": key(), "note": "test"})
            await refused(pal.req("POST", "/shop/orders", body(c, key())), ("409",)); need(await left(owner, sid, pid) == 0, "M3: stock below 0 or not 0")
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

        # ---- money through the test pay page, offers, printing, bookings, warnings
        async def pay(p, r, result="paid", times=1):
            """What the test pay page sends. Twice = the payment company's message comes twice."""
            need(r["testMode"], "the pay page is not the test one: stopped"); u = urlsplit(r["payUrl"]); need(u.path.startswith("/sandbox/pay/"), f"an unknown pay page {u.path}")
            for x in await asyncio.gather(*[p.c.request("POST", f"{u.path}?{u.query}", data={"result": result}, headers={"X-Forwarded-For": p.ip}) for _ in range(times)]): need(x.status_code == 200, f"pay page {x.status_code}")
        async def has(p): return (await p.req("GET", "/shop/wallet?side=store"))["left"]

        async def wallet():
            was = await has(owner); r = await owner.req("POST", "/shop/wallet/add", {"side": "store", "amount": 50000, "key": key()}); need(await has(owner) == was, "I1: money before it was paid")
            await pay(owner, r, times=3); need(await has(owner) == was + 50000, f"I1, F5: one payment, told three times: {await has(owner) - was} paise")
            r = await owner.req("POST", "/shop/wallet/add", {"side": "store", "amount": 7000, "key": key()}); await pay(owner, r, "failed"); await pay(owner, r); need(await has(owner) == was + 50000, "I1: a failed payment gave money")
            need(await has(other) == 0, "I1: money in somebody else's wallet")

        async def plan():
            d = await a.req("POST", "/admin/shop/desks/plans/new", {"action": "add", "reason": WHY, "values": {"side": "store", "name": f"Test {T.RUN}", "days": 30, "price": 9900, "trialDays": 0}}); pid = d["id"]
            try:
                await refused(owner.req("POST", f"/shop/plans/{pid}/take", {"key": key(), "storeId": sid, "pay": "wallet"}), ("404",))      # not open yet
                await a.req("POST", f"/admin/shop/desks/plans/{pid}", {"action": "open", "reason": WHY}); c = next(x for x in (await owner.req("GET", f"/shop/plans?side=store&storeId={sid}"))["items"] if x["id"] == pid)["cost"]; was = await has(owner); b = {"key": key(), "storeId": sid, "pay": "wallet", "total": c["total"]}
                need(sum(x["gross"] for x in c["lines"]) == c["total"] >= 9900, f"I2: the lines don't add up: {c}"); await refused(owner.req("POST", f"/shop/plans/{pid}/take", {**b, "total": 1}), ("409",))
                got = await asyncio.gather(*[owner.req("POST", f"/shop/plans/{pid}/take", b) for _ in range(3)]); need(len({x["use"]["id"] for x in got}) == 1, "I2: three taps, several plans"); need(await has(owner) == was - c["total"], f"I2: {was - await has(owner)} taken, {c['total']} shown")
                await refused(other.req("POST", f"/shop/plans/{pid}/take", {**b, "key": key(), "storeId": sid2}), ("409",))      # nothing in that wallet
            finally: await a.req("POST", f"/admin/shop/desks/plans/{pid}", {"action": "close", "reason": WHY})

        async def upi():
            was = await left(owner, sid, first); c = await fill(fan, (first, 2)); b = {**body(c, key()), "payWay": "upi"}; r = await fan.req("POST", "/shop/orders", b); need(r.get("pay"), "F3: no pay page"); part = r["parts"][0]["id"]
            need(r["payState"] != "paid", "F3: paid before paying"); await refused(go(owner, sid, part, "accept"), ("404", "409")); await pay(fan, r["pay"], times=3); o = await fan.req("GET", f"/shop/orders/{r['id']}"); need(o["payState"] == "paid", f"F3: the order says {o['payState']}")
            need(await left(owner, sid, first) == was - 2, "M3: the stock is wrong after a payment told three times"); await go(owner, sid, part, "refuse", why="Broken today"); need(await left(owner, sid, first) == was, "M3: the pieces are not back")
            asked = [x for x in await a.req("GET", "/admin/money/refunds") if o["number"] in json.dumps(x)]; need(len(asked) == 1 and asked[0]["amount"] == o["total"], f"M2: money back asked: {[x.get('amount') for x in asked]}, paid {o['total']}")

        async def upi_fails():
            was = await left(owner, sid, first); c = await fill(rival, (first, 1)); r = await rival.req("POST", "/shop/orders", {**body(c, key()), "payWay": "upi"}); await pay(rival, r["pay"], "failed")
            o = await rival.req("GET", f"/shop/orders/{r['id']}"); need(o["payState"] != "paid", "F4: a failed payment counts as paid"); await refused(go(owner, sid, r["parts"][0]["id"], "accept"), ("404", "409")); n = await left(owner, sid, first); need(was - 1 <= n <= was, f"M3: {was} before, {n} now")

        async def bills():
            o = await buy(pal, (first, 1), (second, 1)); x, y = (next(p for p in o["parts"] if p["store"]["id"] == s) for s in (sid, sid2)); path = f"/shop/orders/{o['id']}/bill"; await refused(pal.req("GET", path), ("404",))
            for p, s, part in ((owner, sid, x["id"]), (other, sid2, y["id"])): await go(p, s, part, "accept"); await go(p, s, part, "packed", media=[await T.photo(p)])
            b = await pal.req("GET", path); now = await pal.req("GET", f"/shop/orders/{o['id']}"); need(sum(d["total"] for d in b["papers"]) == now["total"], f"M1, B5: the bills say {[d['total'] for d in b['papers']]}, paid {now['total']}")
            mine_ = await owner.req("GET", f"/shop/stores/{sid}/orders/{x['id']}/bill"); need("Blue sari" not in json.dumps(mine_), "M4: a store's bill shows another store's product")
            for p, q in ((stranger, path), (third, path), (other, f"/shop/stores/{sid}/orders/{x['id']}/bill"), (other, f"/shop/stores/{sid2}/orders/{x['id']}/bill")): await refused(p.req("GET", q), NO)
            f = await pal.c.request("GET", b["pdf"], headers={"Authorization": f"Bearer {pal.token}", "X-Forwarded-For": pal.ip}); need(f.status_code == 200 and f.content[:4] == b"%PDF", f"B5: the PDF: {f.status_code}")

        async def offer():
            code = f"T{uuid.uuid4().hex[:8].upper()}"; rule = {"bps": 1000, "leastOrder": 1000}; await refused(stranger.req("POST", f"/shop/stores/{sid}/offers", {"name": "Not mine", "rule": rule}), NO)
            x = await owner.req("POST", f"/shop/stores/{sid}/offers", {"name": f"Ten {T.RUN}", "code": code, "rule": rule}); c = await fill(fan, (first, 4)); full = c["total"]; await refused(fan.req("PUT", "/shop/cart", {"offer": code}), ("404", "409"))      # staff haven't said yes
            await a.req("POST", f"/admin/shop/desks/offers/{x['id']}", {"action": "yes", "reason": WHY}); c = await fan.req("PUT", "/shop/cart", {"offer": code}); goods = sum(y["amount"] for y in c["costs"] if y["key"] == "goods"); off = -sum(y["amount"] for y in c["costs"] if y["key"] == "offer")
            need(off == round(goods / 10) > 0 and sum(y["amount"] for y in c["costs"]) == c["total"], f"B4: {off} off {goods}; total {c['total']} from {full}"); o = await fan.req("POST", "/shop/orders", body(c, key())); need(o["total"] == c["total"] == all_of(o), "M1: the order isn't the cart's price with the offer")
            c = await fill(fan, (first, 4)); await fan.req("PUT", "/shop/cart", {"offer": code}); await owner.req("POST", f"/shop/stores/{sid}/offers/{x['id']}/stop"); c2 = await fan.req("GET", "/shop/cart"); need(not any(y["key"] == "offer" for y in c2["costs"]), "B4: a stopped offer still counts")

        def pdf(n):
            """A real PDF of n empty pages."""
            objs = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Count %d/Kids[%s]>>" % (n, b" ".join(b"%d 0 R" % (i + 3) for i in range(n))), *[b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Resources<<>>>>"] * n]; out = b"%PDF-1.4\n"; at = []
            for i, x in enumerate(objs, 1): at.append(len(out)); out += b"%d 0 obj%s endobj\n" % (i, x)
            k = len(out); return out + b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % x for x in at) + b"trailer<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % (len(objs) + 1, k) + b"% " + uuid.uuid4().hex.encode()

        async def send(p, data):
            """A file in parts, as the app sends it."""
            u = await p.req("POST", "/uploads", {"filename": "letter.pdf", "size": len(data), "mime": "application/pdf"}); i = u.get("id") or u["uploadId"]
            r = await p.c.request("PUT", f"/uploads/{i}/chunk?offset=0", content=data, headers={"Authorization": f"Bearer {p.token}", "Content-Type": "application/octet-stream", "X-Forwarded-For": p.ip}); need(r.status_code == 200, f"upload {r.status_code}: {r.text[:90]}")
            return (await p.req("POST", f"/uploads/{i}/complete"))["url"].split("?")[0]

        async def xerox():
            await owner.req("PUT", f"/shop/stores/{sid}/print", {"on": True, "prices": {"a4Black": 200, "spiral": 3000}}); f = await send(buyer, pdf(3))
            b = {"job": "print", "files": [{"media": f, "copies": 2}], "binding": "spiral"}; q = await buyer.req("POST", f"/shop/stores/{sid}/print/quote", b); need(q["total"] == 3 * 2 * 200 + 2 * 3000, f"H1: 3 pages, 2 copies, spiral: {q['total']}")
            await refused(buyer.req("POST", f"/shop/stores/{sid}/print/quote", {**b, "files": [{"media": f, "colour": True}]}), ("409",)); await refused(rival.req("POST", f"/shop/stores/{sid}/print/quote", b), ("400", "403", "404"))      # no colour price; somebody else's file
            b |= {"key": key(), "total": q["total"]}; got = await asyncio.gather(*[buyer.req("POST", f"/shop/stores/{sid}/prints", b) for _ in range(2)]); need(got[0]["id"] == got[1]["id"], "H1: two taps, two jobs"); pid = got[0]["id"]; P = f"/shop/prints/{pid}"
            for p in (stranger, other): await refused(p.req("GET", P), NO); await refused(p.req("POST", P + "/open", {}), NO)
            await refused(owner.req("POST", P + "/open", {}), ("409",)); await owner.req("POST", P + "/accept", {})
            for _ in range(20):
                try: t = (await owner.req("POST", P + "/open", {}))["url"]; break
                except Bad as e:
                    if "being checked" not in str(e): raise
                    await asyncio.sleep(1)
            else: raise Bad("H2: the file was not checked in 20 s")
            one = await owner.c.request("GET", t); two = await owner.c.request("GET", t); need(one.status_code == 200 and one.content[:4] == b"%PDF", f"H2: the store can't open the file: {one.status_code}"); need(two.status_code == 404, "H3: the store's link works twice")
            await owner.req("POST", P + "/printed", {}); code = need((await buyer.req("GET", P))["code"], "H4: no code"); need((await owner.req("GET", P)).get("code") is None, "H4: the store sees the code"); await refused(owner.req("POST", P + "/collect", {"code": "000000" if code != "000000" else "111111"}), ("400",))
            await owner.req("POST", P + "/collect", {"code": code}); need((await buyer.req("GET", P))["filesGone"], "H5: the files are still there"); await refused(owner.req("POST", P + "/open", {}), ("409", "410")); await refused(buyer.req("GET", f), ("401", "403", "404", "410"))

        async def booking():
            S_ = f"/shop/stores/{sid}/booking"; d = await owner.req("PUT", S_, {"on": True, "services": [{"name": "Haircut", "minutes": 60, "price": 20000}], "together": 1, "auto": False}); sv = d["services"][0]["id"]; day = (datetime.now(timezone(timedelta(hours=5, minutes=30))) + timedelta(days=2)).date().isoformat()
            at = (await buyer.req("GET", f"{S_}/times?service={sv}&day={day}"))["items"][0]["at"]; who = (buyer, rival, third, late); got = await asyncio.gather(*[p.req("POST", f"/shop/stores/{sid}/bookings", {"key": key(), "service": sv, "at": at}) for p in who], return_exceptions=True)
            won = [(p, x) for p, x in zip(who, got) if isinstance(x, dict)]; need(len(won) == 1 and all(" 409:" in str(x) for x in got if not isinstance(x, dict)), f"one free place, {len(won)} bookings: {[str(x)[:80] for x in got if not isinstance(x, dict)]}"); p, x = won[0]; X = f"/shop/bookings/{x['id']}"
            need(at not in [y["at"] for y in (await stranger.req("GET", f"{S_}/times?service={sv}&day={day}"))["items"]], "a taken time is still offered"); await refused(stranger.req("GET", X), NO); await refused(other.req("POST", X + "/yes", {}), NO)
            await owner.req("POST", X + "/yes", {}); code = need((await p.req("GET", X))["code"], "no code for the visit"); await refused(owner.req("POST", X + "/came", {"code": "000000" if code != "000000" else "111111"}), ("400",)); await owner.req("POST", X + "/came", {"code": code}); need((await p.req("GET", X))["state"] == "came", "the visit isn't noted")
            at2 = (await buyer.req("GET", f"{S_}/times?service={sv}&day={day}"))["items"][1]["at"]; y = await buyer.req("POST", f"/shop/stores/{sid}/bookings", {"key": key(), "service": sv, "at": at2}); await buyer.req("POST", f"/shop/bookings/{y['id']}/cancel", {}); need(at2 in [z["at"] for z in (await rival.req("GET", f"{S_}/times?service={sv}&day={day}"))["items"]], "a cancelled time isn't free again")

        async def warned():
            D = "/admin/shop/desks/warnings"; r = await a.req("POST", f"{D}/store:{sid2}", {"action": "warn", "reason": "Sent late, says the test", "values": {"mistake": "not_sent"}}); cid = r["id"]; await refused(a.req("POST", f"{D}/store:{sid2}", {"action": "block", "reason": WHY, "values": {"mistake": "fraud"}}), ("409",))      # two warnings come first
            x = await other.req("GET", f"/shop/cases/{cid}"); need(a.id not in json.dumps(x), "J3: the person sees who of the staff it was"); await refused(stranger.req("GET", f"/shop/cases/{cid}"), NO); await refused(stranger.req("POST", f"/shop/cases/{cid}/answer", {"text": "not mine"}), NO)
            x = await other.req("POST", f"/shop/cases/{cid}/answer", {"text": "The courier came late, see the photo", "photos": [(await T.photo(other)).split("?")[0]]}); need(x["state"] == "answered", "J3: my side isn't noted"); await refused(a.req("POST", f"{D}/{cid}", {"action": "yes", "reason": WHY}), ("403", "404", "409")); need((await mine(other, sid2))["state"] == "open", "J3: one warning closed the store")

        for name, k, f in (("shop I1, F5: wallet, the payment told three times", "shopWallet", wallet), ("shop I2: a plan from the wallet", "shopWallet", plan), ("shop F3, M2: UPI on the test page, then the store says no", "shopUpi", upi), ("shop F4: the payment fails", "shopUpi", upi_fails),
                           ("shop B5: bills, two stores, PDF", "shop", bills), ("shop B4: an offer with a code", "shopOffers", offer), ("shop H: print, code, files deleted", "shopPrint", xerox), ("shop: bookings, the last free time", "shopBookings", booking)):
            if k == "shop" or k in extra: await step(name, f())
        if "warnings" in desks: await step("shop J3: a warning and my side", warned())
        else: T.NOT.append("warnings, money off, blocking (J3): the desk isn't in this build")
    finally:
        await step("admin: places put back", place({k: before.get(k) for k in ("shopQuick", "shopNormal", *(k for k in extra if k in OPEN))}))
        for k in reversed(turned): await step("admin: put back", a.turn(k, False))
