"""The reports of 27 Dec (features.bookingReports, OFF): numbers only from real rows, test payments left out, place and service, staff of some places, and the right to take a file out."""
import datetime as dt
import pytest
from app import models as M, models_lift as L, models_shop as S, shop_reports_more as RM
from app.config_resolver import BASE
from app.db import SessionLocal
from app.models_shop_drivers import ShopJob as J
from tests.test_bookings_all import me, staff
from tests.test_shop_orders import k, ok, shop      # noqa: F401

DAY = "2031-03-05"; AT = int(dt.datetime(2031, 3, 5, 12, tzinfo=RM.BA.IST).timestamp() * 1000); MIN = 60_000      # a day of its own, so the sums are exact

@pytest.fixture
def desk(shop, monkeypatch):      # noqa: F811
    monkeypatch.setitem(BASE["features"], "bookingReports", True); x = shop; bid, did = me(x.c, x.buyer), me(x.c, x.other); made = []
    def put(db, r): db.add(r); db.flush(); made.append((type(r), r.id)); return r
    with SessionLocal() as db:
        from app.geo_india import ensure_seed
        ensure_seed(db); own = me(x.c, x.seller)
        s = put(db, S.ShopStore(owner_id=own, name="Ponni Mess", kind="restaurant", state="open", state_code="TN", district="TN:dharmapuri", sent_at=AT, decided_at=AT + MIN)); n = put(db, S.ShopStore(owner_id=own, name="No Mess", kind="restaurant", state="refused", state_code="KA", district="", sent_at=AT, decided_at=AT + MIN))
        put(db, S.ShopStore(owner_id=own, name="Draft", kind="restaurant", state="draft", state_code="TN", district="TN:dharmapuri", at=AT)); of = put(db, S.ShopOffer(store_id=s.id, name="Ten off", rule={"amount": 1000}, state="live"))
        def order(state, service="quick", pay=None, later=None, offer=False, steps=(), total=20000, store=s, zone=None):
            o = put(db, S.ShopOrder(number=f"RP-{k()[-10:]}", buyer_id=bid, key=k(), total=total, pay_way="upi", pay_state="paid", pay_order_id=pay, later_at=later, at=AT, zone_id=zone))
            return put(db, S.ShopOrderPart(order_id=o.id, store_id=store.id, seller_id=own, state=state, service=service, total=total, at=AT, quote={"offer": {"id": of.id, "by": "store"} if offer else None, "off": 1000 if offer else 0}, steps=[{"to": "placed", "at": AT, "who": "B"}, *({"to": t, "at": AT + m * MIN, "who": w} for t, m, w in steps)]))
        test, good, bad = (put(db, M.Order(user_id=bid, kind="shop_order", ref_id="r", amount=20000, provider="razorpay", status=st, test_mode=t, at=AT, paid_at=AT if st == "paid" else None)) for st, t in (("paid", True), ("paid", False), ("failed", False)))
        d = order("delivered", offer=True, pay=good.id, steps=(("accepted", 4, "S"), ("packed", 14, "S"), ("delivered", 30, "D"))); order("delivered", pay=test.id, offer=True); order("cancelled", steps=(("cancelled", 9, "T"),)); order("refused", "standard", steps=(("refused", 6, "S"),)); order("delivered", "collect", later=AT + 86_400_000 * 9)
        put(db, J(order_ref=d.id, work="food", store_id=s.id, driver_id=did, state="delivered", due_at=AT + 25 * MIN, over_at=AT + 30 * MIN, steps=[{"to": "open", "at": AT}, {"to": "taken", "at": AT + 10 * MIN}]))
        for st, who in (("came", 4), ("missed", 3)): put(db, S.ShopBooking(store_id=s.id, user_id=bid, key=k(), what="Table", from_at=AT, people=who, state=st, at=AT))
        r = put(db, L.LiftOrder(number=f"LR-{k()[-10:]}", person_id=bid, driver_id=did, key=k(), service="auto", state="done", state_at=AT + 30 * MIN, km=4, begin_at=AT, end_at=AT, price=9000, state_code="KA", district=None, at=AT, steps=[{"to": "riding", "at": AT + 10 * MIN}]))
        v = put(db, L.LiftVehicle(user_id=did, kind="auto")); put(db, L.LiftAnswer(order_id=r.id, driver_id=did, vehicle_id=v.id, state="yes", at=AT, answered_at=AT + 2 * MIN)); put(db, L.LiftStar(order_id=r.id, by_id=bid, about_id=did, stars=4, at=AT)); db.commit(); x.did, x.mess, x.none = did, s.id, n.id
    yield x
    with SessionLocal() as db:
        for m, i in reversed(made):
            if row := db.get(m, i): db.delete(row); db.flush()
        db.commit()

