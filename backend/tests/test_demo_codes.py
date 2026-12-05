"""Demo codes: an ordinary account's code works; a staff/owner account's shown code never does, on every route."""
import pathlib, re
import pytest
from app import models as M, auth_otp, demo_codes as D, routes_identity as RI, perms
from app.db import SessionLocal

@pytest.fixture(autouse=True)
def demo_on(monkeypatch):
    import app.config as C
    monkeypatch.setattr(C, "DEMO_OTP", True); monkeypatch.setattr(RI, "DEMO_OTP", True)

def _role(uid, role):
    s = SessionLocal(); s.get(M.User, uid).role = role; s.commit(); s.close()
def _ask(c, who): return c.post("/auth/otp/request", json={"identifier": who})
def _use(c, who, code): return c.post("/auth/otp/verify", json={"identifier": who, "code": code})

def test_ordinary_account_still_signs_in_with_the_shown_code(client):
    r = _ask(client, "riya@vibeloop.app"); assert _use(client, "riya@vibeloop.app", r.json()["demoCode"]).json().get("token")

@pytest.mark.parametrize("who", ["admin@vibeloop.app", "@vibeloop.staff"])
def test_owner_code_is_never_shown(client, who):
    r = _ask(client, who); assert r.status_code == 200
    x = _use(client, who, r.json()["demoCode"]); assert x.status_code == 400 and "token" not in x.json()

@pytest.mark.parametrize("role", sorted(set(perms.STAFF_ROLES)))
def test_every_staff_role_is_protected(client, role):
    _role("u5", role); r = _ask(client, "u5@demo.vibeloop.app"); assert _use(client, "u5@demo.vibeloop.app", r.json()["demoCode"]).status_code == 400

def test_answer_shape_does_not_show_who_is_staff(client):
    rs = [_ask(client, w) for w in ("riya@vibeloop.app", "admin@vibeloop.app", "nobody.at.all@example.com")]
    assert {r.status_code for r in rs} == {200} and len({tuple(sorted(r.json())) for r in rs}) == 1
    assert all(re.fullmatch(r"\d{6}", r.json()["demoCode"]) for r in rs)

def test_an_account_sharing_the_owners_email_is_protected(client):
    s = SessionLocal(); u = s.get(M.User, "u5"); u.email = "admin@vibeloop.app"; s.flush(); assert D.protected(s, u) and not D.protected(s, s.get(M.User, "usr_riya")); s.rollback(); s.close()

@pytest.mark.parametrize("purpose,channel", [("login", "sms"), ("reg_email", "email"), ("reg_phone", "sms"), ("change_phone", "sms"), ("step_up", "email")])
def test_every_purpose_of_the_shared_sender(client, monkeypatch, purpose, channel):
    seen = []; monkeypatch.setattr(auth_otp, "deliver", lambda db, ch, to, name, code: seen.append(code)); s = SessionLocal()
    for uid, same in (("usr_admin", False), ("usr_riya", True)):
        out = auth_otp.issue(s, s.get(M.User, uid), channel=channel, purpose=purpose, target="x@example.com", identifier=f"{uid}-{purpose}", ip="9.9.9.9")
        assert (out["demoCode"] == seen[-1]) is same
    s.close()

def test_email_change_codes(client, admin, riya, monkeypatch):
    import app.routes_recovery as R
    sent = []; monkeypatch.setattr(R, "_send", lambda db, to, name, code: sent.append(code))
    for h, same in ((admin, False), (riya, True)):
        sent.clear(); c = client.post("/me/email/change/start", headers=h, json={"newEmail": f"new{same}@example.com"}).json()["demoCodes"]
        assert (c["current"] == sent[0]) is same and (c["new"] == sent[1]) is same

def test_resend_for_a_staff_signup(client, monkeypatch):
    s = SessionLocal(); s.add(M.User(id="pend1", email="pend1@example.com", handle="@pend.one", name="P", role="moderator", password_hash="!otp-only", verified=False)); s.commit(); s.close()
    seen = []; monkeypatch.setattr(auth_otp, "deliver", lambda db, ch, to, name, code: seen.append(code))
    r = client.post("/auth/otp/resend", json={"email": "pend1@example.com", "channel": "email"}); assert r.status_code == 200 and r.json()["demoCode"] not in seen

def test_shown_never_equals_the_real_code(monkeypatch):
    it = iter([123456, 123456, 7]); monkeypatch.setattr(D.secrets, "randbelow", lambda n: next(it)); assert D.shown(None, None, "123456") == "000007"

def test_no_route_returns_a_demo_code_without_the_helper():
    app = pathlib.Path(D.__file__).parent; found = 0
    for p in app.rglob("*.py"):
        if p.name in ("demo_codes.py", "logsafe.py"): continue
        for n, line in enumerate(p.read_text().splitlines(), 1):
            if re.search(r'\[?"demoCodes?"\]?\s*[\]:]?\s*[=:]', line) and "shown(" not in line:
                assert (p.name, line.strip()) in {("routes_identity.py", 'if DEMO_OTP: d["demoCode"] = code'), ("routes_identity.py", '**({"demoCode": e["demoCode"]} if "demoCode" in e else {})}'), ("phone_accounts.py", 'return {"sent": True, "expiresIn": MAIL_MS // 1000, "message": "If that account uses this number, we sent a code to its email. You can also use its authenticator app.", **({"demoCode": out["demoCode"]} if "demoCode" in out else {})}')}, f"{p.name}:{n}"; found += 1   # phone_accounts passes on auth_otp.issue()'s code, which shown() already made
    assert found == 3 and "sent_shape(to, shown(" in (app / "routes_identity.py").read_text() and (app / "routes_identity.py").read_text().count("sent_shape(") == 2
