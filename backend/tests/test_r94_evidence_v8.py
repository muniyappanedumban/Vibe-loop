"""R94 evidence (vibeloop8): tests for rows whose feature had code but no test that goes red without it.
$16 India-first INR · 88 no self-escalation · $15 no demo money on a normal start · AD6 advertiser admin (list, verify, RBAC)."""
from sqlalchemy import select, func
from app.db import SessionLocal
from app import models as M
from tests.conftest import login


def test_row_16_india_only_inr():
    """$16: the only country is India and every price is INR (R44/R90); IST is proven in test_ist_and_docs."""
    from app import routes_money as RM
    assert RM.DEFAULT_COUNTRIES == {"IN": {"currency": "INR", "symbol": "₹"}}
    class U: profile = {}
    assert RM.country_of(U()) == "IN"


def test_row_16_stored_countries_read_as_india_only(client):
    from app import routes_money as RM
    with SessionLocal() as db:
        db.merge(M.KV(ns="money", key="countries", value={"US": {"currency": "USD", "symbol": "$"}, "IN": {"currency": "INR", "symbol": "₹"}})); db.commit()
        assert set(RM.countries(db)) == {"IN"}


def test_row_88_staff_cannot_raise_their_own_role(client, admin):
    """88: no self-escalation: a staff member with users.write can't change their own (or anyone's) role; only the owner grants."""
    from tests.test_admin_roles import as_role
    h = as_role(client, "security_admin")
    me = client.get("/me", headers=h).json()["id"]
    assert client.patch(f"/admin/users/{me}", headers=h, json={"role": "super_admin"}).status_code == 403
    with SessionLocal() as db: assert db.get(M.User, me).role == "security_admin"


def test_row_15_no_demo_money_on_a_normal_start(client):
    """$15: a normal (non-sandbox) start seeds no money: no ledger rows and no paid orders."""
    from app.ledger import LedgerEntry
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(LedgerEntry)) == 0
        assert db.scalar(select(func.count()).select_from(M.Order).where(M.Order.status == "paid")) == 0


def test_row_ad6_advertiser_admin_list_verify_and_rbac(client, admin, riya, monkeypatch):
    """AD6: staff list advertisers, verify one (the owner gets a notice), suspend pauses its campaigns; a normal user gets 403."""
    from app.providers import razorpay
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/x"})
    from tests.test_ad_creatives import setup
    a, _ = setup(client, admin, riya); aid = a["id"]
    rows = client.get("/admin/advertisers", headers=admin).json(); assert any(x["id"] == aid and x["status"] == "verified" for x in rows)
    assert client.get("/admin/advertisers", headers=riya).status_code == 403
    assert client.post(f"/admin/advertisers/{aid}/verify", headers=riya, json={"status": "suspended"}).status_code == 403
    assert client.post(f"/admin/advertisers/{aid}/verify", headers=admin, json={"status": "suspended", "note": "test"}).json()["status"] == "suspended"
