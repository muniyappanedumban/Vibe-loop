"""R175 automatic ad-wallet top-up: off by default, mandate recorded, test mode only, threshold and monthly cap respected."""
import pytest

from app import auto_topup as AT, models as M
from app.db import SessionLocal
from app.routes_advertisers import wallet
from tests.test_adworks import business

pytestmark = pytest.mark.usefixtures("dated")


@pytest.fixture(autouse=True)
def sandbox_on(monkeypatch):
    from app import sandbox
    monkeypatch.setattr(sandbox, "enabled", lambda: True)


def money(c, admin, **flags):
    r = c.put("/admin/money/settings", json={"money": True, "ads": True, "reason": "test setup", **flags}, headers=admin); assert r.status_code == 200, r.text


def test_off_by_default_and_refused_while_off(client, admin, riya):
    money(client, admin); business(client, admin, riya)
    with SessionLocal() as db: assert AT.run(db) == {"ran": False, "reason": "switched off"}
    r = client.put("/business/wallet/auto-topup", json={"enabled": True, "thresholdPaise": 50000, "amountPaise": 200000, "monthlyCapPaise": 300000, "mandateAccepted": True}, headers=riya)
    assert r.status_code == 403


def test_mandate_must_be_accepted_before_enabling(client, admin, riya):
    money(client, admin, adAutoTopup=True); business(client, admin, riya)
    r = client.put("/business/wallet/auto-topup", json={"enabled": True, "thresholdPaise": 50000, "amountPaise": 200000, "monthlyCapPaise": 300000}, headers=riya)
    assert r.status_code == 400


def test_test_mode_topup_respects_threshold_and_cap(client, admin, riya):
    money(client, admin, adAutoTopup=True); a = business(client, admin, riya)
    r = client.put("/business/wallet/auto-topup", json={"enabled": True, "thresholdPaise": 50000, "amountPaise": 200000, "monthlyCapPaise": 300000, "mandateAccepted": True}, headers=riya)
    assert r.status_code == 200 and r.json()["mandate"]["executed"] is False and r.json()["mandate"]["testOnly"] is True
    out = client.post("/admin/money/auto-topup/run", headers=admin).json()
    assert out["ran"] is True and out["topups"] == 1
    with SessionLocal() as db:
        assert wallet(db, a["id"]) == 200000
        e = db.query(M.Order).filter(M.Order.ref_id == a["id"], M.Order.note == "auto top-up (test mode)").one()
        assert e.test_mode is True and e.provider == "sandbox" and e.status == "paid"
    assert client.post("/admin/money/auto-topup/run", headers=admin).json()["topups"] == 0   # above the threshold: nothing
    client.put("/business/wallet/auto-topup", json={"enabled": True, "thresholdPaise": 300000, "amountPaise": 200000, "monthlyCapPaise": 300000, "mandateAccepted": True}, headers=riya)
    out = client.post("/admin/money/auto-topup/run", headers=admin).json()
    assert out["topups"] == 0 and out["skipped"] == [{"advertiser": a["id"], "reason": "monthly cap reached"}]


def test_a_live_gateway_stops_the_run(client, admin, riya, monkeypatch):
    money(client, admin, adAutoTopup=True); a = business(client, admin, riya)
    client.put("/business/wallet/auto-topup", json={"enabled": True, "thresholdPaise": 50000, "amountPaise": 200000, "monthlyCapPaise": 300000, "mandateAccepted": True}, headers=riya)
    monkeypatch.setattr(AT, "live_gateway", lambda db: True)
    out = client.post("/admin/money/auto-topup/run", headers=admin).json()
    assert out["ran"] is False and "live gateway" in out["reason"]
    with SessionLocal() as db: assert wallet(db, a["id"]) == 0


def test_outside_the_sandbox_it_refuses(client, admin, riya, monkeypatch):
    from app import sandbox
    money(client, admin, adAutoTopup=True); business(client, admin, riya)
    monkeypatch.setattr(sandbox, "enabled", lambda: False)
    assert client.post("/admin/money/auto-topup/run", headers=admin).json() == {"ran": False, "reason": "test mode only"}
    r = client.put("/business/wallet/auto-topup", json={"enabled": True, "thresholdPaise": 50000, "amountPaise": 200000, "monthlyCapPaise": 300000, "mandateAccepted": True}, headers=riya)
    assert r.status_code == 403


def test_the_scheduled_loop_does_nothing_while_off(client, admin, riya, monkeypatch):
    import threading
    money(client, admin); a = business(client, admin, riya)
    client.put("/business/wallet/auto-topup", json={"enabled": True, "thresholdPaise": 50000, "amountPaise": 200000, "monthlyCapPaise": 300000, "mandateAccepted": True}, headers=riya)
    stop = threading.Event(); stop.set()
    AT.loop(stop, every_sec=0)
    with SessionLocal() as db:
        assert wallet(db, a["id"]) == 0
        assert db.query(M.Order).filter(M.Order.ref_id == a["id"], M.Order.kind == "ad_topup").count() == 0
    with SessionLocal() as db:
        assert AT.run(db)["ran"] is False
