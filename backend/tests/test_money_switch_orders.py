"""The admin's money switch OFF = no order and no payment page, whatever is being bought: the check is in create_order itself, so a route
without its own check is covered too (ad top-up and the price book had none: 3 Dec 2026)."""
import pytest
from fastapi import HTTPException
from sqlalchemy import func, select
from app import models as M, routes_money as RM
from app.db import SessionLocal
pytestmark = pytest.mark.usefixtures("dated")

KINDS = ("ad_topup", "service", "subscription", "tip", "gift", "membership", "product", "coaching")

@pytest.fixture
def asked(client, admin, monkeypatch):
    from app.providers import razorpay
    out = []
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: out.append(k["order_id"]) or {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/x"})
    client.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_test_x", "keySecret": "s", "webhookSecret": "w"}}, headers=admin)
    return out

def money(client, admin, on): assert client.put("/admin/money/settings", json={"money": on, "ads": on, "reason": "test setup"}, headers=admin).status_code == 200

def test_every_kind_of_order_is_refused_while_money_is_off(client, admin, asked):
    def order(kind):
        with SessionLocal() as db: return RM.create_order(db, db.get(M.User, "usr_riya"), kind=kind, ref_id="r_" + kind, creator_id=None, amount=5000, currency="INR", provider=None, description="x")
    money(client, admin, False)
    for k in KINDS:
        with pytest.raises(HTTPException) as e: order(k)
        assert e.value.status_code == 403, k
    with SessionLocal() as db: assert asked == [] and db.scalar(select(func.count()).select_from(M.Order).where(M.Order.ref_id.like("r\\_%", escape="\\"))) == 0
    money(client, admin, True); order("service"); assert len(asked) == 1      # and with money on it works, so the refusals above mean something

def test_the_price_books_checkout(client, admin, riya, asked):
    code = next(i["code"] for i in client.get("/pricing", headers=riya).json()["items"] if i["price"] >= 1000)
    quote = lambda: client.post("/pricing/quote", headers=riya, json={"items": [{"code": code, "qty": 1}]}).json()["id"]  # noqa: E731
    money(client, admin, False)
    assert client.post(f"/pricing/quotes/{quote()}/confirm", headers=riya, json={}).status_code == 403 and asked == []
    money(client, admin, True)
    assert client.post(f"/pricing/quotes/{quote()}/confirm", headers=riya, json={}).status_code == 200 and len(asked) == 1
