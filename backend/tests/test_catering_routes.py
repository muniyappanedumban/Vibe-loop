"""Food, Catering & Events routes (catering OFF): a caterer and an event planner; the finder, the price, a booking through every state, quotes with versions, papers, the admin tab, and who may see what.
The customer pays the provider directly (owner 28 Dec): "paid" is the customer's word, "got" the provider's."""
from datetime import date, timedelta
import pytest
from sqlalchemy import select
from app import catering as C, models as M, models_shop as S, shop_money as MO
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import ALWAYS, PARTS as SHOP, ok, u

pytestmark = pytest.mark.usefixtures("dated")
ON = ("shopBookings", C.PART, *C.PARTS.values()); DAY = (date.today() + timedelta(days=20)).isoformat(); N = iter(range(100_000))
SETUP = {"type": "company", "cuisines": ["South Indian"], "events": ["wedding", "birthday"], "styles": ["buffet", "served"], "diets": ["jain"], "services": ["delivery", "setup"], "guests": {"least": 50, "most": 1000}, "perDay": 1, "travelKm": 60,
         "menus": [{"name": "Wedding feast", "kind": "mixed", "items": ["Rice", "Sambar", "Chicken curry"], "perGuest": {"veg": 35000, "nonveg": 45000}, "slabs": [{"from": 101, "to": 200, "veg": 32000, "nonveg": 42000}]}, {"name": "Temple lunch", "kind": "veg", "perGuest": {"veg": 20000}}],
         "items": [{"name": "Welcome drinks", "group": "beverages", "amount": 2000, "per": "guest"}, {"name": "Round tables", "group": "equipment", "amount": 50000, "per": "unit"}],
         "staffRates": {"server": {"perHour": 25000, "minHours": 4}, "chef": {"perHour": 50000}}, "travel": {"perKm": 2500, "freeKm": 10, "vehicle": 150000}, "team": [{"role": "head_chef", "name": "Murugan", "experience": "12 years", "languages": ["Tamil"], "phone": "9876543210"}],
         "gallery": [{"kind": "kitchen", "url": "https://example.test/k.jpg"}], "policy": {"cancel": "Half back within a week", "terms": "Water and power at the venue"}, "about": "Weddings and functions around Bengaluru"}

def rule_(db, kind, **r): db.add(S.ShopFeeRule(kind=kind, rule={"on": True, **r}, from_at=0, by_id="admin"))
def key(): return f"cater-key-{next(N):06d}"

@pytest.fixture
def world(client, admin, riya, monkeypatch):
    """Riya's catering company, open; u1 and u2 are customers; the admin's rules: 30 % advance, ₹299 booking fee, 8 % commission, called off within a week keeps all, within 1000 hours a fifth."""
    for p in (*SHOP, *ON): monkeypatch.setitem(BASE["features"], p, True)
    from app.kvutil import kv_put
    with SessionLocal() as db:
        kv_put(db, "shop_area", "IN", {p: True for p in ("shopQuick", "shopNormal")})
        for x in db.scalars(select(M.User)): x.profile = {**(x.profile or {}), "birthDate": "1990-01-01"}
        rule_(db, "cater_advance", bps=3000); rule_(db, "cater_booking", amount=29900, gstBps=1800, gstOnTop=True); rule_(db, "cater_commission", bps=800, gstBps=1800); rule_(db, "cater_cancel", cancelSteps=[{"hoursBefore": 168, "bps": 10000}, {"hoursBefore": 1000, "bps": 2000}]); db.commit()
    s = ok(client.post("/shop/stores", headers=riya, json={"name": "Annam Caterers", "kind": "catering", "address": "1 Gandhi Road", "pin": "560001", "lat": 12.97, "lng": 77.59, "hours": ALWAYS, "services": ["collect"], "orderWays": ["loopvib"]}))
    with SessionLocal() as db: st = db.get(S.ShopStore, s["id"]); st.state = "open"; db.commit()
    class X: pass
    x = X(); x.c, x.admin, x.seller, x.sid = client, admin, riya, s["id"]; x.buyer, x.other = u(client, "u1"), u(client, "u2")
    x.setup = ok(client.put(f"/catering/stores/{x.sid}", headers=riya, json=SETUP))["setup"]; x.menu = x.setup["menus"][0]["id"]; x.drinks, x.tables = (i["id"] for i in x.setup["items"])
    x.need = {"event": "wedding", "day": DAY, "from": "18:00", "until": "22:00", "lat": 12.98, "lng": 77.9, "pin": "563101", "address": "Kalyana Mandapam, 12 Lake Street", "guests": {"veg": 120, "nonveg": 60}, "menuId": x.menu, "items": [{"id": x.drinks}, {"id": x.tables, "qty": 4}], "style": "buffet", "staff": [{"role": "server", "count": 8, "hours": 6}]}
    return x

