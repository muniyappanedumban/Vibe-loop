"""Catering & Events, the money side (catering_money.py): LoopVib's own lines come from the provider's wallet when the booking is done, a closed wallet or a payment
outside leaves an open receivable finance settles or waives; registration fees are join_fee kinds per store; plans have a side of their own; all OFF."""
import pytest
from app import catering_money as CM, models as M, models_shop as S, shop_base as B, shop_pay as SP
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")
A = "sst_caterA"; OWNER = "usr_riya"
LINES = [{"key": "veg_food", "name": "Veg food", "amount": 500_000, "payer": "customer", "to": "provider", "tax": 0}, {"key": "booking_fee", "name": "Booking fee", "amount": 5_000, "payer": "customer", "to": "loopvib", "tax": 763},
         {"key": "fee_buyer", "name": "Platform fee", "amount": 2_000, "payer": "customer", "to": "loopvib", "tax": 305}, {"key": "fee_store", "name": "Platform fee", "amount": 10_000, "payer": "provider", "to": "loopvib", "tax": 1_525},
         {"key": "commission", "name": "Commission", "amount": 25_000, "payer": "provider", "to": "loopvib", "tax": 3_814}]

def booking(db, outside=False, bid="sbk_cater1"):
    db.execute(S.ShopBooking.__table__.delete().where(S.ShopBooking.id == bid))
    r = S.ShopBooking(id=bid, store_id=A, user_id="u1", what="Catering: wedding", from_at=M.now_ms() + 86_400_000, until_at=M.now_ms() + 90_000_000, people=120, state="came", key=f"k-{bid}",
                      data={"cater": {"price": {"lines": LINES, "total": 500_000, "fees": 7_000}, "pay": {"outside": outside}}})
    db.add(r); db.flush(); return r

