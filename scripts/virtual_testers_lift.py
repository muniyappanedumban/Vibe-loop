"""Steps for virtual_testers.py: an own-way lift from search to the end, the last seat for two, and the parts of 17 Dec (our team, colleges, figures of our other apps).
The checked drivers, the open state and the fee of zero are put straight into the LOCAL database (DATABASE_URL on this machine): their papers, the vehicle check, the states' permission
for paid lifts and real fees are tested in backend/tests, and are printed here as NOT COVERED."""
import asyncio, os, sys, time, uuid
from urllib.parse import urlsplit

WHY = "virtual testers, local copy"; LIFT = ("lift", "liftWay", "liftPlanned"); NEW = ("employees", "campusBuzz", "institutions", "brandFigures")
A, B = {"lat": 12.0, "lng": 78.0, "name": "Salem", "text": "7 Lake Road"}, {"lat": 12.2, "lng": 78.0, "name": "Erode", "text": "Blue gate"}
def key() -> str: return f"vt-{uuid.uuid4().hex}"

def prepare(drivers: list[str]) -> list[str]:
    """→ the vehicle of each driver. Only on this machine."""
    url = os.environ.get("DATABASE_URL", "")
    if (urlsplit(url).hostname or "") not in ("127.0.0.1", "localhost", "::1"): raise RuntimeError("DATABASE_URL of the local copy isn't set")
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend"))
    from app import crypto_store as C, geo_india as G, lift as F, main, models as M, models_lift as L, models_shop as S      # noqa: F401
    from app.db import SessionLocal
    from app.kvutil import kv_put
    from app.models_shop_drivers import ShopDriver
    out = []
    with SessionLocal() as db:
        kv_put(db, "lift", "area", {"TN": {p: True for p in F.PARTS}}); kv_put(db, "lift", "prices", {"IN": {s: {"start": 1000, "least": 200, "most": 1000} for s in L.SERVICES}})
        for n, p in enumerate((A, B)): db.merge(G.GeoPin(pin=f"99999{n}", state_code="TN", district_id="TN:salem", office="Test", demo=False, lat=p["lat"], lng=p["lng"]))
        db.add(S.ShopFeeRule(kind="lift_person", rule={"on": True, "scope": {}, "amount": 0}, from_at=1, by_id="virtual_testers"))
        r = db.get(M.KV, ("shop", "drivers")); kv_put(db, "shop", "drivers", {**((r.value or {}) if r else {}), "papers": []})      # no papers are asked of made-up drivers
        for uid in drivers:
            db.merge(ShopDriver(user_id=uid, state="open", vehicle="two", works=["rides"], allowed=["rides"], pin="636701", town="Salem", lat=A["lat"], lng=A["lng"], km=15, on_since=M.now_ms(), helper_enc=C.encrypt('{"name": "Amma", "phone": "9000000001"}'), version=1))
            v = L.LiftVehicle(user_id=uid, kind="car", name="Swift", seats=3, works=list(L.SERVICES), per_km=400, state="open", plate_enc=C.encrypt("TN30AB1234"), plate_hash=key()); db.add(v); db.flush(); out.append(v.id)
        db.commit()
    return out