def book(x, need=None, quote=False, who=None):
    q = ok(x.c.post(f"/catering/providers/{x.sid}/price", headers=who or x.buyer, json=need or x.need))
    return ok(x.c.post(f"/catering/providers/{x.sid}/book", headers=who or x.buyer, json={**(need or x.need), "key": key(), "total": q["total"], "quote": quote})), q

def step(x, bid, s, who, **body): return ok(x.c.post(f"/catering/bookings/{bid}/{s}", headers=who, json=body))

def test_the_finder_the_page_and_the_setup(world):
    x = world; st = ok(x.c.get("/catering/start", headers=x.buyer))
    assert st["on"] and st["map"] is None and st["parts"] == {k: True for k in C.PARTS} and [e["id"] for e in st["events"]] == ["wedding", "birthday"] and st["cuisines"] == ["South Indian"] and [k["id"] for k in st["kinds"]] == ["catering", "event_plan"] and st["mine"] == [] and st["saved"] == []
    assert ok(x.c.get("/catering/start", headers=x.seller))["mine"] == [x.sid]
    rows = ok(x.c.get("/catering/providers", headers=x.buyer, params={"event": "wedding", "lat": 12.98, "lng": 77.9, "guests": 180, "veg": "mixed", "day": DAY}))["rows"]
    assert len(rows) == 1 and rows[0]["id"] == x.sid and rows[0]["kind"] == "catering" and rows[0]["perGuestFrom"] == 20000 and rows[0]["free"] is True and rows[0]["km"] is not None and rows[0]["lat"] == 12.97 and rows[0]["guests"] == {"least": 50, "most": 1000}
    assert ok(x.c.get("/catering/providers", headers=x.buyer, params={"event": "corporate"}))["rows"] == [] and ok(x.c.get("/catering/providers", headers=x.buyer, params={"guests": 20}))["rows"] == [] and ok(x.c.get("/catering/providers", headers=x.buyer, params={"kind": "event_plan"}))["rows"] == []
    p = ok(x.c.get(f"/catering/providers/{x.sid}", headers=x.buyer))
    assert p["name"] == "Annam Caterers" and [m["name"] for m in p["menus"]] == ["Wedding feast", "Temple lunch"] and p["team"] == [{"role": "head_chef", "name": "Murugan", "experience": "12 years", "skills": [], "languages": ["Tamil"], "areas": []}] and p["policy"]["cancel"] == "Half back within a week"
    assert p["licences"] == [] and p["notice"] is None and p["reviews"]["count"] == 0 and p["portfolio"] == [] and "phone" not in str(p["team"])
    mine = ok(x.c.get(f"/catering/stores/{x.sid}", headers=x.seller)); assert mine["setup"]["team"][0]["phone"] == "9876543210" and mine["kind"] == "catering" and {p["paper"] for p in mine["papers"]["papers"]} == {"fssai", "gstin"} and all(p["how"] == "optional" for p in mine["papers"]["papers"])
    assert x.c.get(f"/catering/stores/{x.sid}", headers=x.buyer).status_code == 404
    for bad in ({"events": ["pooja"]}, {"guests": {"least": 500, "most": 50}}, {"items": [{"name": "Thing", "group": "nope", "amount": 1}]}, {"staffRates": {"pilot": {"perHour": 1}}}, {"menus": [{"name": "X", "slabs": [{"from": 10, "to": 5}]}]}):
        assert x.c.put(f"/catering/stores/{x.sid}", headers=x.seller, json=bad).status_code == 422, bad
    d = ok(x.c.get(f"/catering/providers/{x.sid}/days", headers=x.buyer, params={"month": DAY[:7]})); assert any(r["day"] == DAY and r["free"] for r in d["days"]) and d["perDay"] == 1
    ok(x.c.put(f"/catering/stores/{x.sid}", headers=x.seller, json={"blocked": [DAY]})); d = ok(x.c.get(f"/catering/providers/{x.sid}/days", headers=x.buyer, params={"month": DAY[:7]}))
    assert next(r for r in d["days"] if r["day"] == DAY) == {"day": DAY, "free": False, "why": "The provider is not free that day"}

