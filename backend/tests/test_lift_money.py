"""The money of Lift: only LoopVib's fees, each once, back by rule; tips are a note. No real gateway: the sandbox page."""
import pytest
from sqlalchemy import select
from app import lift as F, lift_money as LM, models as M, models_lift as L, models_recon as RR, models_shop as S, shop_pay as SP
from app.config_resolver import BASE
from app.db import SessionLocal
from app.journal import JournalEntry as E, JournalLine as JL
from app.models_shop_drivers import ShopDriver
from tests.test_lift import do, lift, ok, pick, see, want, yes      # noqa: F401
from tests.test_shop_drivers import people      # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")

@pytest.fixture()
def our_gst(client, monkeypatch):
    """LoopVib has its GST number: only then is there GST inside a fee."""
    from app import gst; monkeypatch.setattr(gst, "on", lambda db: True)

def rule(kind, amount=None, **r):
    with SessionLocal() as db: x = S.ShopFeeRule(kind=kind, rule={"on": True, "scope": {}, **({"amount": amount} if amount is not None else {}), **r}, from_at=1, by_id="t"); db.add(x); db.commit(); return x.id

@pytest.fixture()
def x(lift, monkeypatch):      # noqa: F811
    from app import sandbox
    monkeypatch.setattr(sandbox, "enabled", lambda: True); monkeypatch.setattr(F, "money", lambda: LM); monkeypatch.setitem(BASE["features"], "shopWallet", True); LM.ready()
    with SessionLocal() as db:
        for r in db.scalars(select(S.ShopFeeRule).where(S.ShopFeeRule.kind.in_(LM.KEYS.values()), S.ShopFeeRule.until_at.is_(None))): r.until_at = 2
        for d in db.scalars(select(ShopDriver)): d.state, d.decided_at = "open", 100
        db.commit()
    return lift

def settle(oid):
    """What the verified webhook does."""
    from app.routes_money import mark_paid
    with SessionLocal() as db: o = db.get(M.Order, oid); mark_paid(db, oid, o.provider, o.amount); db.commit()
def fee(once):
    with SessionLocal() as db: f = db.scalar(select(L.LiftFee).where(L.LiftFee.once == once)); return (f.state, f.amount, f.gst) if f else None
def backs(oid):
    with SessionLocal() as db: return [r.amount for r in db.scalars(select(RR.Refund).where(RR.Refund.order_id == oid))]
def booked(x, **f):
    o = want(x, **f); yes(x, o); r = pick(x, o); settle(r["pay"]["orderId"]); assert see(x, o)["state"] == "booked"; return o, r["pay"]["orderId"]
def ride(x, o): do(x, o, "here"); do(x, o, "riding", code=see(x, o)["code"]); return do(x, o, "done")

def test_not_set_is_not_there_and_nought_is_free(x):
    want(x, code=409); rule("lift_person", on=True); want(x, code=409)      # a rule without an amount is not set either
    rule("lift_person", 0, scope={"state": ["TN"]}); o = want(x); yes(x, o); r = pick(x, o); assert r["state"] == "booked" and r["pay"] is None and fee(f"person:{o['id']}") is None

def test_no_gst_number_no_gst_in_a_fee(x):
    """The price, the books and the bill say the same: the bill says no GST was taken."""
    rule("lift_person", 500, gstBps=1800); o = want(x); yes(x, o); settle(pick(x, o)["pay"]["orderId"]); assert fee(f"person:{o['id']}") == ("paid", 500, 0)
    with SessionLocal() as db: r = next(r for r in SP.rules(db) if r["kind"] == "lift_person"); assert r["amount"] == 500 and "gstBps" not in r

