"""Security and payments audit, 12 Dec (RAJI plans): a coupon's use is counted on RAJI orders, once per person and up to its limit."""
import pytest
from app import config_resolver as R, models as M
from app.db import SessionLocal
from tests.conftest import login
from tests.test_coupons import made, shop  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")


def test_a_coupon_on_an_rji_plan_is_counted(client, admin, riya, shop, monkeypatch):
    from app.rji_ai import ENGINES
    for k in ("rji", *ENGINES): monkeypatch.setitem(R.BASE["features"], k, True)
    made("RJI1", percent=50, max=1); u4 = login(client, "u4@demo.vibeloop.app")
    buy = lambda h: client.post("/rji/subscribe", headers=h, json={"tier": "plus", "period": "month", "coupon": "rji1"})  # noqa: E731
    a = buy(riya); assert a.status_code == 200, a.text
    with SessionLocal() as db:
        o = db.get(M.Order, a.json()["orderId"]); assert o.kind == "rji" and o.note == "coupon:RJI1" and o.amount == 19900 // 2
        assert o.id in db.get(M.KV, ("coupons", "RJI1")).value["open"] if db.get(M.KV, ("coupons", "RJI1")) else True
    assert buy(u4).status_code == 409                                  # the one place is taken
    assert buy(riya).status_code == 409                                # and the same person cannot take the code twice


def test_caller_details_only_while_that_person_is_ringing_you(client, riya, monkeypatch):
    from app import rji_ai
    monkeypatch.setattr(rji_ai, "gate", lambda *a, **k: {"tier": "free"})
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "rji", True)      # main RAJI switch on (vl5 RjiOff answers 404 under it while off)
    with SessionLocal() as db:
        other = db.query(M.User).filter(M.User.id != "usr_riya").order_by(M.User.id).first()
        oid = other.id
    assert client.get(f"/rji/shield/caller/{oid}", headers=riya).status_code == 404          # not ringing: nothing about them
    with SessionLocal() as db:
        db.add(M.Call(id="call_secpay1", caller_id=oid, callee_id="usr_riya", media="audio", status="ringing")); db.commit()
    try: assert client.get(f"/rji/shield/caller/{oid}", headers=riya).status_code == 200
    finally:
        with SessionLocal() as db: db.delete(db.get(M.Call, "call_secpay1")); db.commit()


def test_business_billing_pages_need_the_billing_right():
    from app import biz_access as B
    need = lambda path: next(p for methods, rx, p in B.RULES if "GET" in methods and rx.match(path))
    assert need("/business/campaigns/c1/billing-events") == "billing.read" and need("/business/campaigns/c1/bill-preview") == "billing.read"
    assert need("/business/campaigns/c1") == "campaigns.read"


def test_engine_paths_and_model_address_are_limited(tmp_path, monkeypatch):
    from app import rji_avatar as A, rji_models as RM
    inside = tmp_path / "engines"; inside.mkdir(); (inside / "e.sh").write_text("x")
    monkeypatch.setenv("RJI_ENGINES_DIR", str(inside))
    assert A.allowed_path(str(inside / "e.sh")) and not A.allowed_path("/bin/sh") and not A.allowed_path(str(inside / ".." / "x"))
    assert RM._cloud_internal("http://169.254.169.254/latest") and not RM._cloud_internal("http://127.0.0.1:11434")


def test_a_photo_over_the_size_limit_is_refused(client, riya):
    r = client.post("/uploads", headers=riya, json={"filename": "big.jpg", "size": 200_000_000})
    assert r.status_code == 413, r.text


def test_mailed_sign_in_codes_have_a_daily_limit(monkeypatch):
    from fastapi import HTTPException
    from app import ratelimit as RL, routes_identity as RI
    monkeypatch.setitem(RL.DAILY, "otp_send", 2)
    with SessionLocal() as db:
        ident = "secpay-nobody@example.com"
        RI.issue_otp(db, None, ident, "10.9.8.7"); RI.issue_otp(db, None, ident.upper(), "10.9.8.7")
        with pytest.raises(HTTPException) as e: RI.issue_otp(db, None, ident, "10.9.8.7")
        assert e.value.status_code == 429; db.rollback()