def test_a_wedding_from_asked_to_the_review(world):
    x = world; q = ok(x.c.post(f"/catering/providers/{x.sid}/price", headers=x.buyer, json=x.need)); L = {l["key"]: l for l in q["lines"]}
    assert L["veg_food"]["amount"] == 120 * 35000 and L["slab_adjust"]["amount"] == -540000 and L["beverages"]["amount"] == 180 * 2000 and L["equipment"]["amount"] == 200000 and L["serving_staff"]["amount"] == 8 * 6 * 25000 and "vehicle" in L and L["travel"]["amount"] > 0 and q["estimated"] is True
    assert L["booking_fee"]["amount"] == 29900 and L["booking_fee"]["tax"] == 0 and L["commission"]["payer"] == "provider" and q["advance"] == round(q["total"] * 0.3) and q["free"] is True and q["deadlines"]["urgent"] is False and L["veg_food"]["tax"] == 0      # no GST number: the provider takes none
    assert x.c.post(f"/catering/providers/{x.sid}/book", headers=x.buyer, json={**x.need, "key": key(), "total": q["total"] + 1}).json()["detail"]["code"] == "price_changed"
    v, _ = book(x); bid = v["id"]
    assert v["state"] == "asked" and v["moves"] == ["cancel"] and v["price"]["total"] == q["total"] and "owed" not in v["price"] and all(l["payer"] != "provider" for l in v["price"]["lines"]) and v["place"]["address"].startswith("Kalyana") and v["code"] is None and v["chatId"] == f"cvc_{bid}"
    assert x.c.post(f"/catering/providers/{x.sid}/book", headers=x.buyer, json={**x.need, "key": key(), "total": q["total"]}).status_code == 409      # one event a day: the day is taken now
    assert x.c.get(f"/catering/bookings/{bid}", headers=x.other).status_code == 404      # somebody else
    store_side = ok(x.c.get("/catering/bookings", headers=x.seller, params={"side": "store", "storeId": x.sid}))["rows"]; assert [r["id"] for r in store_side] == [bid] and store_side[0]["customer"]["name"] and store_side[0]["place"] is None and store_side[0]["price"]["owed"] > 0 and set(store_side[0]["moves"]) == {"yes", "no", "quote"}
    v = step(x, bid, "yes", x.seller, km=31.5); assert v["state"] == "pay" and v["km"] == 31.5 and v["estimated"] is False and v["history"][-1]["state"] == "pay" and v["deadlines"]["advanceBy"] > v["now"] and [p["kind"] for p in v["papers"]] == ["confirmation"]
    assert x.c.post(f"/catering/bookings/{bid}/prep", headers=x.seller, json={}).status_code == 409 and x.c.post(f"/catering/bookings/{bid}/paid", headers=x.seller, json={"which": "advance"}).status_code == 409
    v = step(x, bid, "paid", x.buyer, which="advance", how="upi", note="Paid to the owner's UPI"); assert v["state"] == "paying" and v["pay"]["said"]["advance"]["amount"] == q["advance"] and v["pay"]["confirmed"] == {}
    v = step(x, bid, "got", x.seller); assert v["state"] == "yes" and v["pay"]["confirmed"]["advance"]["amount"] == q["advance"] and [p["kind"] for p in v["papers"]] == ["confirmation", "receipt_advance", "proforma"]
    assert ok(x.c.get(f"/catering/bookings/{bid}", headers=x.buyer))["code"] and ok(x.c.get(f"/catering/bookings/{bid}", headers=x.seller))["place"]["address"].startswith("Kalyana")      # confirmed: the customer has the code, the provider reads the address
    for s_, to in (("prep", "prep"), ("ready", "ready"), ("start", "going")): assert step(x, bid, s_, x.seller)["state"] == to
    v = step(x, bid, "paid", x.buyer, which="final", how="cash"); assert v["state"] == "going" and set(v["pay"]["said"]) == {"advance", "final"}
    v = step(x, bid, "done", x.seller, share=True, photos=["https://example.test/e1.jpg"]); assert v["state"] == "came" and v["papers"][-1]["kind"] == "invoice" and "got" in v["moves"]
    v = step(x, bid, "got", x.seller); assert v["pay"]["confirmed"]["final"]["amount"] == q["balance"] and v["papers"][-1]["kind"] == "receipt_final"
    assert x.c.post(f"/catering/bookings/{bid}/review", headers=x.buyer, json={"stars": {"food": 5}}).status_code == 422
    v = step(x, bid, "review", x.buyer, stars={"food": 5, "taste": 5, "staff": 4, "overall": 5, "nope": 3}, text="Everything on time, the sambar was the talk of the hall"); assert v["review"]["stars"] == {"food": 5, "taste": 5, "staff": 4, "overall": 5} and "review" not in v["moves"]
    v = step(x, bid, "reply", x.seller, text="Thank you, it was a joy"); assert v["review"]["reply"] == "Thank you, it was a joy"
    with SessionLocal() as db: assert db.scalar(select(M.Review).where(M.Review.target_id == x.sid, M.Review.context == "catering")).rating == 5
    p = ok(x.c.get(f"/catering/providers/{x.sid}", headers=x.other)); assert p["reviews"]["count"] == 1 and p["reviews"]["aspects"]["taste"] == 5.0 and p["portfolio"][0]["guests"] == 180 and p["portfolio"][0]["photos"] == ["https://example.test/e1.jpg"] and p["done"] == 1
    ps = ok(x.c.get(f"/catering/bookings/{bid}/papers", headers=x.buyer)); assert [p["kind"] for p in ps] == ["confirmation", "receipt_advance", "proforma", "invoice", "receipt_final"] and all("lines" not in p and p["no"] for p in ps) and len({p["no"] for p in ps}) == 5
    r = x.c.get(f"/catering/bookings/{bid}/papers/invoice.pdf", headers=x.buyer); assert r.status_code == 200 and r.headers["content-type"] == "application/pdf" and r.content[:4] == b"%PDF"
    assert x.c.get(f"/catering/bookings/{bid}/papers/credit_note.pdf", headers=x.buyer).status_code == 404 and x.c.get(f"/catering/bookings/{bid}/papers/invoice.pdf", headers=x.other).status_code == 404
    r = x.c.get(f"/admin/catering/bookings/{bid}/papers/invoice.pdf", headers=x.admin); assert r.status_code == 200 and r.content[:4] == b"%PDF" and x.c.get(f"/admin/catering/bookings/{bid}/papers/invoice.pdf", headers=x.buyer).status_code in (401, 403)
    assert ok(x.c.get("/admin/catering/audit", headers=x.admin, params={"bid": bid}))["rows"][0]["what"] == "cater.admin.paper"
    assert ok(x.c.get("/catering/bookings", headers=x.buyer, params={"past": False}))["rows"][0]["id"] == bid