def get(x, name, q="", h=None, code=200, day=DAY):
    r = x.c.get(f"/admin/shop/reports/{name}?kind=day&day={day}{q}", headers=h or x.admin); assert r.status_code == code, (name, r.status_code, r.text[:300])
    if code == 200 and "format=" not in q: t = r.json(); return [dict(zip(t["header"], row)) for row in t["rows"]]
    return r

def test_off_is_as_before(client, admin):
    assert BASE["features"]["bookingReports"] is False
    for n in RM.MORE: assert client.get(f"/admin/shop/reports/{n}?day={DAY}", headers=admin).status_code == 404, n
    assert client.get(f"/admin/shop/reports/store_sales?day={DAY}&state=TN", headers=admin).status_code == 404 and client.get(f"/admin/shop/reports/store_sales?day={DAY}", headers=admin).status_code == 200
    r = client.get("/admin/shop/desks/reports", headers=admin); assert r.status_code != 200 or not {i["id"] for i in r.json()["rows"]} & set(RM.MORE)

def test_every_report_as_every_file_and_nothing_invented(desk):
    x = desk
    for n in RM.MORE:
        assert get(x, n, day="2032-01-01") == [], n
        for f in ("csv", "xlsx", "pdf"): assert len(get(x, n, f"&format={f}").content) > 60, (n, f)

def test_bookings_are_counted_without_test_payments(desk):
    x = desk; f = {r["How"]: r for r in get(x, "food_orders")}; q = f["Quick"]; assert (q["All"], q["Completed"], q["Money back"], q["Price of the completed ones"]) == ("2", "1", "1", "200.00") and f["Normal"]["Money back"] == "1"
    assert all(int(r["All"]) == sum(int(r[c]) for c in ("Completed", "Not possible", "Cancelled", "Money back", "Missed, failed or time over", "Still open")) for n in RM.KINDS for r in get(x, n))
    t, = get(x, "tables"); assert (t["All"], t["Completed"], t["People who came"]) == ("2", "1", "4") and "Dharmapuri" in t["Place"]
    assert get(x, "takeaway")[0]["Completed"] == "1" and get(x, "booked_later") == [] and get(x, "booked_later", day="2031-03-14")[0]["Kind"] == "Pickup at the store"
    r, = get(x, "ride_bookings"); assert (r["How"], r["Completed"], r["Fares of the completed ones, to the drivers"]) == ("Auto", "1", "90.00")
    z = {r["Kind"]: r for r in get(x, "zones")}; assert z["Table"]["Zone"] == "Outside the drawn zones" and z["Table"]["Completed, of those that ended"] == "50%"

def test_who_joined_offers_and_payments(desk):
    x = desk; j = {(r["Who"], r["Place"]): r for r in get(x, "joined")}; yes = next(r for (w, p), r in j.items() if w == "Restaurants" and "Dharmapuri" in p); no = next(r for (w, p), r in j.items() if "Karnataka" in p)
    assert (yes["Asked in this time"], yes["Allowed"], yes["Refused"]) == ("1", "1", "0") and no["Refused"] == "1"
    o, = get(x, "offers_used"); assert (o["Offer"], o["Who pays for it"], o["Orders or rides"], o["Given away"]) == ("Ten off", "Ponni Mess", "1", "10.00")
    p, = get(x, "payments"); assert (p["For"], p["Started"], p["Paid"], p["Failed"], p["Paid, of those that ended"], p["Amount paid"]) == ("Shop orders", "2", "1", "1", "50%", "200.00")

