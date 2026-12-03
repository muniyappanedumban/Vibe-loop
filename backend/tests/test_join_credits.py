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