def test_quotes_with_versions_then_the_frozen_price_and_a_cancellation(world):
    x = world; need = {**x.need, "day": (date.fromisoformat(DAY) + timedelta(days=1)).isoformat()}; v, q0 = book(x, need, quote=True); bid = v["id"]
    assert v["state"] == "quoteNeed" and set(ok(x.c.get(f"/catering/bookings/{bid}", headers=x.seller))["moves"]) == {"quote", "no"}
    v = step(x, bid, "quote", x.seller, discount=100000, extras=[{"name": "Ice cream counter", "amount": 400000}], note="With the ice cream you asked about"); qu = v["quotes"][-1]
    assert v["state"] == "quoteSent" and qu["v"] == 1 and qu["state"] == "sent" and qu["total"] == q0["total"] - 100000 + 400000 and {l["key"]: l for l in qu["price"]["lines"]}["discount"]["amount"] == -100000 and v["papers"][-1]["kind"] == "quotation" and v["moves"] == ["quote", "no"] and ok(x.c.get(f"/catering/bookings/{bid}", headers=x.buyer))["moves"] == ["accept", "change", "cancel"]
    v = step(x, bid, "change", x.buyer, note="No ice cream, two more servers"); assert v["state"] == "quoteNeed" and v["quotes"][-1]["state"] == "changed" and v["quotes"][-1]["change"] == "No ice cream, two more servers"
    v = step(x, bid, "quote", x.seller, discount=150000); assert v["quotes"][-1]["v"] == 2 and v["quotes"][-1]["total"] == q0["total"] - 150000 and v["papers"][-1]["title"] == "Revised quotation 2"
    with SessionLocal() as db: rule_(db, "cater_adjust", name="Rule changed after the quote", bps=2000); db.commit()      # a new admin rule: the quote must not move
    v = step(x, bid, "accept", x.buyer); assert v["state"] == "pay" and v["price"]["total"] == q0["total"] - 150000 and v["quotes"][-1]["state"] == "accepted" and "special" not in {l["key"] for l in v["price"]["lines"]}
    cmp_ = ok(x.c.get("/catering/compare", headers=x.buyer, params={"ids": bid}))["rows"]; assert cmp_[0]["total"] == q0["total"] - 150000 and cmp_[0]["quoteV"] == 2 and cmp_[0]["provider"]["name"] == "Annam Caterers"
    assert ok(x.c.get("/catering/compare", headers=x.other, params={"ids": bid}))["rows"] == []
    v = step(x, bid, "cancel", x.buyer, note="The date moved"); assert v["state"] == "cancelAsk" and set(ok(x.c.get(f"/catering/bookings/{bid}", headers=x.seller))["moves"]) == {"cancelYes", "cancelNo"}
    v = step(x, bid, "cancelNo", x.seller, note="Let us talk first"); assert v["state"] == "pay"
    v = step(x, bid, "cancel", x.buyer); v = step(x, bid, "cancelYes", x.seller); assert v["state"] == "cancelled" and v["refund"] == {"paid": 0, "keeps": 0, "back": 0, "hoursBefore": v["refund"]["hoursBefore"], "at": v["refund"]["at"]}      # nothing was paid: nothing to give back, nothing kept
    assert ok(x.c.get("/catering/bookings", headers=x.buyer))["rows"][0]["state"] == "cancelled"

