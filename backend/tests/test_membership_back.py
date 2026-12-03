"""Money back ends what it paid for: a refunded or charged-back membership closes, a part of it doesn't, and payments at the same moment all count."""
from concurrent.futures import ThreadPoolExecutor
import pytest
from app import models as M
from app.db import SessionLocal
from app.routes_earn import PERIOD, is_member
from tests.conftest import login
from tests.test_earn import adult, approve, fake_provider, on, pay  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")

@pytest.fixture()
def fan(client, admin, riya):
    on(client, admin); adult("usr_riya"); approve(client, admin, riya, "usr_riya", "memberships"); h = login(client, "u4@demo.vibeloop.app")
    tid = client.post("/me/earn/tiers", json={"name": "Inner Circle", "price": 9900}, headers=riya).json()["id"]
    def order(): r = client.post("/earn/memberships/join", json={"tierId": tid}, headers=h); assert r.status_code == 200, r.text; return r.json()["orderId"]
    return h, order

def mine(c, h): return c.get("/me/memberships", headers=h).json()[0]
def member():
    with SessionLocal() as db: return is_member(db, "u4", "usr_riya")
def refund(c, admin, oid, amount=9900):
    r = c.post("/admin/money/refunds", json={"orderId": oid, "amount": amount, "reason": "asked for it back"}, headers=admin); assert r.status_code == 200, r.text
    r = c.put(f"/admin/money/refunds/{r.json()['id']}", json={"status": "processed", "providerRef": f"rf_{oid}_{amount}"[:60]}, headers=admin); assert r.status_code == 200, r.text

def test_each_refund_takes_its_own_30_days(client, admin, fan):
    h, order = fan; a = order(); pay(a); one = mine(client, h)["renewsAt"]; b = order(); pay(b); assert mine(client, h)["renewsAt"] == one + PERIOD
    refund(client, admin, b); m = mine(client, h); assert abs(m["renewsAt"] - one) < 60_000 and m["status"] == "active" and member()
    refund(client, admin, a); assert mine(client, h)["status"] == "expired" and not member()

def test_a_part_refund_keeps_it(client, admin, fan):
    h, order = fan; a = order(); pay(a); refund(client, admin, a, 1000); assert mine(client, h)["status"] == "active" and member()

def test_a_lost_dispute_ends_it_a_won_one_does_not(client, admin, fan):
    h, order = fan; a = order(); pay(a)
    for ref, outcome, left in (("dp_1", "won", True), ("dp_2", "lost", False)):
        d = client.post("/admin/money/disputes", json={"orderId": a, "amount": 9900, "providerRef": ref, "reason": "card holder dispute"}, headers=admin).json()
        r = client.post(f"/admin/money/disputes/{d['id']}/resolve", json={"outcome": outcome, "note": "bank letter"}, headers=admin); assert r.status_code == 200, r.text
        assert member() is left

def dispute(c, admin, oid, amount, ref):
    d = c.post("/admin/money/disputes", json={"orderId": oid, "amount": amount, "providerRef": ref, "reason": "card holder dispute"}, headers=admin).json()
    r = c.post(f"/admin/money/disputes/{d['id']}/resolve", json={"outcome": "lost", "note": "bank letter"}, headers=admin); assert r.status_code == 200, r.text

def test_a_part_dispute_keeps_the_days(client, admin, fan):
    h, order = fan; a = order(); pay(a); dispute(client, admin, a, 4000, "dp_1"); assert mine(client, h)["status"] == "active" and member()

def test_a_part_refund_and_a_dispute_for_the_rest_end_them(client, admin, fan):
    h, order = fan; a = order(); pay(a); refund(client, admin, a, 5900); assert member()
    dispute(client, admin, a, 4000, "dp_1"); assert mine(client, h)["status"] == "expired" and not member()

def test_a_refund_of_another_payment_keeps_a_part_disputed_one(client, admin, fan):
    h, order = fan; a = order(); pay(a); one = mine(client, h)["renewsAt"]; b = order(); pay(b)
    dispute(client, admin, a, 4000, "dp_1"); assert mine(client, h)["renewsAt"] == one + PERIOD
    refund(client, admin, b); m = mine(client, h); assert abs(m["renewsAt"] - one) < 60_000 and m["status"] == "active" and member()

def test_payments_at_the_same_moment_all_count(client, fan):
    h, order = fan; pay(order()); one = mine(client, h)["renewsAt"]; ids = []
    from app import models as M2
    with SessionLocal() as db:      # three links were open already: a person can't start three at once by hand
        first = db.query(M2.Order).filter_by(user_id="u4", kind="membership").one()
        for i in range(3):
            o = M2.Order(**{c.key: getattr(first, c.key) for c in M2.Order.__table__.columns if c.key not in ("id", "status", "paid_at")}, status="created"); db.add(o); db.flush(); ids.append(o.id)
        db.commit()
    with ThreadPoolExecutor(3) as ex: list(ex.map(pay, ids))
    assert mine(client, h)["renewsAt"] == one + 3 * PERIOD
