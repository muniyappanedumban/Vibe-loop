"""vl5 money next phase: 44 ideas, new switches OFF and registered as money, extends-only ideas get no switch; key paths work when on."""
from app import money_next as N
from app.config_resolver import BASE
from app.feature_registry import META
from app.db import SessionLocal
from app import models as M

WHY = {"reason": "next phase test"}


def test_44_ideas_switches_off_no_duplicates():
    assert [i[0] for i in N.IDEAS] == list(range(1, 45))
    for n, k, _a, ext in N.IDEAS: assert bool(k) != bool(ext), n
    for k in N.KEYS: assert BASE["features"][k] is False and META[k][2] == "money", k
    assert len(set(N.KEYS)) == len(N.KEYS)


def test_off_means_404(client, riya, admin):
    for p in ("/me/wallet/unpaid", "/me/wallet/limit", "/me/wallet/goals", "/gst/check-gstin?g=x"):
        assert client.get(p, headers=riya).status_code == 404, p
    assert client.get("/admin/finance/health", headers=admin).status_code == 404


def test_gstin_check_digit():
    assert N.gstin_ok("27AAPFU0939F1ZV")[0] is True
    assert N.gstin_ok("27AAPFU0939F1ZX")[0] is False
    assert N.gstin_ok("99AAPFU0939F1ZV")[0] is False


def test_self_limit_freeze_and_pause_day(client, riya, admin, monkeypatch):
    for k in ("selfSpendLimit", "walletFreeze", "payPauseDays", "financeScore", "spendCategories", "payDoctor"): monkeypatch.setitem(BASE["features"], k, True)
    assert client.put("/me/wallet/limit", headers=riya, json={"day": 1000}).status_code == 200
    assert client.put("/me/wallet/limit", headers=riya, json={"day": 5000}).status_code == 409          # raising waits 24 h
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya")
        import pytest
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as e: N.check_self(db, u, 2000)
        assert e.value.status_code == 409
        N.check_self(db, u, 500)
    assert client.put("/me/wallet/freeze", headers=riya, json={"on": True}).json()["on"] is True
    with SessionLocal() as db:
        import pytest
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as e: N.check_self(db, db.get(M.User, "usr_riya"), 100)
        assert e.value.status_code == 423
    import datetime as dt
    from zoneinfo import ZoneInfo
    today = dt.datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%Y-%m-%d")
    assert client.put("/admin/money/pause-days", headers=admin, json={"days": [{"day": today, "kinds": ["tip"], "note": "Bank holiday"}], **WHY}).status_code == 200
    with SessionLocal() as db:
        import pytest
        from fastapi import HTTPException
        with pytest.raises(HTTPException): N.check_pause_day(db, None, "tip")
        N.check_pause_day(db, None, "shop_order")
    assert client.get("/admin/finance/health", headers=admin).json()["score"] <= 100
    assert client.get("/me/wallet/categories?month=2026-12", headers=riya).status_code == 200


def test_vendor_bill_second_person_is_saved(client, admin, monkeypatch):
    monkeypatch.setitem(BASE["features"], "vendorBills", True)
    b = client.post("/admin/finance/vendor-bills", headers=admin, json={"supplier": "Paper Co", "amount": 5000}).json()
    assert client.post(f"/admin/finance/vendor-bills/{b['id']}/approve", headers=admin, json={}).status_code == 403   # not the one who added it