def test_paid_then_called_off_keeps_half_and_the_refund_is_written(world):
    x = world; need = {**x.need, "day": (date.fromisoformat(DAY) + timedelta(days=2)).isoformat()}; v, q = book(x, need); bid = v["id"]
    step(x, bid, "yes", x.seller); step(x, bid, "paid", x.buyer, which="advance"); v = step(x, bid, "got", x.seller); assert v["state"] == "yes"
    v = step(x, bid, "cancel", x.buyer, note="Called off"); v = step(x, bid, "cancelYes", x.seller)
    assert v["state"] == "refundDue" and v["refund"]["paid"] == q["advance"] and v["refund"]["keeps"] == MO.half_up(q["total"] * 2000, 10000) and v["refund"]["back"] == q["advance"] - v["refund"]["keeps"] and v["papers"][-1]["kind"] == "credit_note"
    v = step(x, bid, "refunded", x.seller, how="upi"); assert v["state"] == "refunded" and v["refund"]["paidAt"] and v["papers"][-1]["kind"] == "refund"
    r = x.c.get(f"/catering/bookings/{bid}/papers/refund.pdf", headers=x.buyer); assert r.status_code == 200 and r.content[:4] == b"%PDF"

def test_an_event_planner_shares_the_rows_and_the_routes(world):
    x = world; s = ok(x.c.post("/shop/stores", headers=x.seller, json={"name": "Vanam Events", "kind": "event_plan", "address": "2 MG Road", "pin": "560001", "lat": 12.96, "lng": 77.58, "hours": ALWAYS, "services": ["collect"], "orderWays": ["loopvib"]}))
    with SessionLocal() as db: st = db.get(S.ShopStore, s["id"]); st.state = "open"; db.commit()
    su = ok(x.c.put(f"/catering/stores/{s['id']}", headers=x.seller, json={"type": "event_planner", "events": ["wedding"], "styles": ["full"], "guests": {"least": 20}, "items": [{"name": "Mandap and flowers", "group": "decoration", "amount": 2000000, "per": "event"}, {"name": "Photo and video team", "group": "photo", "amount": 1500000, "per": "event"}]}))["setup"]
    assert [k["id"] for k in ok(x.c.get("/catering/providers", headers=x.buyer, params={"kind": "event_plan"}))["rows"]] == [s["id"]] and len(ok(x.c.get("/catering/providers", headers=x.buyer))["rows"]) == 2
    need = {"event": "wedding", "day": DAY, "guests": {"veg": 180}, "items": [{"id": i["id"]} for i in su["items"]], "style": "full"}; q = ok(x.c.post(f"/catering/providers/{s['id']}/price", headers=x.buyer, json=need)); L = {l["key"]: l for l in q["lines"]}
    assert L["decoration"]["amount"] == 2000000 and L["photo_video"]["amount"] == 1500000 and "veg_food" not in L and q["total"] == 3500000 and L["booking_fee"]["amount"] == 29900 and q["staff"]["suggested"][0]["role"] == "server"
    v = ok(x.c.post(f"/catering/providers/{s['id']}/book", headers=x.buyer, json={**need, "key": key(), "total": q["total"]})); assert v["kind"] == "event_plan" and v["eventName"] == "Wedding" and v["state"] == "asked"
    with SessionLocal() as db: assert db.get(S.ShopBooking, v["id"]).what == "Event: Wedding"
    assert ok(x.c.get(f"/catering/licences/{s['id']}", headers=x.buyer)) == {"module": "event_plan", "licences": [], "notice": None}

