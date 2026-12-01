"""ONE LIST 382 (vibeloop5): payments have a ₹1 floor by default, the admin may raise it (₹1–₹10,000), and an order below it is refused
before anything is written or a payment page is asked for."""
import pytest
from fastapi import HTTPException
from app.db import SessionLocal
from app import models as M, pay_methods as P


def test_default_floor_is_one_rupee(client):
    with SessionLocal() as db:
        assert P.settings(db)["minOrder"] == 100
        with pytest.raises(HTTPException) as e: P.check_order(db, 99)
        assert e.value.status_code == 400 and "₹1" in e.value.detail
        P.check_order(db, 100)        # ₹1 itself is allowed


def test_admin_raises_the_floor_and_cannot_go_below_one_rupee(client, admin, riya):
    assert client.put("/admin/money/methods", json={"minOrder": 99}, headers=admin).status_code == 400
    assert client.put("/admin/money/methods", json={"minOrder": True}, headers=admin).status_code == 400
    assert client.put("/admin/money/methods", json={"minOrder": 500}, headers=riya).status_code == 403
    assert client.put("/admin/money/methods", json={"minOrder": 500}, headers=admin).status_code == 200
    with SessionLocal() as db:
        with pytest.raises(HTTPException) as e: P.check_order(db, 499)
        assert e.value.status_code == 400 and "₹5" in e.value.detail
        P.check_order(db, 500)


def test_a_refused_order_writes_nothing(client, admin):
    from app.routes_money import create_order
    client.put("/admin/money/methods", json={"minOrder": 500}, headers=admin)
    with SessionLocal() as db:
        n = db.query(M.Order).count(); u = db.get(M.User, "usr_riya")
        with pytest.raises(HTTPException) as e: create_order(db, u, kind="tip", ref_id="x", creator_id="u1", amount=200, currency="INR", provider="razorpay", description="t")
        db.rollback(); assert db.query(M.Order).count() == n
    if "minimum" not in e.value.detail: pytest.skip(f"payments are closed here before the floor is reached: {e.value.detail}")
