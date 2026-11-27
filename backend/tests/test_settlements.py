import pytest
from app.db import SessionLocal
from app import models as M
from app import journal as J
from app import settlements as ST
from app.routes_money import mark_paid


@pytest.fixture(autouse=True)
def fake_provider(monkeypatch):
    from app.providers import razorpay
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/x"})

def collect(client, admin, amount, test_mode):
    client.put("/admin/money/settings", json={"money": True, "tips": True, "platformFees": True, "feePercent": 20}, headers=admin)
    db = SessionLocal()
    o = M.Order(user_id="u1", creator_id="u2", kind="tip", ref_id="u2", amount=amount, currency="INR", provider="razorpay", note="", status="created", test_mode=test_mode)
    db.add(o); db.commit(); mark_paid(db, o.id, "razorpay"); db.commit(); db.close()


def test_razorpay_settlements_booked_once_with_fees(client, admin, monkeypatch):
    client.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_test_x", "keySecret": "s", "webhookSecret": "w"}}, headers=admin)
    collect(client, admin, 100000, False)
    from app.providers import razorpay
    rows = [{"reference": "setl_A", "gross": 60000, "fees": 1200, "feeTax": 216, "utr": "UTR1", "at": 0},
            {"reference": "setl_B", "gross": 999999, "fees": 0, "feeTax": 0, "utr": "UTR2", "at": 0}]
    monkeypatch.setattr(razorpay, "settlements", lambda cfg, since, until: rows)
    r = client.post("/admin/finance/settlements/sync", headers=admin).json()
    assert [b["reference"] for b in r["booked"]] == ["setl_A"] and r["skipped"][0]["reason"].startswith("more than")
    again = client.post("/admin/finance/settlements/sync", headers=admin).json()
    assert again["booked"] == [] and again["duplicates"] == 1
    db = SessionLocal(); b = J.balances(db)
    assert b["bank"] == 60000 - 1200 - 216 and b["gateway_fees"] == 1200 and b["gst_input_credit"] == 216 and b["gateway_clearing"] == 40000
    db.close()


def test_provider_error_reported_not_fatal(client, admin, monkeypatch):
    client.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_test_x", "keySecret": "s", "webhookSecret": "w"}}, headers=admin)
    from app.providers import razorpay
    from app.providers.common import ProviderError
    def boom(cfg, since, until): raise ProviderError("Razorpay unreachable (ConnectError)")
    monkeypatch.setattr(razorpay, "settlements", boom)
    r = client.post("/admin/finance/settlements/sync", headers=admin).json()
    assert r["errors"][0]["provider"] == "razorpay" and r["booked"] == []


def test_sandbox_stub_settles_test_money_only(client, admin, monkeypatch):
    from app import sandbox
    monkeypatch.setattr(sandbox, "enabled", lambda: True)
    collect(client, admin, 50000, True)    # sandbox / test-mode money
    collect(client, admin, 30000, False)   # real money stays in clearing
    r = client.post("/admin/finance/settlements/sync", headers=admin).json()
    s = r["booked"][0]
    assert s["provider"] == "sandbox" and s["test"] and s["gross"] == 50000 and s["fees"] == 1000 and s["feeTax"] == 180 and s["reference"].startswith("SBX-")
    db = SessionLocal()
    assert J.balances(db).get("bank", 0) == 0 and J.balances(db)["gateway_clearing"] == 30000      # real books untouched
    assert J.balances(db, include_test=True)["bank"] == 50000 - 1180
    db.close()
    assert client.post("/admin/finance/settlements/sync", headers=admin).json()["booked"] == []   # nothing left to settle
    monkeypatch.setattr(sandbox, "enabled", lambda: False)
    assert ST.sandbox_stub(SessionLocal(), M.now_ms()) == []
