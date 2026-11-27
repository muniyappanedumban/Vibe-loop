from app.db import SessionLocal
from app import models as M
from app.routes_money import mark_paid
from tests.conftest import login


def _orders():
    db = SessionLocal()
    old = M.now_ms() - 2 * 3_600_000
    for i, (st, prov) in enumerate([("paid", "razorpay"), ("created", "razorpay"), ("created", "cashfree")]):
        db.add(M.Order(id=f"ord_tx{i}", user_id="u4", kind="tip", ref_id="x", creator_id="u4", amount=1000 * (i + 1), provider=prov,
                       provider_ref=f"=cmd{i}" if i == 2 else f"sbx_ord_tx{i}", status="created", at=old))
    db.commit(); mark_paid(db, "ord_tx0", "razorpay"); db.commit(); db.close()

def test_search_health_and_export(client, admin):
    _orders()
    r = client.get("/admin/money/orders?provider=razorpay", headers=admin).json()
    assert r["total"] == 2 and {o["id"] for o in r["orders"]} == {"ord_tx0", "ord_tx1"}
    assert client.get("/admin/money/orders?q=ord_tx2", headers=admin).json()["orders"][0]["provider"] == "cashfree"
    assert client.get("/admin/money/orders?status=paid", headers=admin).json()["orders"][0]["sandbox"] is True
    h = client.get("/admin/money/health", headers=admin).json()["providers"]
    assert h["razorpay"]["paidRate"] == 0.5 and h["razorpay"]["stuck"] == 1 and h["cashfree"]["stuck"] == 1
    csv = client.get("/admin/money/orders.csv", headers=admin)
    assert csv.status_code == 200 and "'=cmd2" in csv.text  # formula-injection guard
    db = SessionLocal(); assert db.query(M.Audit).filter_by(action="money.orders.export").count() == 1; db.close()

def test_rbac(client, admin):
    db = SessionLocal(); u = db.get(M.User, "u5"); u.role = "moderator"; db.commit(); email = u.email; db.close()
    mod = login(client, email)
    for p in ("/admin/money/orders", "/admin/money/orders.csv", "/admin/money/health"):
        assert client.get(p, headers=mod).status_code == 403
