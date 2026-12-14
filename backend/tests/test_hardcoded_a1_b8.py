"""HARDCODED_AUDIT_7DEC (bg vibeloop2): two fixed numbers become the admin's, with today's value as the default and a floor.
A1: the sign-in code resend wait reads limits.otpResendSec (unset: 30 s as before; set: that, never below 15 s).
B8: "hold comments from new accounts" reads privacy.guardNewDays (unset: 7 days as before; 1-90)."""
from app import models as M
from app.db import SessionLocal
from app.cache import cache
from tests.test_trust_safety import cfg


def test_a1_signin_resend_wait_follows_the_admin_with_a_floor(client, admin, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    from app import auth_otp
    with SessionLocal() as db: assert auth_otp.resend_sec(db) == 30       # unset: as before
    cfg(client, admin, {"limits": {"otpResendSec": 60}}); cache.clear()
    with SessionLocal() as db: assert auth_otp.resend_sec(db) == 60
    cfg(client, admin, {"limits": {"otpResendSec": 3}}); cache.clear()
    with SessionLocal() as db: assert auth_otp.resend_sec(db) == 15       # never below the floor
    r = client.put("/admin/config/base", json={"limits": {"otpResendSec": 86400}}, headers=admin); cache.clear()
    assert r.status_code == 400      # the admin's own maximum (600 s) refuses a typo
    import app.user_app as UA
    monkeypatch.setattr(UA, "setting", lambda db, path, *a, **k: 86400 if path == "limits.otpResendSec" else None)
    with SessionLocal() as db: assert auth_otp.resend_sec(db) == 600      # and a stored value out of range is clamped too


def test_b8_new_account_window_follows_the_admin(client, admin, monkeypatch):
    from app import config, private_account as PA
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "commentFilters", True); cache.clear()
    with SessionLocal() as db:
        db.merge(M.User(id="b8_author", email="b8a@t.example", handle="@b8a", name="a", password_hash="!x", created_at=M.now_ms() - 900 * 86_400_000,
                        social={"privacy": {"guardNew": True}}))
        db.merge(M.User(id="b8_new", email="b8n@t.example", handle="@b8n", name="n", password_hash="!x", created_at=M.now_ms() - 3 * 86_400_000, social={}))
        db.commit()
    with SessionLocal() as db:
        assert PA.new_days(db) == 7 and PA.guarded(db, db.get(M.User, "b8_author"), db.get(M.User, "b8_new"))      # unset: 7 days, a 3-day account is new
    cfg(client, admin, {"privacy": {"guardNewDays": 2}}); cache.clear()
    with SessionLocal() as db:
        assert PA.new_days(db) == 2 and not PA.guarded(db, db.get(M.User, "b8_author"), db.get(M.User, "b8_new"))
    r = client.put("/admin/config/base", json={"privacy": {"guardNewDays": 0}}, headers=admin); cache.clear()
    with SessionLocal() as db: assert r.status_code in (200, 400, 422) and PA.new_days(db) in (1, 2, 7)      # 0 is refused or read as unset: never "nobody is new"
