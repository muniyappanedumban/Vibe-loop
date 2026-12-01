"""R94 evidence (vibeloop8): tests for rows whose feature had code but no test that goes red without it.
$16 India-first INR · 88 no self-escalation · $15 no demo money on a normal start · AD6 advertiser admin (list, verify, RBAC)."""
import pytest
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


def _money_showing(client, admin, riya) -> int:
    """What riya's earnings show (minor units). Money is switched on first, as on a live server, so the figure is there to read;
    the same measure is >0 after a demo seed (test_row_15_the_check_can_fail)."""
    client.put("/admin/money/settings", json={"money": True, "tips": True, "subscriptions": True, "platformFees": True, "holdDays": 0}, headers=admin)
    r = client.get("/me/earnings", headers=riya); assert r.status_code == 200, r.text
    return r.json()["available"]


def test_row_15_no_demo_money_on_a_normal_start(client, admin, riya, dated):   # dated: earnings are an adult's
    """$15: with sandbox money off (production), the demo seed is refused and no money shows; the live books are empty."""
    assert client.post("/admin/demo/seed", headers=admin).status_code == 409
    assert _money_showing(client, admin, riya) == 0
    assert client.get("/admin/journal/trial-balance", headers=admin).json()["rows"] == []


def test_row_15_the_check_can_fail(client, admin, riya, monkeypatch, dated):
    """The same measure goes red when demo money IS seeded (sandbox on), and green again once it is cleared: the check isn't a tautology."""
    import app.sandbox as S
    monkeypatch.setattr(S, "SANDBOX_MONEY", True)
    assert client.post("/admin/demo/seed", headers=admin).json()["ok"]
    assert _money_showing(client, admin, riya) > 0                 # red for test_row_15
    assert client.post("/admin/demo/clear", headers=admin).json()["ok"]
    assert _money_showing(client, admin, riya) == 0                 # green again


@pytest.mark.usefixtures("dated")   # a business account is for adults
def test_row_ad6_advertiser_admin_list_verify_and_rbac(client, admin, riya, monkeypatch):
    """AD6: staff list advertisers, verify one (the owner gets a notice), suspend pauses its campaigns; a normal user gets 403."""
    from app.providers import razorpay
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/x"})
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "adsManager", True)   # conftest's _ads_manager_on only turns it on for files that name "/business/" (vibeloop9 found it)
    from tests.test_ad_creatives import setup
    a, cp = setup(client, admin, riya); aid = a["id"]
    rows = client.get("/admin/advertisers", headers=admin).json(); assert any(x["id"] == aid and x["status"] == "verified" for x in rows)
    assert client.get("/admin/advertisers", headers=riya).status_code == 403
    assert client.post(f"/admin/advertisers/{aid}/verify", headers=riya, json={"status": "suspended"}).status_code == 403
    assert client.post(f"/admin/advertisers/{aid}/verify", headers=admin, json={"status": "suspended", "note": "test"}).json()["status"] == "suspended"
    from app import models_ads as A
    with SessionLocal() as db:
        owner = db.get(A.Advertiser, aid).owner_id
        assert cp.get("id") and db.get(A.Campaign, cp["id"]).status not in ("pending", "approved", "active")   # suspend pauses its campaigns
        assert db.scalar(select(func.count()).select_from(M.Notice).where(M.Notice.user_id == owner, M.Notice.title == "Business account suspended")) == 1
