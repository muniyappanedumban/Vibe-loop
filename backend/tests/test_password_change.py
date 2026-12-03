"""Change and reset a password: current password (and 2FA) needed, one-time code, signed out everywhere, nothing leaks."""
import secrets, time
import pytest
from app import models as M, seed, security, routes_password as RP
from app.db import SessionLocal
from app.security import hash_password, verify_password
from app.ratelimit import limiter

class SP:
    @staticmethod
    def generate(): return "Aa1" + secrets.token_urlsafe(24)
NEW = SP.generate()
@pytest.fixture(autouse=True)
def switched_on(client, monkeypatch):
    from app import config
    from app.cache import cache
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "passwordChange", True); cache.clear(); yield; cache.clear()
def user(uid):
    with SessionLocal() as db: return db.get(M.User, uid)
def signin(c, email, pw): limiter.reset(); return c.post("/auth/login", json={"email": email, "password": pw}).status_code
def change(c, h, cur=None, new=NEW, **k): limiter.reset(); return c.post("/me/password", json={"current": seed.DEMO_PASSWORD if cur is None else cur, "new": new, **k}, headers=h)
def issue(c, h, uid="usr_riya", pw=None, **k): limiter.reset(); return c.post(f"/admin/users/{uid}/password-reset", json={"password": pw or seed.DEMO_PASSWORD, "reason": "asked in person", **k}, headers=h)
def use(c, code, new=NEW, again=None, totp=""): limiter.reset(); return c.post("/auth/password-reset", data={"code": code, "new": new, "again": again if again is not None else new, "totp": totp})
def leaked(*secrets_):
    with SessionLocal() as db:
        text = " ".join(f"{a.action} {a.detail}" for a in db.query(M.Audit)) + " ".join(str(k.value) for k in db.query(M.KV)) + " ".join(e.detail or "" for e in db.query(M.SecurityEvent))
    return [s for s in secrets_ if s and s in text]