def test_the_fee_is_taken_once_and_the_fare_is_never_ours(x, our_gst):
    rule("lift_person", 500, gstBps=1800); rule("lift_driver", bps=200, gstBps=1800); o = want(x); p = yes(x, o)["price"]; a = pick(x, o); b = ok(x.c.post(f"/lift/orders/{o['id']}/pick", headers=x.u, json={})); assert a["pay"] == b["pay"] and set(a["pay"]) == {"payUrl", "orderId", "testMode", "amount"} and a["pay"]["amount"] == 500
    settle(a["pay"]["orderId"]); settle(a["pay"]["orderId"]); assert fee(f"person:{o['id']}") == ("paid", 500, 76)
    d = ride(x, o); n = (p * 200 + 5000) // 10_000; assert d["driverFee"] == n and fee(f"driver:{o['id']}")[:2] == ("paid", n); do(x, o, "done")
    with SessionLocal() as db:
        assert [(w["kind"], w["amount"]) for w in SP.wallet(db, x.did, "driver")] == [("fee", -n)] and "still owed" in LM.driver_why(db, x.did, None)      # it may go below nought, then nothing new comes
        assert not any(abs(l.amount) == p for l in db.scalars(select(JL).join(E, E.id == JL.entry_id).where(E.ref.in_((o["id"], a["pay"]["orderId"])))))
    r = ok(x.c.get(f"/lift/orders/{o['id']}/receipt", headers=x.u)); assert r["fare"] == p and r["fee"]["amount"] == 500 and ok(x.c.get(f"/lift/orders/{o['id']}/receipt", headers=x.d))["fee"]["amount"] == n
    assert x.c.get(f"/lift/orders/{o['id']}/receipt", headers=x.u2).status_code == 404 and x.c.get(f"/lift/orders/{o['id']}/receipt?format=pdf", headers=x.u).content[:4] == b"%PDF"
    from app.shop_papers import day_of; import datetime as dt; day = dt.datetime.strptime(day_of(M.now_ms()), "%d %b %Y").strftime("%Y-%m-%d"); m = ok(x.c.get(f"/lift/driver/money?day={day}", headers=x.d)); assert m["fares"] == p and m["fees"] == n and "personFee" not in str(m)
    assert x.c.get(f"/lift/driver/money?day={day}&format=csv", headers=x.d).status_code == 200 and ok(x.c.get(f"/lift/driver/money?day={day}", headers=x.u))["items"] == []

@pytest.mark.parametrize("who,keep,back", [("driver", False, True), ("person", False, True), ("person", True, False)])
def test_who_cancels_decides_about_the_fee(x, monkeypatch, who, keep, back):
    rule("lift_person", 500); real = SP.settings; monkeypatch.setattr(SP, "settings", lambda db: {**real(db), "liftKeepFee": keep}); o, pay = booked(x)
    for _ in range(2): assert x.c.post(f"/lift/orders/{o['id']}/cancel", headers=x.d if who == "driver" else x.u, json={"why": "Flat tyre"}).status_code == 200
    assert backs(pay) == ([500] if back else []) and fee(f"person:{o['id']}")[0] == ("back" if back else "paid")

def test_money_that_comes_too_late_goes_back(x):
    rule("lift_person", 500); o = want(x); yes(x, o); pay = pick(x, o)["pay"]["orderId"]; ok(x.c.post(f"/lift/orders/{o['id']}/cancel", headers=x.u, json={})); assert fee(f"person:{o['id']}")[0] == "ended"
    settle(pay); assert see(x, o)["state"] == "cancelled" and backs(pay) == [500]

def test_not_there(x):
    rule("lift_person", 500)
    for who, back in (("P", [500]), ("D", [])):
        o, pay = booked(x)
        with SessionLocal() as db:
            r = F.locked(db, o["id"])
            if who == "D": F.move(db, r, "here", "D", x.did)
            F.move(db, r, "not_there", who); db.commit()
        assert backs(pay) == back, who

def test_opening_a_vehicle_once(x):
    with SessionLocal() as db: assert LM.driver_why(db, x.did, db.get(L.LiftVehicle, x.v["bike"])) is None
    rule("lift_open", 9900, scope={"service": ["bike"]})      # began at 1, before they became a driver (100)
    with SessionLocal() as db: assert "99.00" in LM.driver_why(db, x.did, db.get(L.LiftVehicle, x.v["bike"])) and LM.driver_why(db, x.did, db.get(L.LiftVehicle, x.v["car"])) is None
    url = f"/lift/vehicles/{x.v['bike']}/fee"; assert x.c.post(url, headers=x.u).status_code == 404; a, b = ok(x.c.post(url, headers=x.d)), ok(x.c.post(url, headers=x.d)); assert a["orderId"] == b["orderId"]; settle(a["orderId"])
    assert ok(x.c.get(url, headers=x.d))["fee"]["paid"] and x.c.post(url, headers=x.d).status_code == 409
    with SessionLocal() as db: v = db.get(L.LiftVehicle, x.v["bike"]); assert LM.driver_why(db, x.did, v) is None; LM.vehicle_refused(db, v, "The papers don't fit"); LM.vehicle_refused(db, v, "again"); db.commit()
    assert backs(a["orderId"]) == [9900]
    with SessionLocal() as db: db.get(ShopDriver, x.did).decided_at = 0; db.commit(); assert LM.driver_why(db, x.did, db.get(L.LiftVehicle, x.v["bike"])) is None      # was a driver before the fee: nothing to pay