@pytest.fixture
def cater(client, riya, admin, monkeypatch):
    from app.cache import cache
    for k in ("shop", "shopBookings", CM.SWITCH, CM.FEES_SW, CM.PLANS_SW, "payments", "shopWallet"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()
    with SessionLocal() as db:
        for ns in (CM.OWED, CM.OUTSIDE, CM.PAID_JOIN): db.execute(M.KV.__table__.delete().where(M.KV.ns == ns))
        db.execute(S.ShopBooking.__table__.delete().where(S.ShopBooking.store_id == A)); db.execute(S.ShopWalletLine.__table__.delete().where(S.ShopWalletLine.owner_id == OWNER))
        area = db.get(M.KV, ("shop_area", "IN")); had = dict(area.value or {}) if area else {}; db.merge(M.KV(ns="shop_area", key="IN", value={**had, **{p: True for p in (CM.SWITCH, CM.FEES_SW, CM.PLANS_SW)}}))      # the parts are open all over India
        db.merge(S.ShopStore(id=A, owner_id=OWNER, name="Meena Caterers", kind="catering", state="open", town="Dharmapuri", district="TN:dharmapuri", state_code="TN", pin="636701", lat=12.12, lng=78.15, hours={}, settings={}, services=["collect"], order_ways=["loopvib"], decided_at=1))
        db.commit()
    yield
    with SessionLocal() as db:
        for ns in (CM.OWED, CM.OUTSIDE, CM.PAID_JOIN): db.execute(M.KV.__table__.delete().where(M.KV.ns == ns))
        db.commit()

def test_off_is_off(client, riya, admin):
    assert client.get(f"/catering/join?storeId={A}", headers=riya).status_code == 404
    assert client.post("/catering/join/cater_join_business/pay", headers=riya, json={"storeId": A, "amount": 0}).status_code == 404
    assert client.get("/admin/catering/owed", headers=admin).status_code == 200      # finance always sees the list

def test_the_providers_part_comes_from_the_wallet_when_done(cater, monkeypatch):
    monkeypatch.setattr(CM.MP, "shown", lambda db, u, kind: True)
    with SessionLocal() as db:
        SP.put(db, OWNER, "store", "add", 100_000, "test-add"); r = booking(db); out = CM.on_done(db, r); db.commit()
        assert out == {"taken": 35_000, "owed": 0}
        ls = SP.wallet(db, OWNER, "store"); assert {x["key"]: x["amount"] for x in ls if x["key"].startswith("cater:")} == {"cater:sbk_cater1:fee": -10_000, "cater:sbk_cater1:share": -25_000}
        assert CM.on_done(db, r) == {"taken": 0, "owed": 0}      # the same booking again takes nothing twice
        assert CM.owed(db, A) == 0 and db.get(M.KV, (CM.OWED, r.id)) is None
        assert [l["key"] for l in CM.ours(r, "customer")] == ["booking_fee", "fee_buyer"]      # the customer's part is paid through LoopVib, never from the provider

def test_a_closed_wallet_or_a_payment_outside_leaves_a_receivable(cater, client, admin, monkeypatch):
    monkeypatch.setattr(CM.MP, "shown", lambda db, u, kind: False)
    with SessionLocal() as db:
        r = booking(db); assert CM.on_done(db, r) == {"taken": 0, "owed": 35_000}; db.commit()
        v = db.get(M.KV, (CM.OWED, r.id)).value; assert v["state"] == "open" and v["amount"] == 35_000 and v["tax"] == 5_339 and "closed" in v["why"] and CM.owed(db, A) == 35_000
        r2 = booking(db, bid="sbk_cater2"); e = CM.outside(db, r2, "final", {"text": "paid by UPI to the caterer", "photos": ["p1"]}); db.commit()
        assert e["state"] == "open" and r2.data["cater"]["pay"]["outside"] is True and db.get(M.KV, (CM.OWED, r2.id)).value["state"] == "open" and CM.owed(db, A) == 70_000
        assert CM.outside(db, r2, "final", "again")["evidence"]["text"] == "paid by UPI to the caterer"      # the first evidence stays
    with SessionLocal() as db: assert SP.wallet(db, OWNER, "store") == []      # nothing was taken from anybody
    rows = client.get(f"/admin/catering/owed?storeId={A}&state=open", headers=admin).json(); assert rows["open"] == 70_000 and len(rows["items"]) == 2 and rows["items"][0]["outside"][0]["which"] == "final"
    assert client.post("/admin/catering/owed/sbk_cater2/paid", headers=admin, json={"reason": "bank transfer seen"}).status_code == 422      # a reference is needed
    assert client.post("/admin/catering/owed/sbk_cater2/outsideYes", headers=admin, json={"reason": "the UPI screenshot matches"}).json()["state"] == "ok"
    v = client.post("/admin/catering/owed/sbk_cater2/paid", headers=admin, json={"reason": "bank transfer seen", "ref": "UTR123"}).json(); assert v["state"] == "paid" and v["ref"] == "UTR123" and len(v["history"]) == 2
    assert client.post("/admin/catering/owed/sbk_cater2/paid", headers=admin, json={"reason": "bank transfer seen", "ref": "UTR123"}).status_code == 409
    w = client.post("/admin/catering/owed/sbk_cater1/waive", headers=admin, json={"reason": "first booking, goodwill"}).json(); assert w["state"] == "waived"
    with SessionLocal() as db: assert CM.owed(db, A) == 0
    assert client.get("/admin/catering/owed?state=open", headers=admin).json()["open"] == 0

def test_registration_fees_are_join_kinds_per_store(cater, client, riya, monkeypatch):
    monkeypatch.setattr(CM.MP, "shown", lambda db, u, kind: True)
    for k in CM.JOIN: assert CM.JF.CODE[k].startswith("join.") and CM.JF.KINDS[k] == CM.KIND and CM.JF.SWITCH[k] == CM.FEES_SW
    assert {c for _s, _t, n, *_ in CM.PB.SEED if _s == "join" and n.startswith("Catering") for c in [n]} == set(CM.JOIN.values())
    r0 = client.get(f"/catering/join?storeId={A}", headers=riya); assert r0.status_code == 200, r0.text; items = r0.json()["items"]; assert [x["kind"] for x in items] == list(CM.JOIN) and all(x["amount"] == 0 and x["paid"] is None for x in items)      # no price typed: free
    assert client.post("/catering/join/cater_join_business/pay", headers=riya, json={"storeId": A, "amount": 5}).status_code == 409      # the price shown was another
    r = client.post("/catering/join/cater_join_business/pay", headers=riya, json={"storeId": A, "amount": 0}).json(); assert r == {"paid": True, "amount": 0}
    assert client.post("/catering/join/cater_join_business/pay", headers=riya, json={"storeId": A, "amount": 0}).status_code == 409      # once
    assert client.post("/catering/join/cater_join_business/pay", headers=login(client, "u1@demo.vibeloop.app"), json={"storeId": A, "amount": 0}).status_code == 404      # not the owner
    assert next(x for x in client.get(f"/catering/join?storeId={A}", headers=riya).json()["items"] if x["kind"] == "cater_join_business")["paid"]["amount"] == 0

def test_plans_have_a_side_and_limits_of_their_own(cater, client, riya):
    assert "catering" in SP.SIDES and set(CM.PLAN_DAYS) == {30, 180, 365} and "caterStaffMax" in CM.SD.LIMITS and "caterStaff" in CM.PLM.WHAT
    with SessionLocal() as db:
        s = db.get(S.ShopStore, A); assert CM.plan_of(db, s) is None and CM.plan_allows(db, s, "caterStaff", 99)      # no plan: no limit
        assert SP.settings(db)["needPlanCatering"] is False
    r = client.get(f"/shop/plans?side=catering&storeId={A}", headers=riya); assert r.status_code == 200 and r.json()["items"] == []

def test_the_finance_desk_is_there(cater, client, admin):
    r = client.get("/admin/shop/desks/catering-money", headers=admin); assert r.status_code == 200, r.text
    assert any("Registration fees" in x["cells"][0] for x in r.json()["rows"])
    assert client.get("/admin/shop/desks/catering-money?tab=rules", headers=admin).status_code == 200 and client.get("/admin/shop/desks/catering-money?tab=owed", headers=admin).status_code == 200