@pytest.fixture()
def totp(client):
    from app.crypto_store import encrypt
    from app.routes_security import totp_at
    sec = "JBSWY3DPEHPK3PXP"
    def on(uid):
        with SessionLocal() as db: db.get(M.User, uid).totp_secret = encrypt(sec); db.commit()
    return on, lambda: totp_at(sec, int(time.time() // 30))


def test_change_works_signs_out_everywhere_and_leaks_nothing(client, riya):
    assert change(client, riya).json() == {"ok": True, "signedOut": True}
    assert client.get("/me", headers=riya).status_code == 401
    assert signin(client, "riya@vibeloop.app", seed.DEMO_PASSWORD) == 401 and signin(client, "riya@vibeloop.app", NEW) == 200
    assert leaked(NEW, seed.DEMO_PASSWORD) == []

@pytest.mark.parametrize("cur,new,code", [("wrong-password", NEW, 403), ("", NEW, 403), (None, "short", 400), (None, "a" * 20, 400)], ids=["wrong", "empty", "short", "too_simple"])
def test_refusals_change_nothing(client, riya, cur, new, code):
    before = user("usr_riya").password_hash
    assert change(client, riya, cur, new).status_code == code and user("usr_riya").password_hash == before and client.get("/me", headers=riya).status_code == 200

def test_same_and_retired_passwords_are_refused(client, riya, monkeypatch):
    import hashlib
    assert change(client, riya, new=seed.DEMO_PASSWORD).status_code == 400
    monkeypatch.setattr(security, "RETIRED", {hashlib.sha256(NEW.encode()).hexdigest()}); assert change(client, riya).status_code == 400

def test_change_needs_the_authenticator_code_when_2fa_is_on(client, riya, totp):
    on, now = totp; on("usr_riya")
    assert change(client, riya).status_code == 403 and change(client, riya, totp="000000").status_code == 403
    assert change(client, riya, totp=now()).status_code == 200

def test_both_kinds_of_sign_in_are_ended(client, riya):
    tv = user("usr_riya").token_version or 0; assert change(client, riya).status_code == 200
    assert user("usr_riya").token_version == tv + 1      # access tokens without a session
    with SessionLocal() as db: assert db.query(M.AuthSession).filter_by(user_id="usr_riya").count() and not db.query(M.AuthSession).filter_by(user_id="usr_riya", revoked_at=None).count()

def test_two_changes_at_once_only_the_first_counts(client, riya, monkeypatch):
    import threading
    real, gate, out, pws = RP.hash_password, threading.Event(), [], [SP.generate(), SP.generate()]
    def slow(pw): gate.wait(1.5); return real(pw)          # both requests are past the password check before either writes, unless they take turns
    monkeypatch.setattr(RP, "hash_password", slow); limiter.reset()
    ts = [threading.Thread(target=lambda p=p: out.append((p, client.post("/me/password", json={"current": seed.DEMO_PASSWORD, "new": p}, headers=riya).status_code))) for p in pws]
    [t.start() for t in ts]; [t.join(20) for t in ts]
    won = [p for p, s in out if s == 200]; assert len(won) == 1 and len(out) == 2 and verify_password(won[0], user("usr_riya").password_hash)

def test_a_malformed_request_never_repeats_the_password(client, riya, admin):
    S = "S3cret-should-not-echo-" + "x" * 300
    bad = [("/me/password", riya, {"current": S, "new": NEW}), ("/me/password", riya, {"current": S}), ("/me/password", riya, {"current": [S], "new": 1}),
           ("/me/password", riya, [S]), ("/admin/users/usr_riya/password-reset", admin, {"password": S, "reason": "x"})]
    for url, h, body in bad:
        r = client.post(url, json=body, headers=h); assert r.status_code == 422 and "S3cret" not in r.text, (url, body)
    r = client.post("/auth/password-reset", data={"code": S, "new": S, "again": S}); assert r.status_code == 422 and "S3cret" not in r.text

def test_a_recovery_code_works_once_like_at_sign_in_and_is_not_wasted(client, riya, admin, totp):
    from app.routes_security import new_recovery_codes
    on, _ = totp; on("usr_riya")
    with SessionLocal() as db: c = new_recovery_codes(db, db.get(M.User, "usr_riya")); db.commit()
    def left():
        with SessionLocal() as db: return db.query(M.RecoveryCode).filter_by(user_id="usr_riya", used_at=None).count()
    n = len(c); assert change(client, riya, cur="wrong", totp=c[0]).status_code == 403 and left() == n
    assert change(client, riya, new=seed.DEMO_PASSWORD, totp=c[0]).status_code == 400 and left() == n
    assert change(client, riya, totp=c[0]).status_code == 200 and left() == n - 1
    k = issue(client, admin).json()["code"]; new = SP.generate()
    assert use(client, k, new, totp=c[0]).status_code == 400 and use(client, k, "short", totp=c[1]).status_code == 400 and use(client, k, new, "other", totp=c[1]).status_code == 400 and left() == n - 1
    assert use(client, k, new, totp=c[1]).status_code == 200 and left() == n - 2

def test_an_authenticator_code_works_once(client, riya, totp):
    on, now = totp; on("usr_riya")
    from app.routes_security import check_second_factor
    with SessionLocal() as db: code = now(); assert check_second_factor(db, db.get(M.User, "usr_riya"), code); db.commit()
    assert change(client, riya, totp=code).status_code == 403

def test_tries_here_and_at_sign_in_are_counted_separately(client, riya):
    limiter.reset()
    for _ in range(10): r = client.post("/me/password", json={"current": "x", "new": NEW}, headers=riya)
    assert r.status_code == 429
    from app.ratelimit import enforce
    enforce("mfa_verify", "usr_riya", "testclient"); assert client.post("/auth/login", json={"email": "riya@vibeloop.app", "password": seed.DEMO_PASSWORD}).status_code == 200

def test_no_password_or_code_reaches_the_logs(client, riya, admin, caplog):
    import logging; caplog.set_level(logging.DEBUG); S = "Log-should-not-have-me-9"
    client.post("/me/password", json={"current": S, "new": S + "x" * 300}, headers=riya); change(client, riya, cur=S); k = issue(client, admin).json()["code"]; use(client, k, S); use(client, k, S + "-ok-long")
    assert S not in caplog.text and k.split(".")[1] not in caplog.text

def test_weak_new_passwords_use_up_no_tries(client, riya):
    limiter.reset(); assert {client.post("/me/password", json={"current": seed.DEMO_PASSWORD, "new": "short"}, headers=riya).status_code for _ in range(12)} == {400}
    assert client.post("/me/password", json={"current": seed.DEMO_PASSWORD, "new": NEW}, headers=riya).status_code == 200

def test_signed_out_code_only_and_rate_limit(client, riya):
    assert client.post("/me/password", json={"current": "x", "new": NEW}).status_code == 401
    limiter.reset(); got = [client.post("/me/password", json={"current": "x", "new": NEW}, headers=riya).status_code for _ in range(10)]
    assert got[0] == 403 and got[-1] == 429
    with SessionLocal() as db: db.get(M.User, "usr_riya").password_hash = "!otp-only"; db.commit()
    assert change(client, riya).status_code == 409


@pytest.mark.parametrize("role", ["super_admin", "security_admin", "finance_admin", "support_agent", "creator"])
def test_only_the_owner_issues_codes(client, role):
    from tests.test_admin_roles import as_role
    assert issue(client, as_role(client, role)).status_code == 403
    with SessionLocal() as db: assert not db.query(M.KV).filter_by(ns=RP.NS).count()

def test_owner_must_reconfirm_and_owner_accounts_are_never_reset(client, admin, totp):
    assert issue(client, admin, pw="wrong").status_code == 403 and issue(client, admin, uid="usr_admin").status_code == 409 and issue(client, admin, uid="nobody").status_code == 404
    on, now = totp; on("usr_admin")
    assert issue(client, admin).status_code == 403 and issue(client, admin, totp=now()).status_code == 200

def test_the_code_works_once_and_is_never_stored(client, admin, riya):
    r = issue(client, admin); code = r.json()["code"]; assert r.headers["cache-control"] == "no-store"
    assert leaked(code.split(".")[1], seed.DEMO_PASSWORD) == []
    assert use(client, code).status_code == 200 and client.get("/me", headers=riya).status_code == 401
    assert signin(client, "riya@vibeloop.app", NEW) == 200 and use(client, code, SP.generate()).status_code == 400
    assert leaked(NEW, code.split(".")[1]) == []
    from app.routes_recovery import payout_cooldown
    with SessionLocal() as db: assert payout_cooldown(db, "usr_riya")

def test_a_new_code_or_a_password_change_ends_the_old_one(client, admin, riya):
    a = issue(client, admin).json()["code"]; b = issue(client, admin).json()["code"]; assert use(client, a).status_code == 400
    assert change(client, riya).status_code == 200 and use(client, b, SP.generate()).status_code == 400

def test_expired_and_guessed_codes(client, admin):
    good = issue(client, admin).json()["code"]
    for _ in range(RP.MAX_TRIES): assert use(client, "usr_riya.guess").status_code == 400
    assert use(client, good).status_code == 400                                       # five wrong tries end it
    good = issue(client, admin).json()["code"]
    with SessionLocal() as db: k = db.get(M.KV, (RP.NS, "usr_riya")); k.value = {**k.value, "exp": 1}; db.commit()
    assert use(client, good).status_code == 400
    texts = {use(client, x).text for x in ("", "nobody.x", "usr_riya.x", good)}; assert len(texts) == 1      # says nothing about which accounts exist

def test_weak_or_mismatched_leaves_the_code_usable_and_2fa_still_counts(client, admin, totp):
    code = issue(client, admin).json()["code"]
    assert use(client, code, "short").status_code == 400 and use(client, code, NEW, "other").status_code == 400
    on, now = totp; on("usr_riya"); assert use(client, code).status_code == 400 and use(client, code, totp=now()).status_code == 200

def test_the_page_carries_no_code_and_cannot_be_framed(client):
    r = client.get("/auth/password-reset?code=usr_riya.abc")
    assert r.status_code == 200 and "usr_riya" not in r.text and r.headers["referrer-policy"] == "no-referrer" and "frame-ancestors 'none'" in r.headers["content-security-policy"]

def test_someone_promoted_to_owner_after_the_code_was_made_cannot_be_reset(client, admin):
    code = issue(client, admin).json()["code"]
    with SessionLocal() as db: db.get(M.User, "usr_riya").role = "owner"; db.commit()
    assert use(client, code).status_code == 400

def test_two_uses_at_once_set_one_password(client, admin):
    import threading
    code, pws, out = issue(client, admin).json()["code"], [SP.generate(), SP.generate()], []
    limiter.reset(); ts = [threading.Thread(target=lambda p=p: out.append((p, client.post("/auth/password-reset", data={"code": code, "new": p, "again": p}).status_code))) for p in pws]
    [t.start() for t in ts]; [t.join(20) for t in ts]
    won = [p for p, s in out if s == 200]; assert len(won) == 1 and verify_password(won[0], user("usr_riya").password_hash)


# ---------- the phones of the sign-ins that end get no more pushes ----------
def phones():
    """Two phones of riya with a sign-in each, one from before the column, one of u4."""
    with SessionLocal() as db:
        for uid, n in (("usr_riya", "a"), ("usr_riya", "b"), ("u4", "c")):
            db.add(M.AuthSession(id=f"ses_{n}", user_id=uid)); db.add(M.PushToken(token=f"ExponentPushToken[{n}]", user_id=uid, platform="android", provider="expo", session_id=f"ses_{n}"))
        db.add(M.PushToken(token="ExponentPushToken[old]", user_id="usr_riya", platform="android", provider="expo")); db.commit()
def left():
    with SessionLocal() as db: return sorted(t.token for t in db.query(M.PushToken))
def ended():
    with SessionLocal() as db: return {s.id: bool(s.revoked_at) for s in db.query(M.AuthSession).filter(M.AuthSession.id.in_(("ses_a", "ses_b", "ses_c")))}
OTHERS = ["ExponentPushToken[c]"]

@pytest.mark.parametrize("how", ["change", "code", "command"])
def test_a_new_password_ends_every_phone_of_this_person_only(client, admin, riya, how):
    with SessionLocal() as db: db.query(M.PushToken).delete(); db.commit()
    phones()
    if how == "change": assert change(client, riya).status_code == 200
    elif how == "code": assert use(client, issue(client, admin).json()["code"]).status_code == 200
    else:
        from app.set_password import set_password
        with SessionLocal() as db: set_password(db, db.get(M.User, "usr_riya").handle, NEW)
    assert left() == OTHERS and ended() == {"ses_a": True, "ses_b": True, "ses_c": False}

@pytest.mark.parametrize("how", ["change", "code"])
def test_a_refused_one_ends_nothing(client, admin, riya, how):
    with SessionLocal() as db: db.query(M.PushToken).delete(); db.commit()
    phones(); before = left()
    if how == "change": assert change(client, riya, cur="wrong-password").status_code == 403
    else: issue(client, admin); assert use(client, "usr_riya.wrong").status_code == 400
    assert left() == before and not any(ended().values())


def test_off_by_default(client, riya, admin, monkeypatch):
    from app.cache import cache
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "passwordChange", False); cache.clear()
    assert change(client, riya).status_code == issue(client, admin).status_code == use(client, "a.b").status_code == client.get("/auth/password-reset").status_code == 404

def test_an_erased_account_gets_no_password(client, admin):
    code = issue(client, admin).json()["code"]
    with SessionLocal() as db: x = db.get(M.User, "usr_riya"); x.settings = {**(x.settings or {}), "deletedAt": 1}; db.commit()
    assert use(client, code).status_code == 400


# ---------- the published demo password at sign-in: refused for everybody alike, and nobody is locked out by it ----------
@pytest.fixture()
def published(client, admin, riya, monkeypatch):
    """The seeded password counts as published from here on (admin and riya signed in before)."""
    import hashlib
    monkeypatch.setattr(security, "RETIRED", {hashlib.sha256(seed.DEMO_PASSWORD.encode()).hexdigest()})

def answer(c, email, pw): limiter.reset(); return c.post("/auth/login", json={"email": email, "password": pw})

def test_the_published_password_is_refused_the_same_way_for_everybody(client, published):
    with SessionLocal() as db: db.get(M.User, "u1").password_hash = hash_password("Another1pass"); mail = db.get(M.User, "u1").email; db.commit()
    got = [answer(client, e, seed.DEMO_PASSWORD) for e in ("admin@vibeloop.app", "@vibeloop.staff", "riya@vibeloop.app", mail, "nobody@example.com", "@nobody_here")]
    assert {(r.status_code, r.text) for r in got} == {(403, got[0].text)} and "Sign in with a code" in got[0].text and "app.set_password" in got[0].text
    assert answer(client, mail, "Another1pass").status_code == 200 and answer(client, "riya@vibeloop.app", "Wrong1pass").status_code == 401

def test_the_owner_comes_back_with_the_server_command(client, published):
    from app import seed_password as SP, set_password as CMD
    new = SP.generate()
    with SessionLocal() as db: CMD.set_password(db, "@vibeloop.staff", new)
    assert answer(client, "admin@vibeloop.app", seed.DEMO_PASSWORD).status_code == 403 and answer(client, "admin@vibeloop.app", new).status_code == 200

def test_the_owner_comes_back_with_a_code_and_changes_the_password(client, published, monkeypatch):
    from app import auth_otp
    sent = []; monkeypatch.setattr(auth_otp, "deliver", lambda db, channel, target, name, code, kind="": sent.append(code)); limiter.reset()
    assert client.post("/auth/otp/request", json={"identifier": "admin@vibeloop.app"}).status_code == 200 and sent
    r = client.post("/auth/otp/verify", json={"identifier": "admin@vibeloop.app", "code": sent[-1]}); assert r.status_code == 200 and "token" in r.json(), r.text
    assert change(client, {"Authorization": "Bearer " + r.json()["token"]}).status_code == 200 and answer(client, "admin@vibeloop.app", NEW).status_code == 200

def test_anybody_else_comes_back_with_a_reset_code(client, admin, published):
    assert issue(client, admin).status_code == 403                    # the owner can't confirm with the published one either
    with SessionLocal() as db: db.get(M.User, "usr_admin").password_hash = hash_password("Another1pass"); db.commit()
    r = issue(client, admin, pw="Another1pass"); assert r.status_code == 200, r.text
    assert use(client, r.json()["code"]).status_code == 200 and answer(client, "riya@vibeloop.app", NEW).status_code == 200

def test_a_sign_in_code_is_mailed_by_a_mail_server_alone(client, monkeypatch):
    """No MSG91: the code goes out by SMTP."""
    from app.providers import smtp
    got = []; monkeypatch.setattr(smtp, "config", lambda db: {"fromEmail": "a@b.co"}); limiter.reset()
    monkeypatch.setattr(smtp, "send_email_otp", lambda cfg, *, to, name, code, **k: got.append((to, code)) or {"ok": True, "message": "sent"})
    assert client.post("/auth/otp/request", json={"identifier": "admin@vibeloop.app"}).status_code == 200 and [t for t, _ in got] == ["admin@vibeloop.app"]

def test_it_confirms_nothing_for_somebody_already_signed_in(client, admin, published):
    from app.stepup import STEP_SCOPES
    limiter.reset(); r = client.post("/me/step-up", json={"scope": sorted(STEP_SCOPES)[0], "password": seed.DEMO_PASSWORD}, headers=admin)
    assert r.status_code == 403 and "published" in r.text

def test_the_start_warns_until_the_password_is_changed_and_never_stops(client, caplog, monkeypatch):
    from app import seed_password as SP, set_password as CMD
    with SessionLocal() as db: assert CMD.unchanged(db) == 1
    caplog.set_level("WARNING", "vibeloop"); CMD._warn()
    assert "ACTION NEEDED: 1 demo staff" in caplog.text and "vibeloop.staff" not in caplog.text and seed.DEMO_PASSWORD not in caplog.text
    with SessionLocal() as db: CMD.set_password(db, "@vibeloop.staff", SP.generate()); assert CMD.unchanged(db) == 0
    monkeypatch.setattr(CMD, "unchanged", lambda db: 1 / 0); CMD._warn()      # an error is only said
    assert "didn't run: ZeroDivisionError" in caplog.text