def test_a_plan_for_some_vehicles(x, monkeypatch):
    real = SP.settings; monkeypatch.setattr(SP, "settings", lambda db: {**real(db), "needPlanDriver": True}); now = M.now_ms()
    with SessionLocal() as db:
        v = {k: db.get(L.LiftVehicle, i) for k, i in x.v.items()}; assert LM.driver_why(db, x.did, v["bike"]) == "Choose a plan first"
        pl = S.ShopPlan(side="driver", name="Bike month", days=30, price=19900, what={"vehicles": ["bike"]}, active=True); db.add(pl); db.flush(); db.add(S.ShopPlanUse(owner_id=x.did, plan_id=pl.id, state="live", from_at=now, until_at=now + SP.DAY, key="plan-key-1")); db.commit()
        assert LM.driver_why(db, x.did, v["bike"]) is None and "this vehicle" in LM.driver_why(db, x.did, v["car"])

def test_our_fee_is_not_seen_while_its_payment_is_off(x, monkeypatch):
    """The lift goes on without our fee; a fee of before keeps nobody from working, and is there again when payments are."""
    from app import money_pauses as MP
    on = [True]; monkeypatch.setattr(MP, "shown", lambda db, u, kind: on[0], raising=False); monkeypatch.setattr(MP, "cash", lambda db, u, what, amount=0: False, raising=False); rule("lift_person", 1500); rule("lift_driver", 900)
    on[0] = False; o = want(x); yes(x, o); r = pick(x, o); assert not r.get("pay") and see(x, o)["state"] == "booked" and not see(x, o)["fee"]; ride(x, o); assert fee(f"driver:{o['id']}") is None
    with SessionLocal() as db:
        d = db.scalar(select(L.LiftOrder.driver_id).where(L.LiftOrder.id == o["id"])); f = L.LiftFee(once="driver:old", kind="driver", who_id=d, amount=900); db.add(f); db.flush(); assert LM.owed(db, d) is None; on[0] = True; assert LM.owed(db, d).id == f.id; db.rollback()

def test_a_tip_is_a_note(x, admin):
    rule("lift_person", 0); o = want(x); yes(x, o); pick(x, o); url = f"/lift-tips/lift/{o['id']}"; assert x.c.get(url, headers=x.u).status_code == 404; ride(x, o); assert x.c.get(url, headers=x.u).status_code == 404      # the admin set nothing
    with SessionLocal() as db:
        a = db.scalar(select(M.User).where(M.User.role == "owner")); LM.set_tips(db, a, "IN", {"amounts": [2000, 1000], "most": 5000}); db.commit(); books = db.scalar(select(E.id).order_by(E.id.desc()).limit(1))
    t = ok(x.c.get(url, headers=x.u)); assert t["amounts"] == [1000, 2000] and t["upi"] is None and t["given"] is None and x.c.get(url, headers=x.u2).status_code == 404 and x.c.get(url, headers=x.d).status_code == 404 and x.c.get(f"/lift-tips/parcel/{o['id']}", headers=x.u).status_code == 404
    assert x.c.post(url, headers=x.u, json={"amount": 5001, "way": "cash"}).status_code == 422; assert ok(x.c.post(url, headers=x.u, json={"amount": 2000, "way": "cash"}))["given"] == {"amount": 2000, "way": "cash"} == ok(x.c.post(url, headers=x.u, json={"amount": 900, "way": "upi"}))["given"]
    with SessionLocal() as db: assert db.scalar(select(E.id).order_by(E.id.desc()).limit(1)) == books      # never in our books
    ok(x.c.put("/lift/me", headers=x.d, json={"off": ["liftTips"]})); assert x.c.get(url, headers=x.u).status_code == 404

def test_the_admin_sets_it_on_the_lift_desk(x, admin):
    r = ok(x.c.get("/admin/shop/desks/lift-fees/new", headers=admin)); assert {c[0] for c in r["actions"][0]["fields"][0]["choices"]} == set(LM.KEYS.values())
    assert not any(c[0].startswith("lift_") for c in ok(x.c.get("/admin/shop/desks/fees/new", headers=admin))["actions"][0]["fields"][0]["choices"])