def test_the_admin_tab_kinds_licences_money_and_audit(world):
    x = world; v, q = book(x); bid = v["id"]; step(x, bid, "yes", x.seller)
    assert x.c.get("/admin/catering/overview", headers=x.buyer).status_code in (401, 403)
    o = ok(x.c.get("/admin/catering/overview", headers=x.admin)); assert o["on"] is True and o["providers"] == {"open": 1} and o["bookings"] == {"pay": 1} and o["open"]["disputes"] == 0
    rows = ok(x.c.get("/admin/catering/providers", headers=x.admin))["rows"]; assert rows[0]["id"] == x.sid and rows[0]["kind"] == "catering" and rows[0]["type"] == "company" and {p["paper"] for p in rows[0]["papers"]} == {"fssai", "gstin"} and rows[0]["team"] == 1 and rows[0]["menus"] == 2
    ks = ok(x.c.get("/admin/catering/kinds", headers=x.admin))["kinds"]; assert ks["events"]["wedding"] == "Wedding" and ks["licences"]["catering"] == {"fssai": True, "gstin": True, "business_reg": False, "udyam": False} and ks["footer"]["catering"] == {"text": "", "on": False}
    for bad in ({"money": {}}, {"kinds": {}}, {"events": ["x"]}, {"slabs": [[5, 1]]}, {"licences": {"catering": {"fssai": "yes"}}}, {"footer": {"catering": {"text": "x" * 601}}}, {"staffing": {"buffet": {"server": -1}}}):
        assert x.c.put("/admin/catering/kinds", headers=x.admin, json={"kinds": bad}).status_code == 422, bad
    ks = ok(x.c.put("/admin/catering/kinds", headers=x.admin, json={"kinds": {"events": {**ks["events"], "pooja": "Pooja at home"}, "licences": {"catering": {"fssai": False}}, "footer": {"catering": {"text": "Licences are checked by LoopVib staff, not by the government.", "on": True}}}}))["kinds"]
    assert ks["events"]["pooja"] == "Pooja at home" and ks["licences"]["catering"]["fssai"] is False and ks["licences"]["catering"]["gstin"] is True and ks["footer"]["catering"]["on"] is True
    assert ok(x.c.get(f"/catering/providers/{x.sid}", headers=x.buyer))["notice"] == {"text": "Licences are checked by LoopVib staff, not by the government."} and ok(x.c.get(f"/catering/licences/{x.sid}", headers=x.buyer))["module"] == "catering"
    ok(x.c.put(f"/catering/stores/{x.sid}", headers=x.seller, json={"events": ["pooja"]}))      # the new kind can be chosen at once
    b = ok(x.c.get("/admin/catering/bookings", headers=x.admin, params={"state": "pay"})); assert b["total"] == 1 and b["rows"][0]["id"] == bid and b["rows"][0]["owed"] == q["owed"] and b["rows"][0]["store"]["name"] == "Annam Caterers"
    assert x.c.post(f"/admin/catering/bookings/{bid}/outsideYes", headers=x.admin, json={}).status_code == 409      # nothing said paid yet
    assert x.c.post(f"/admin/catering/bookings/{bid}/cancel", headers=x.admin, json={"note": "x"}).status_code == 400
    a = ok(x.c.post(f"/admin/catering/bookings/{bid}/cancel", headers=x.admin, json={"note": "The hall burnt down"})); assert a["state"] == "cancelled" and a["history"][-1] == {**a["history"][-1], "by": "admin", "why": "The hall burnt down"}
    assert ok(x.c.get(f"/catering/bookings/{bid}", headers=x.buyer))["state"] == "cancelled"
    m = ok(x.c.get("/admin/catering/money", headers=x.admin, params={"month": DAY[:7]})); assert m["sums"] == {"fees": 0, "commission": 0, "owed": 0} and m["subscriptions"] == []
    au = ok(x.c.get("/admin/catering/audit", headers=x.admin, params={"bid": bid}))["rows"]; assert au[0]["what"] == "cater.admin.cancel" and au[0]["bid"] == bid and au[0]["storeId"] == x.sid and au[0]["old"] == "pay" and au[0]["new"] == "cancelled" and au[0]["reason"] == "The hall burnt down"
    assert [r["what"] for r in au][::-1] == ["cater.book", "cater.yes", "cater.admin.cancel"]

