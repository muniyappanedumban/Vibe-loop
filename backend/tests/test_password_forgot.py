"""vl5 audit #31: forgot password by code (features.forgotPassword, OFF)."""
import pytest
from app import ato, auth_otp


@pytest.fixture
def sent(monkeypatch):
    from app import config
    from app.cache import cache
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "forgotPassword", True); cache.clear()
    box = []; monkeypatch.setattr(auth_otp, "deliver", lambda db, ch, to, name, code, kind="": box.append((ch, to, code)))
    ato.reset(); return box


def test_off_by_default(client):
    assert client.post("/auth/password-forgot", json={"identifier": "u4@demo.vibeloop.app"}).status_code == 404


def test_code_by_email_resets_and_lifts_the_lock(client, sent):
    same = client.post("/auth/password-forgot", json={"identifier": "nobody@nowhere.in"}).json()
    r = client.post("/auth/password-forgot", json={"identifier": "U4@demo.vibeloop.app"}).json()
    assert r == same and len(sent) == 1 and sent[0][0] == "email"              # same answer either way: no account enumeration
    ident = "u4@demo.vibeloop.app"; ato._lock_set("acct:" + ident); assert ato._locked("acct:" + ident)
    bad = "000000" if sent[0][2] != "000000" else "111111"
    assert client.post("/auth/password-forgot/reset", json={"identifier": ident, "code": bad, "new": "NewPass1234"}).status_code == 400
    ok = client.post("/auth/password-forgot/reset", json={"identifier": ident, "code": sent[0][2], "new": "NewPass1234"})
    assert ok.status_code == 200, ok.text
    assert not ato._locked("acct:" + ident)
    assert client.post("/auth/login", json={"email": ident, "password": "NewPass1234"}).status_code == 200
    assert client.post("/auth/password-forgot/reset", json={"identifier": ident, "code": sent[0][2], "new": "Other12345x"}).status_code == 400   # works once


def test_five_wrong_codes_burn_it(client, sent):
    ident = "u5@demo.vibeloop.app"; client.post("/auth/password-forgot", json={"identifier": ident}); code = sent[-1][2]
    wrong = "123456" if code != "123456" else "654321"
    for _ in range(5): client.post("/auth/password-forgot/reset", json={"identifier": ident, "code": wrong, "new": "NewPass1234"})
    assert client.post("/auth/password-forgot/reset", json={"identifier": ident, "code": code, "new": "NewPass1234"}).status_code == 400


def test_a_handle_names_the_account_and_a_number_is_one_spelling(client, sent):
    from app.db import SessionLocal
    from app import models as M, password_forgot as F
    from sqlalchemy import select
    with SessionLocal() as db: h = db.scalar(select(M.User.handle).where(M.User.email == "u6@demo.vibeloop.app"))
    client.post("/auth/password-forgot", json={"identifier": h.upper()})
    assert sent[-1][:2] == ("email", "u6@demo.vibeloop.app")
    assert client.post("/auth/password-forgot/reset", json={"identifier": h, "code": sent[-1][2], "new": "NewPass1234"}).status_code == 200
    assert F._key("98765 43210") == F._key("+91 98765-43210") == "+919876543210"
