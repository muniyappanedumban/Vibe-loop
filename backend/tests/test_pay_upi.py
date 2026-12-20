"""Pay with the person's own UPI app (upiIntent, OFF): only a prepared link, the same one again, never "paid" from here."""
import pytest
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M, pay_orders as PO
from tests.test_my_orders import me, mk

@pytest.fixture
def on(monkeypatch): monkeypatch.setitem(BASE["features"], "upiIntent", True)

def test_off_by_default(client, riya):
    assert client.get(f"/me/orders/{mk(me(client, riya))}/upi", headers=riya).status_code == 404

def _gw(monkeypatch):
    from types import SimpleNamespace
    from app.providers import adapters as AD
    monkeypatch.setitem(AD.ADAPTERS, "gwtest", SimpleNamespace(upi_intent=lambda o: f"upi://pay?tr={o.id}&am={o.amount / 100:.2f}&cu=INR"))   # the gateway's own intent

def test_a_link_for_the_own_open_order_only_and_paid_only_by_the_gateway(client, riya, admin, on, monkeypatch):
    _gw(monkeypatch); uid = me(client, riya); oid = mk(uid)
    with SessionLocal() as db: db.get(M.Order, oid).provider = "gwtest"; db.commit()
    a = client.get(f"/me/orders/{oid}/upi", headers=riya).json(); b = client.get(f"/me/orders/{oid}/upi", headers=riya).json()
    assert a["intent"].startswith("upi://pay?") and a == b and a["qr"] == a["intent"] and "pin" not in a["intent"].lower() and "am=49.00" in a["intent"]
    with SessionLocal() as db: assert db.get(M.Order, oid).status == "created"      # preparing changes nothing
    assert client.get(f"/me/orders/{oid}/upi", headers=admin).status_code == 404      # nobody else's
    with SessionLocal() as db: PO.mark_paid(db, oid, "gwtest", 4900) if hasattr(PO, "mark_paid") else __import__("app.routes_money", fromlist=["x"]).mark_paid(db, oid, "gwtest", 4900); db.commit()
    with SessionLocal() as db: assert db.get(M.Order, oid).status == "paid"
    assert client.get(f"/me/orders/{oid}/upi", headers=riya).json()["detail"]["code"] == "not_open"
    r = mk(uid); assert client.get(f"/me/orders/{r}/upi", headers=riya).json()["detail"]["code"] == "page_only"      # this gateway gives no app link yet

def test_raji_can_only_prepare_it(client, riya, on, monkeypatch):
    from app import raji_yes as RY
    assert "upiPay" in RY.KINDS and RY.KINDS["upiPay"].fid == "payments"
    _gw(monkeypatch); uid = me(client, riya); oid = mk(uid)
    with SessionLocal() as db:
        db.get(M.Order, oid).provider = "gwtest"; db.commit(); u = db.get(M.User, uid)
        k = RY.KINDS["upiPay"]
        with pytest.raises(Exception): k.look(db, u, {"orderId": oid})   # rajiUpiOpen still OFF: both switches needed
        monkeypatch.setitem(BASE["features"], "rajiUpiOpen", True); monkeypatch.setitem(BASE["features"], "rji", True)
        assert k.look(db, u, {"orderId": oid})["costPaise"] == 4900
        assert "upi://pay?" in k.run(db, u, {"orderId": oid}) and db.get(M.Order, oid).status == "created"
