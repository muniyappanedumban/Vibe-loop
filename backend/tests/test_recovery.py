"""vlq #127: email change with dual codes + 2FA re-auth, and staff-assisted account recovery."""
from tests.conftest import login
from app.db import SessionLocal
from app import models as M
from app import seed

def test_email_change_dual_codes_and_signout(client, riya):
    s = client.post("/me/email/change/start", headers=riya, json={"newEmail": "riya.new@example.com"}).json()
    c = s["demoCodes"]; assert s["needsTotp"] is False
    bad = client.post("/me/email/change/confirm", headers=riya, json={"currentCode": c["current"], "newCode": "000000" if c["new"] != "000000" else "111111"})
    assert bad.status_code == 400
    r = client.post("/me/email/change/confirm", headers=riya, json={"currentCode": c["current"], "newCode": c["new"]}).json()
    assert r["email"] == "riya.new@example.com" and r["token"] and r["payoutsPausedUntil"]
    assert client.get("/me", headers=riya).status_code == 401  # old session signed out
    new = {"Authorization": f"Bearer {r['token']}"}
    assert client.get("/me", headers=new).json()["email"] == "riya.new@example.com"
    assert client.post("/auth/login", json={"email": "riya.new@example.com", "password": seed.DEMO_PASSWORD}).status_code == 200
    db = SessionLocal(); kinds = {e.kind for e in db.query(M.SecurityEvent).filter_by(user_id="usr_riya")}; db.close()
    assert {"email_change_started", "email_change_failed", "email_changed"} <= kinds

def test_email_change_guards(client, riya):
    assert client.post("/me/email/change/start", headers=riya, json={"newEmail": "riya@vibeloop.app"}).status_code == 400  # same email
    for _ in range(3): assert client.post("/me/email/change/start", headers=riya, json={"newEmail": "x@example.com"}).status_code == 200
    assert client.post("/me/email/change/start", headers=riya, json={"newEmail": "x@example.com"}).status_code == 429  # 3 per day
    assert client.post("/me/email/change/confirm", headers=riya, json={"currentCode": "123456", "newCode": "123456"}).status_code == 400

def test_email_change_needs_totp_when_2fa_on(client, riya):
    from app.crypto_store import encrypt
    from app.routes_security import totp_at
    import time
    secret = "JBSWY3DPEHPK3PXP"
    db = SessionLocal(); u = db.get(M.User, "usr_riya"); u.totp_secret = encrypt(secret); db.commit(); db.close()
    s = client.post("/me/email/change/start", headers=riya, json={"newEmail": "r2@example.com"}).json(); c = s["demoCodes"]; assert s["needsTotp"]
    assert client.post("/me/email/change/confirm", headers=riya, json={"currentCode": c["current"], "newCode": c["new"]}).status_code == 400
    ok = client.post("/me/email/change/confirm", headers=riya, json={"currentCode": c["current"], "newCode": c["new"], "totp": totp_at(secret, int(time.time() // 30))})
    assert ok.status_code == 200, ok.text

def test_staff_recovery_flow_and_payout_cooldown(client, admin, riya):
    generic = client.post("/account-recovery", json={"handle": "@nobody.here", "contactEmail": "a@b.co", "details": "I lost access to my email account last week"}).json()
    r = client.post("/account-recovery", json={"handle": "@riya.makes", "contactEmail": "riya.backup@example.com", "details": "I lost access to my old email; my Loops are Chai-break comedy"}).json()
    assert r == generic  # no account enumeration
    db = SessionLocal(); t = db.query(M.Ticket).filter_by(category="account_recovery", target_id="usr_riya").one(); tid = t.id; db.close()
    assert any(x["id"] == tid for x in client.get("/admin/speakup?category=account_recovery", headers=admin).json()["items"])
    assert client.post("/admin/users/usr_riya/recover", headers=riya, json={"newEmail": "riya.backup@example.com", "ticketId": tid, "note": "verified by video call"}).status_code == 403
    out = client.post("/admin/users/usr_riya/recover", headers=admin, json={"newEmail": "riya.backup@example.com", "ticketId": tid, "note": "verified by video call with ID"}).json()
    assert out["email"] == "r***@example.com" and out["payoutsPausedUntil"]
    assert client.get("/me", headers=riya).status_code == 401
    db = SessionLocal(); assert db.get(M.Ticket, tid).status == "actioned"; db.close()
    from app.routes_recovery import payout_cooldown
    db = SessionLocal(); assert payout_cooldown(db, "usr_riya"); db.close()

def test_a_change_of_address_respects_the_account_limit(client, riya):
    """Also when the new address filled up after the codes were sent."""
    from app import ratelimit
    full = "full@example.com"
    start = lambda: client.post("/me/email/change/start", headers=riya, json={"newEmail": full})  # noqa: E731
    c = start().json()["demoCodes"]
    with SessionLocal() as db:
        for i in range(5): db.add(M.User(id=f"usr_full{i}", handle=f"@full{i}", name="F", email=full, role="fan", hue=1, password_hash="!otp-only", verified=True, email_verified=True))
        db.commit()
    r = client.post("/me/email/change/confirm", headers=riya, json={"currentCode": c["current"], "newCode": c["new"]})
    assert r.status_code == 409 and client.get("/me", headers=riya).json()["email"] != full
    ratelimit.limiter.reset(); assert start().status_code == 409
