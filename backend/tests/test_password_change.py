"""Change and reset a password: current password (and 2FA) needed, one-time code, signed out everywhere, nothing leaks."""
import time
import pytest
from app import models as M, seed, seed_password as SP, routes_password as RP
from app.db import SessionLocal
from app.security import hash_password, verify_password
from app.ratelimit import limiter

NEW = SP.generate()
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

@pytest.mark.parametrize("cur,new,code", [("wrong-password", NEW, 403), ("", NEW, 403), (None, "short", 400), (None, "a" * 20, 400)])
def test_refusals_change_nothing(client, riya, cur, new, code):
    before = user("usr_riya").password_hash
    assert change(client, riya, cur, new).status_code == code and user("usr_riya").password_hash == before and client.get("/me", headers=riya).status_code == 200

def test_same_and_retired_passwords_are_refused(client, riya, monkeypatch):
    import hashlib
    assert change(client, riya, new=seed.DEMO_PASSWORD).status_code == 400
    monkeypatch.setitem(SP.RETIRED, hashlib.sha256(NEW.encode()).hexdigest(), len(NEW)); assert change(client, riya).status_code == 400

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
