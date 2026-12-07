"""Service credits of a pack whose money goes back (vibeloop8, vibeloop5's finding): never both the money and the credits."""
import pytest
from app import disputes as D, service_credits as SC
from app.db import SessionLocal
from tests.test_service_credits import buy_pack, sandbox  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")


def bal():
    with SessionLocal() as db: return SC.balance(db, "usr_riya")
def refund(c, admin, oid, **kw): return c.post("/admin/money/refunds", headers=admin, json={"orderId": oid, "reason": "not used", **kw})
def use(n, ref):
    with SessionLocal() as db: SC.spend(db, "usr_riya", n, ref); db.commit()


def test_a_refund_takes_the_credits_and_a_failed_one_gives_them_back(client, riya, admin, sandbox):
    oid = buy_pack(client, riya)["orderId"]; was = bal()["available"]
    r = refund(client, admin, oid); assert r.status_code == 200, r.text
    assert bal()["available"] == was - 2500
    url = f"/admin/money/refunds/{r.json()['id']}"
    assert client.put(url, headers=admin, json={"status": "failed"}).status_code == 200 and bal()["available"] == was


def test_only_unused_credits_are_refunded(client, riya, admin, sandbox):
    oid = buy_pack(client, riya)["orderId"]; free = bal()["available"]; use(free - 1000, f"t:{oid}")
    assert refund(client, admin, oid).status_code == 409 and bal()["available"] == 1000      # nothing recorded, nothing taken
    r = refund(client, admin, oid, amount=1000); assert r.status_code == 200, r.text
    assert bal()["available"] == 0
    assert client.put(f"/admin/money/refunds/{r.json()['id']}", headers=admin, json={"status": "processed", "providerRef": f"rf_{oid}"}).status_code == 200 and bal()["available"] == 0


@pytest.mark.parametrize("outcome,left", [("won", 2500), ("lost", 0)])
def test_a_dispute_holds_the_unused_credits(client, riya, admin, sandbox, outcome, left):
    was = bal()["available"]; oid = buy_pack(client, riya)["orderId"]
    with SessionLocal() as db: d = D.open_dispute(db, "razorpay", f"dsp_{outcome}", oid, 2500, "not mine", "test"); db.commit()
    assert bal() == {"available": was, "reserved": 2500}
    assert refund(client, admin, oid).status_code == 409      # not while it is disputed
    with SessionLocal() as db: D.resolve(db, d, outcome, "test"); db.commit()
    assert bal() == {"available": was + left, "reserved": 0}


def test_what_was_paid_with_credits_is_paid_back_in_credits(client, riya, admin, sandbox):
    from app import price_book as PB
    buy_pack(client, riya); was = bal()["available"]
    def pay():
        q = client.post("/pricing/quote", headers=riya, json={"items": [{"code": "jobs.individual_job_posting"}]}).json()
        r = client.post(f"/pricing/quotes/{q['id']}/pay-credits", headers=riya); assert r.status_code == 200, r.text; return r.json()["orderId"]
    oid = pay(); assert bal()["available"] == was - 500
    r = refund(client, admin, oid); assert r.status_code == 200 and r.json()["status"] == "processed" and bal()["available"] == was
    assert refund(client, admin, oid).status_code == 409 and client.post(f"/admin/money/refunds/{r.json()['id']}/send", headers=admin).status_code == 409      # once, and never as money
    oid = pay()
    with SessionLocal() as db:
        for x in db.query(PB.OrderLine).filter(PB.OrderLine.order_id == oid): x.refundable = True
        db.commit(); assert PB.refund_unreviewed(db, oid, "nobody could review it"); db.commit()
    assert bal()["available"] == was


def test_a_lost_dispute_about_used_credits_is_told_to_staff(client, riya, admin, sandbox):
    from app import models as M
    from app.pay_orders import NS
    oid = buy_pack(client, riya)["orderId"]; use(bal()["available"], f"u:{oid}")
    with SessionLocal() as db: d = D.open_dispute(db, "razorpay", "dsp_used", oid, 2500, "not mine", "test"); D.resolve(db, d, "lost", "test"); db.commit()
    with SessionLocal() as db: assert any("already used" in x for x in db.get(M.KV, (NS, oid)).value["alerts"])
    assert bal() == {"available": 0, "reserved": 0}