def test_how_stores_and_drivers_did(desk):
    x = desk; s, = get(x, "store_work"); assert (s["Orders"], s["Minutes to answer, about"], s["Minutes to pack, about"], s["Said no"], s["Never answered"], s["Cancelled later"], s["Stars of this time"]) == ("4", "5", "10", "1", "1", "0", "")
    d = {r["Work"]: r for r in get(x, "driver_work")}; a, b = d["Deliveries"], d["Rides and parcels"]
    assert (a["Asked"], a["Completed"], a["After the promised time"], a["Minutes for one, about"]) == ("", "1", "1", "20") and (b["Asked"], b["Answered"], b["Minutes to answer, about"], b["Stars of this time"], b["After the promised time"]) == ("1", "1", "2", "4.0", "")

def test_place_and_service(desk):
    x = desk; assert get(x, "ride_bookings", "&state=TN") == [] and len(get(x, "ride_bookings", "&state=KA&service=auto")) == 1 and get(x, "ride_bookings", "&service=car") == [] and [r["How"] for r in get(x, "food_orders", "&service=standard")] == ["Normal"]
    assert [r["Work"] for r in get(x, "driver_work", "&district=TN:dharmapuri")] == ["Deliveries"] and {r["Who"] for r in get(x, "joined", "&state=KA")} == {"Restaurants"}
    get(x, "payments", "&state=TN", code=422); get(x, "to_drivers", "&state=TN", code=422); get(x, "gst", "&service=quick", code=422); get(x, "food_orders", "&state=KA&district=TN:dharmapuri", code=422)
    for n in (*RM.BY_ORDER, "lifts"): get(x, n, f"&state=TN&service={RM.SERVICE_OF[n][0]}")
    for n in ("gst", "plans", "opening", "services", "printing", "pickups", "store_fees"): get(x, n, "&state=TN&district=TN:dharmapuri")
    assert len(get(x, "lifts", "&state=KA")) == 1 and get(x, "lifts", "&state=TN") == [] and x.c.get(f"/admin/shop/reports/lifts?kind=day&day={DAY}&state=KA", headers=x.admin).json()["above"] == ["Karnataka"]

def test_staff_see_their_places_and_a_file_needs_the_right(desk):
    x = desk; h, uid = x.other, me(x.c, x.other); get(x, "tables", h=h, code=403); undo = staff(uid, ["shop_money.read"], {"zones": ["KA"], "districts": []})
    try:
        assert get(x, "tables", h=h) == [] and len(get(x, "ride_bookings", h=h)) == 1 and {r["Who"] for r in get(x, "joined", h=h)} == {"Restaurants"}; get(x, "tables", "&state=TN", h=h, code=403); get(x, "payments", h=h, code=403)
        for n in ("tables", "store_sales"):
            for f in ("csv", "xlsx", "pdf"): get(x, n, f"&format={f}", h=h, code=403)
    finally: undo()
    undo = staff(uid, ["shop_money.read"], {"zones": ["TN"], "districts": []})      # the buyer has another state than the store: the order paid with a test payment stays out all the same
    try: assert {r["How"]: r["All"] for r in get(x, "food_orders", h=h)} == {"Quick": "2", "Normal": "1"} and get(x, "store_work", h=h)[0]["Orders"] == "4"
    finally: undo()
    undo = staff(uid, ["shop_money.read", "shop_money.export"])
    try: assert get(x, "tables", "&format=xlsx", h=h).content[:2] == b"PK" and get(x, "store_sales", "&format=pdf", h=h).content[:4] == b"%PDF"
    finally: undo()
