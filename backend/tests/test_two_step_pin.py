"""R163 two-step PIN for everybody (features.twoStepPin, OFF): six digits after the password, on the authenticator's ticket; the password sets and removes it."""
import pytest
from app import seed
from app.config_resolver import BASE
from app.cache import cache
from tests.conftest import login

EMAIL = "u1@demo.vibeloop.app"


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "twoStepPin", True); cache.clear(); yield; cache.clear()


def sign_in(c): return c.post("/auth/login", json={"email": EMAIL, "password": seed.DEMO_PASSWORD}).json()


def test_off_cannot_be_set(client):
    h = login(client, EMAIL)
    assert client.put("/me/two-step-pin", headers=h, json={"pin": "482913", "password": seed.DEMO_PASSWORD}).status_code == 404
    assert client.get("/me/two-step-pin", headers=h).json() == {"available": False, "on": False}


def test_asked_after_the_password(client, on, monkeypatch):
    h = login(client, EMAIL)
    assert client.put("/me/two-step-pin", headers=h, json={"pin": "482913", "password": "wrong"}).status_code == 403
    for weak in ("111111", "123456", "654321"): assert client.put("/me/two-step-pin", headers=h, json={"pin": weak, "password": seed.DEMO_PASSWORD}).status_code == 400
    got = client.put("/me/two-step-pin", headers=h, json={"pin": "482913", "password": seed.DEMO_PASSWORD}).json(); assert got["on"] is True and len(got["recoveryCodes"]) >= 5
    from app import models as M
    from app.db import SessionLocal
    from app.security import verify_password
    with SessionLocal() as db: assert not verify_password("482913", db.get(M.User, "u1").settings["totpPin"])      # the stored hash is over a keyed MAC, never the bare six digits
    rec = client.post("/auth/mfa/verify", json={"ticket": sign_in(client)["mfaTicket"], "code": got["recoveryCodes"][0]}); assert rec.status_code == 200      # a forgotten PIN: a recovery code gets in
    assert "totpPin" not in str(client.get("/me", headers=h).json())                                   # never echoed
    r = sign_in(client); assert r.get("mfaRequired") and r["method"] == "pin" and "token" not in r
    assert client.post("/auth/mfa/verify", json={"ticket": r["mfaTicket"], "code": "000000"}).status_code == 400
    ok = client.post("/auth/mfa/verify", json={"ticket": sign_in(client)["mfaTicket"], "code": "482913"}); assert ok.status_code == 200 and ok.json()["token"]
    monkeypatch.setitem(BASE["features"], "twoStepPin", False); cache.clear()
    assert sign_in(client).get("mfaRequired")                                                            # switched off: a PIN somebody set is still asked (R152)
    assert client.request("DELETE", "/me/two-step-pin", headers=h, json={"password": seed.DEMO_PASSWORD}).json()["on"] is False   # removing always works
    assert "token" in sign_in(client)


def test_never_instead_of_an_authenticator_or_for_staff(client, on):
    """vibeloop5 FIX 1: a fixed PIN never stands in for a rotating code, and is never a step-up answer."""
    from app import models as M, routes_security as RS
    from app.db import SessionLocal
    from app.security import hash_password
    from app.perms import STAFF_ROLES
    with SessionLocal() as db:
        x = db.get(M.User, "u1"); x.settings = {**(x.settings or {}), "totpPin": hash_password(RS._peppered("482913"))}; x.totp_secret = None; db.commit()
        assert RS.pin_ok(db, x, "482913") and RS.check_second_factor(db, x, "482913") is None       # sign-in only: check_second_factor (step-up, resets) never takes it
        x.role = sorted(STAFF_ROLES)[0]; assert not RS.pin_ok(db, x, "482913")
        x.role = "user"; x.totp_secret = "x"; assert not RS.pin_ok(db, x, "482913"); db.rollback()


def test_a_pin_never_replaces_the_email_proof_on_a_new_phone(client, on):
    """vibeloop5 FIX 3: phone_accounts asks the authenticator only, so a PIN-only person keeps the email code there."""
    from app import models as M, routes_security as RS
    from app.db import SessionLocal
    from app.security import hash_password
    with SessionLocal() as db:
        x = db.get(M.User, "u1"); x.settings = {**(x.settings or {}), "totpPin": hash_password(RS._peppered("482913"))}; x.totp_secret = None; db.commit()
        assert RS.mfa_on(db, x) and not RS.authenticator_on(db, x)
    import app.phone_accounts as PA, inspect
    src = inspect.getsource(PA); assert "RS.mfa_on(" not in src and "import mfa_on" not in src


def test_a_root_rotation_keeps_the_pin(client, on, monkeypatch):
    """R162: with the old root as HMAC_ROOT_KEY_PREVIOUS, a PIN set before still works and is stored again under the new root."""
    from app import config, models as M, routes_security as RS
    from app.db import SessionLocal
    from app.security import hash_password, verify_password
    with SessionLocal() as db:
        x = db.get(M.User, "u1"); x.settings = {**(x.settings or {}), "totpPin": hash_password(RS._peppered("482913"))}; x.totp_secret = None; db.commit()
    old = config.HMAC_ROOT_KEY; monkeypatch.setattr(config, "HMAC_ROOT_KEY", "n" * 40); monkeypatch.setattr(config, "HMAC_ROOT_KEY_PREVIOUS", old)
    with SessionLocal() as db:
        x = db.get(M.User, "u1"); assert RS.pin_ok(db, x, "482913") and verify_password(RS._peppered("482913"), x.settings["totpPin"])      # upgraded to the new root
    monkeypatch.setattr(config, "HMAC_ROOT_KEY_PREVIOUS", "")
    with SessionLocal() as db: assert not RS.pin_ok(db, db.get(M.User, "u1"), "482913")      # without the previous root, an old hash no longer matches