async def run(T, a, ps):
    need, refused, step, NO = T.need, T.refused, T.step, ("403", "404"); have = {x["id"]: x.get("switchOn") for x in (await a.req("GET", "/admin/features/center"))["items"]}
    async def parts(names, go):
        missing = [k for k in names if k not in have]
        if missing: T.NOT.append(f"{names[0]}: this build has no switch {', '.join(missing)}"); return
        turned = [k for k in names if not have[k]]
        for k in turned: await step(f"admin: {k} on", a.turn(k, True))
        try: await go()
        finally:
            for k in reversed(turned): await step("admin: put back", a.turn(k, False))

    if have.get("lift") is False: await step("Lift: OFF, every address refuses", refused(ps[0].req("POST", "/lift/search", {"from": A, "to": B}), NO))
    async def lifts():
        n = min(len(ps) // 4, 10); groups = [ps[i * 4:i * 4 + 4] for i in range(n)]      # a driver, two who want to go, a stranger
        try: cars = await asyncio.to_thread(prepare, [g[0].id for g in groups])
        except Exception as e: T.NOT.append(f"Lift: the local database could not be prepared ({type(e).__name__}: {str(e)[:120]})"); return
        T.NOT.extend(("Lift: the driver's papers, the vehicle check, paid lifts with a state's permission, real fees and tips", "Lift: live place on the road, voice, parcels"))
        async def one(g, car, i):
            driver, u, rival, stranger = g
            async def way():
                at = int(time.time() * 1000) + 3_600_000 + i * 60_000
                t = await driver.req("POST", "/lift/trips", {"key": key(), "vehicleId": car, "from": A, "to": B, "leaveAt": at, "seats": 1, "perKm": 300})
                found = (await u.req("POST", "/lift/search", {"from": A, "to": B, "service": "way", "laterAt": at}))["people"]; need(found, "no trip is found on the same way"); need("TN30" not in str(found), "the number plate shows in the search")
                want = lambda p: p.req("POST", "/lift/orders", {"key": key(), "service": "way", "from": A, "to": B, "tripId": t["id"]})
                orders = [await want(u), await want(rival)]
                for o in orders: await driver.req("POST", f"/lift/orders/{o['id']}/answer", {"yes": True})
                async def press(p, o):
                    q = (await p.req("GET", f"/lift/orders/{o['id']}"))["answers"]; need(q, "the driver's yes doesn't show"); return await p.req("POST", f"/lift/orders/{o['id']}/pick", {"answerId": q[0]["id"]})
                got = await asyncio.gather(press(u, orders[0]), press(rival, orders[1]), return_exceptions=True); won = [k for k, r in enumerate(got) if not isinstance(r, Exception)]
                need(len(won) == 1, f"the last seat went to {len(won)} people: {[str(r)[:90] for r in got]}"); p, o = (u, rival)[won[0]], orders[won[0]]; s = await p.req("GET", f"/lift/orders/{o['id']}")
                need(s["state"] == "booked" and s["driver"]["vehicle"]["plate"] == "TN30AB1234", f"not booked: {s['state']}"); await refused(stranger.req("GET", f"/lift/orders/{o['id']}"), NO)
                go = lambda to, **f: driver.req("POST", f"/lift/orders/{o['id']}/step", {"to": to, **f})
                await go("here"); await refused(go("riding", code="xxxx"), ("409",)); await go("riding", code=s["code"]); d = await go("done"); need(d["state"] == "done" and d["from"]["text"] == "", "the address stays after the end")
                need((await p.req("GET", "/lift/orders?over=true"))["items"][0]["id"] == o["id"], "it isn't in the history")
            await step("Lift: own way, two want the last seat, one rides to the end", way())
        await asyncio.gather(*[one(g, c, i) for i, (g, c) in enumerate(zip(groups, cars))])
    await parts(LIFT, lifts)

    async def new():
        boss, w, x = ps[0], ps[1], ps[2]
        async def team():
            e = await a.req("POST", "/admin/team/invite", {"handle": w.handle, "brand": "loopvib", "job": "Cook"}); i = e["id"]; need("place" not in e, "something is kept before the yes"); p = f"/me/work/{i}"
            await refused(a.req("PUT", f"/admin/team/{i}", {"place": "Goa", "reason": WHY}), ("409",)); v = (await w.req("GET", "/me/work"))["version"]; await refused(x.req("POST", f"{p}/yes", {"agree": True, "version": v}), NO)
            await w.req("POST", f"{p}/yes", {"agree": True, "version": v}); await w.req("POST", f"{p}/tap"); await w.req("POST", f"{p}/tap"); r = await w.req("POST", f"{p}/ask", {"kind": "leave", "day": "2027-01-04", "what": "A wedding"})
            await a.req("POST", f"/admin/team/records/{r['id']}/decide", {"yes": True}); await a.req("POST", f"/admin/team/{i}/pay", {"month": "2026-11", "basic": 100, "reason": WHY}); await refused(w.req("GET", "/admin/team"), NO)
            need([k["kind"] for k in (await w.req("POST", f"{p}/take-back"))["kept"]] == ["pay"], "more than the pay record stays after taking the yes back")
        async def college():
            i = (await boss.req("POST", "/institutions", {"name": f"Test college {T.RUN}", "kind": "college", "city": "Salem", "state": "Tamil Nadu", "proof": "made-up, for the testers"}))["id"]; await refused(boss.req("GET", f"/institutions/{i}/report"), NO)
            await a.req("POST", f"/admin/institutions/{i}/decide", {"yes": True, "reason": WHY}); many = ps[1:31]
            await asyncio.gather(*[q.req("POST", f"/institutions/{i}/join", {"role": "student"}) for q in many])
            for q in many: await boss.req("POST", f"/institutions/{i}/members/{q.id}", {"state": "in"})
            r = await boss.req("GET", f"/institutions/{i}/report"); need(r["people"] == (len(many) // 10 * 10 if len(many) >= 20 else None), f"the report says {r['people']} for {len(many)}"); await refused(x.req("GET", f"/institutions/{i}/report"), NO)
        async def figures():
            b = next(iter((await a.req("GET", "/admin/brand-figures"))["brands"])); await a.req("PUT", "/admin/brand-figures", {"brand": b, "month": "2026-11", "values": {"sales": 500}, "reason": WHY})
            need((await a.req("GET", f"/admin/brand-figures?brand={b}"))["items"][0]["values"]["sales"]["n"] == 500, "the number isn't there"); await refused(x.req("GET", "/admin/brand-figures"), NO)
        await step("our team: written yes, a day, leave, pay record, yes taken back", team()); await step("a college: asked, checked, members, report", college()); await step("figures of our other apps", figures())
        T.NOT.append("students under 18 and a parent's yes: backend/tests/test_institutions.py only (all testers are adults)")
    await parts(NEW, new)