def test_off_means_404_and_a_running_booking_goes_on(world, monkeypatch):
    x = world; v, q = book(x); bid = v["id"]
    monkeypatch.setitem(BASE["features"], C.PART, False)
    assert ok(x.c.get("/catering/start", headers=x.buyer)) == {"on": False}
    for path in ("/catering/providers", f"/catering/providers/{x.sid}", "/catering/bookings", "/catering/saved", f"/catering/stores/{x.sid}"):
        assert x.c.get(path, headers=x.seller if "/stores/" in path else x.buyer).status_code == 404, path
    assert ok(x.c.get("/admin/catering/overview", headers=x.admin))["on"] is False      # the admin still sees the tab, with the switch off
    assert x.c.post(f"/catering/providers/{x.sid}/price", headers=x.buyer, json=x.need).status_code == 404 and x.c.post(f"/catering/providers/{x.sid}/book", headers=x.buyer, json={**x.need, "key": key(), "total": 1}).status_code == 404
    assert step(x, bid, "yes", x.seller)["state"] == "pay" and ok(x.c.get(f"/catering/bookings/{bid}", headers=x.buyer))["state"] == "pay"      # what runs, runs
    monkeypatch.setitem(BASE["features"], C.PART, True); monkeypatch.setitem(BASE["features"], C.PARTS["quotes"], False)
    assert x.c.post(f"/catering/providers/{x.sid}/book", headers=x.buyer, json={**x.need, "day": (date.fromisoformat(DAY) + timedelta(days=3)).isoformat(), "key": key(), "total": 1, "quote": True}).status_code == 404 and x.c.get("/catering/compare", headers=x.buyer, params={"ids": bid}).status_code == 404
    monkeypatch.setitem(BASE["features"], C.PARTS["staff"], False); q2 = ok(x.c.post(f"/catering/providers/{x.sid}/price", headers=x.buyer, json={**x.need, "day": (date.fromisoformat(DAY) + timedelta(days=3)).isoformat()})); assert "serving_staff" not in {l["key"] for l in q2["lines"]}
    assert ok(x.c.put("/catering/saved", headers=x.buyer, json={"ids": [x.sid, "nope"]})) == {"ids": [x.sid]} and ok(x.c.get("/catering/start", headers=x.buyer))["saved"] == [x.sid]
