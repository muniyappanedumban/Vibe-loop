"""A second-factor code works once, wherever it is used, also when two requests come at the same moment. The clock is pinned."""
import threading
import pytest
from app import routes_security as RS, routes_account_mode as AM, seed
from app.crypto_store import encrypt
from app.db import SessionLocal
from app import models as M
from tests.conftest import login

SECRET = "JBSWY3DPEHPK3PXP"


@pytest.fixture()
def clock(monkeypatch):
    c = {"step": 60_000_000, "at": 1.0}
    monkeypatch.setattr(RS, "totp_match", (lambda real: lambda secret, code, now=None: real(secret, code, c["step"] * 30 + c["at"]))(RS.totp_match)); return c


@pytest.fixture()
def me(client, riya, clock):
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.totp_secret = encrypt(SECRET); u.mfa_required = True; db.commit()
    return riya


def _code(clock, d=0): return RS.totp_at(SECRET, clock["step"] + d)
def _step(client, h, code): return client.post("/me/step-up", headers=h, json={"scope": "export", "totp": code}).status_code
def _signin(client, code):
    t = client.post("/auth/login", json={"email": "riya@vibeloop.app", "password": seed.DEMO_PASSWORD}).json()
    return client.post("/auth/mfa/verify", json={"ticket": t["mfaTicket"], "code": code}).status_code
def _email(client, h, code):
    s = client.post("/me/email/change/start", headers=h, json={"newEmail": "riya2@demo.vibeloop.app", "password": seed.DEMO_PASSWORD}); assert s.status_code == 200, s.text
    d = s.json()["demoCodes"]; return client.post("/me/email/change/confirm", headers=h, json={"currentCode": d["current"], "newCode": d["new"], "totp": code}).status_code
def _fresh(code):
    with SessionLocal() as db: ok = AM._fresh(db, db.get(M.User, "usr_riya"), "", None, code); db.commit(); return 200 if ok else 401


def _use(client, h, code, way): return {"step-up": lambda: _step(client, h, code), "sign-in": lambda: _signin(client, code), "account type": lambda: _fresh(code), "email change": lambda: _email(client, h, code)}[way]()


WAYS = ["step-up", "sign-in", "account type"]


@pytest.mark.parametrize("second", WAYS)
@pytest.mark.parametrize("first", WAYS)
def test_a_code_used_in_one_place_is_refused_in_every_place(client, me, clock, first, second):
    c = _code(clock); assert _use(client, me, c, first) == 200
    for at in (1.0, 29.9): clock["at"] = at; assert _use(client, me, c, second) in (400, 401)
    clock["step"] += 1; assert _use(client, me, c, second) in (400, 401)          # still inside the drift window
    assert _use(client, me, _code(clock), second) == 200                          # the next code is fine


@pytest.mark.parametrize("first", WAYS)
def test_email_change_refuses_a_used_code(client, me, clock, first):
    c = _code(clock); assert _use(client, me, c, first) == 200; assert _email(client, me, c) == 400


def test_email_change_uses_the_code_up(client, me, clock):
    c = _code(clock); assert _email(client, me, c) == 200; assert _fresh(c) == 401


def test_an_older_code_is_refused_after_a_newer_one(client, me, clock):
    assert _step(client, me, _code(clock, 1)) == 200 and _step(client, me, _code(clock)) == 401


def test_the_code_that_switched_it_on_cannot_sign_in(client, riya, clock):
    s = client.post("/me/2fa/setup", headers=riya).json()["secret"]; c = RS.totp_at(s, clock["step"])
    assert client.post("/me/2fa/enable", headers=riya, json={"code": c}).status_code == 200; assert _signin(client, c) == 400


def test_a_stale_copy_of_the_settings_cannot_bring_a_code_back(client, me, clock):
    c = _code(clock); assert _step(client, me, c) == 200
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); s = dict(u.settings or {}); s.pop("totpLastStep", None); u.settings = s; db.commit()   # another request wrote its older copy
    assert _step(client, me, c) == 401


def test_recovery_codes_are_not_accepted_where_they_were_not(client, me, clock):
    with SessionLocal() as db: rc = RS.new_recovery_codes(db, db.get(M.User, "usr_riya"))[0]; db.commit()
    assert _step(client, me, rc) == 422 and _fresh(rc) == 401 and _email(client, me, rc) == 422
    assert _signin(client, rc) == 200 and _signin(client, rc) == 400


def test_a_wrong_code_uses_nothing_up(client, me, clock):
    good = _code(clock); bad = "000000" if good != "000000" else "111111"; assert _step(client, me, bad) == 401 and _step(client, me, good) == 200


@pytest.mark.parametrize("what", ["code", "recovery"])
def test_eight_at_once_one_wins(client, me, clock, what):
    with SessionLocal() as db: rc = RS.new_recovery_codes(db, db.get(M.User, "usr_riya"))[0]; db.commit()
    x = _code(clock) if what == "code" else rc; b = threading.Barrier(8); out = []
    def go():
        with SessionLocal() as db:
            u = db.get(M.User, "usr_riya"); b.wait(); r = RS.check_second_factor(db, u, x); db.commit(); out.append(r)
    ts = [threading.Thread(target=go) for _ in range(8)]; [t.start() for t in ts]; [t.join(30) for t in ts]
    assert len(out) == 8 and sum(r is not None for r in out) == 1, out


def test_nobody_else_compares_codes():
    """totp_match is called in routes_security only; everything else goes through use_totp or check_second_factor."""
    import re
    from pathlib import Path
    app = Path(RS.__file__).parent
    assert sorted(p.name for p in app.rglob("*.py") if re.search(r"\btotp_match\b", p.read_text())) == ["routes_security.py"]
