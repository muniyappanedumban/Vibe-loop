"""Owner R30: store billing vs direct per item type is an admin-set table, OFF by default; the owner chooses the values."""
from tests.test_sandbox import sandbox, money  # noqa: F401
from app.db import SessionLocal
from app import models as M


def test_off_by_default_and_everything_goes_direct(client, admin, riya, sandbox):
    r = client.get("/admin/money/billing-rules", headers=admin).json()
    assert r["enabled"] is False and set(r["rules"].values()) == {None} and r["storeBillingBuilt"] is False
    money(client, admin)
    assert client.post("/money/tips", json={"to": "u4", "amount": 5000}, headers=riya).status_code == 200


def test_a_type_sent_to_store_billing_never_goes_direct(client, admin, riya, sandbox):
    money(client, admin)
    assert client.put("/admin/money/billing-rules", json={"enabled": True, "rules": {"tip": "store"}, "reason": "owner decision test"}, headers=admin).status_code == 200
    with SessionLocal() as db: n = db.query(M.Order).count()
    r = client.post("/money/tips", json={"to": "u4", "amount": 5000}, headers=riya)
    assert r.status_code == 409 and "Nothing was charged" in r.json()["detail"]
    with SessionLocal() as db: assert db.query(M.Order).count() == n
    client.put("/admin/money/billing-rules", json={"enabled": False, "reason": "table off again"}, headers=admin)
    assert client.post("/money/tips", json={"to": "u4", "amount": 5000}, headers=riya).status_code == 200   # off: rules kept, not applied
    assert client.get("/admin/money/billing-rules", headers=admin).json()["rules"]["tip"] == "store"


def test_only_finance_staff_and_only_known_values(client, admin, riya):
    assert client.get("/admin/money/billing-rules", headers=riya).status_code == 403
    assert client.put("/admin/money/billing-rules", json={"rules": {"tip": "store"}, "reason": "nope"}, headers=riya).status_code == 403
    assert client.put("/admin/money/billing-rules", json={"rules": {"tip": "paypal"}, "reason": "bad value"}, headers=admin).status_code == 422
    assert client.put("/admin/money/billing-rules", json={"rules": {"nft": "store"}, "reason": "bad type"}, headers=admin).status_code == 422
    assert client.put("/admin/money/billing-rules", json={"rules": {"tip": "direct"}}, headers=admin).status_code == 422   # a reason is required


def test_every_order_kind_is_in_the_table():
    """vibeloop2's LOW: a new order kind must be put in the billing table, or the owner's 'store' choice could be skipped."""
    import pathlib, re
    from app.billing_rules import ITEM_TYPES
    root = pathlib.Path(__file__).resolve().parents[1] / "app"
    kinds = {m.group(1) for f in root.rglob("*.py") for m in re.finditer(r'create_order\([^)]*?kind="([a-z_]+)"', f.read_text(), re.S)}
    assert kinds and kinds <= set(ITEM_TYPES), sorted(kinds - set(ITEM_TYPES))
