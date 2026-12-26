"""A recovery by staff: whoever held the account keeps nothing to come back with; the new address is proved only when a code sent to it comes back."""
import itertools
import pytest
from app import models as M, ratelimit, seed, signup_proof as SP
from app.db import SessionLocal
from tests.conftest import login

N = itertools.count(1)      # a ticket's code has room for 12 letters
UID, OLD, NEW = "usr_riya", "riya@vibeloop.app", "riya.backup@example.com"
def ticket(client, uid=UID, status="open"):
    with SessionLocal() as db: t = M.Ticket(code=f"T-{next(N):06d}", reporter_id=uid, category="account_recovery", target_type="user", target_id=uid, details="d" * 30, evidence=[], priority="high", status=status, at=M.now_ms(), updated_at=M.now_ms(), history=[]); db.add(t); db.commit(); return t.id
def recover(client, who, uid=UID, new=NEW, tid=None): ratelimit.limiter.reset(); return client.post(f"/admin/users/{uid}/recover", headers=who, json={"newEmail": new, "ticketId": tid or ticket(client, uid), "note": "verified by video call with ID"})
def user(uid=UID):
    with SessionLocal() as db: return db.get(M.User, uid)
def code(client, ident): ratelimit.limiter.reset(); return client.post("/auth/otp/request", json={"identifier": ident}).json()["demoCode"]
def enter(client, ident, c): ratelimit.limiter.reset(); return client.post("/auth/otp/verify", json={"identifier": ident, "code": c})

@pytest.fixture(autouse=True)
def _pushes_stay_here(monkeypatch):
    """A recovery sends the last line to the phones it signs out. In the push pool that would run after the case, holding the row of its limit (sec_push) while it waits for
    Expo, and the next case's reset (DROP TABLE kv) would wait for it. Here it runs inside the request, and nothing leaves the machine."""
    from app import push
    def offline(*a, **k): raise push.httpx.ConnectError("no network in tests")
    monkeypatch.setattr(push, "SYNC", True); monkeypatch.setattr(push.httpx, "post", offline)

def test_everything_somebody_could_come_back_with_ends(client, admin):
    ratelimit.limiter.reset(); p = client.post("/auth/login", json={"email": OLD, "password": seed.DEMO_PASSWORD}).json(); hh = {"Authorization": "Bearer " + p["token"]}
    assert client.post("/push/token", headers=hh, json={"token": "ExponentPushToken[holder]", "platform": "ios"}).status_code == 200
    with SessionLocal() as db:
        u = db.get(M.User, UID); u.email_verified, u.phone, u.phone_verified, u.totp_secret, u.mfa_required = True, "+919876500077", True, "x", True; u.settings = {**(u.settings or {}), "totpPending": "x", "allowDuets": False}
        db.add(M.RecoveryCode(user_id=UID, code_hash="y")); db.merge(M.KV(ns="email_change", key=UID, value={"newEmail": "holder@example.com", "exp": M.now_ms() + 9_999_999})); db.merge(M.KV(ns="totpUsed", key=UID, value={"step": 1}))
        for ch, pu in (("email", "login"), ("sms", "login"), ("sms", "change_phone"), ("device", "login")): db.add(M.OtpRequest(user_id=UID, identifier="x", channel=ch, purpose=pu, code_hash="h", expires_at=M.now_ms() + 300_000))
        db.commit()
    by_mail, by_sms = code(client, OLD), code(client, "9876500077")
    with SessionLocal() as db:      # the address has a second account (usr_riya_chat): the code must be the recovered one's, or its 400 below would say nothing
        assert db.query(M.OtpRequest).filter_by(identifier=OLD, channel="email", purpose="login").order_by(M.OtpRequest.at.desc(), M.OtpRequest.id.desc()).first().user_id == UID
    r = recover(client, admin); assert r.status_code == 200, r.text
    u = user(); assert (u.email, u.password_hash, u.totp_secret, u.mfa_required, u.phone, u.phone_verified, u.verified, u.email_verified) == (NEW, "!otp-only", None, False, None, False, True, False) and "totpPending" not in u.settings and u.settings["allowDuets"] is False
    with SessionLocal() as db:
        assert db.query(M.RecoveryCode).filter_by(user_id=UID).count() == 0 and db.query(M.OtpRequest).filter(M.OtpRequest.user_id == UID, M.OtpRequest.used_at.is_(None)).count() == 0 and db.get(M.KV, ("email_change", UID)) is None and db.get(M.KV, ("totpUsed", UID)) is None
        assert db.query(M.AuthSession).filter(M.AuthSession.user_id == UID, M.AuthSession.revoked_at.is_(None)).count() == 0 and db.get(M.PushToken, "ExponentPushToken[holder]") is None
        n = db.query(M.Notice).filter_by(user_id=UID, title="Account recovered").one(); assert "two-step" in n.body and "phone" in n.body
    ratelimit.limiter.reset(); assert client.get("/me", headers=hh).status_code == 401 and client.post("/auth/refresh", json={"refreshToken": p["refreshToken"]}).status_code == 401
    for e in (OLD, NEW): ratelimit.limiter.reset(); assert client.post("/auth/login", json={"email": e, "password": seed.DEMO_PASSWORD}).json().get("user", {}).get("id") != UID
    assert enter(client, OLD, by_mail).status_code == 400 and enter(client, "9876500077", by_sms).status_code == 400 and enter(client, "9876500077", code(client, "9876500077")).status_code == 400
def test_the_other_account_of_the_old_address_keeps_its_own_code(client, admin):
    """The recovered account was finished by its phone alone, so the code sent to the old address was never its: it is the other account's, which stays there and wasn't recovered."""
    with SessionLocal() as db: u = db.get(M.User, UID); u.email_verified, u.phone, u.phone_verified = False, "+919876500077", True; db.commit()
    c = code(client, OLD)
    with SessionLocal() as db: assert db.query(M.OtpRequest).filter_by(identifier=OLD, channel="email", purpose="login").order_by(M.OtpRequest.at.desc(), M.OtpRequest.id.desc()).first().user_id == "usr_riya_chat"
    assert recover(client, admin).status_code == 200
    r = enter(client, OLD, c); assert r.status_code == 200 and r.json()["user"]["id"] == "usr_riya_chat" and UID not in [a["id"] for a in r.json()["accounts"]]
    with SessionLocal() as db: assert db.query(M.AuthSession).filter(M.AuthSession.user_id == UID, M.AuthSession.revoked_at.is_(None)).count() == 0
def test_the_new_address_is_proved_by_its_code(client, admin):
    assert recover(client, admin).status_code == 200 and user().email_verified is False; r = enter(client, NEW, code(client, NEW)); assert r.status_code == 200 and r.json()["user"]["id"] == UID and user().email_verified is True and user().verified is True
def test_a_recovered_account_with_a_phone_again_signs_in_by_sms(client, admin):
    """Finished, its address not proved: signing in isn't finishing."""
    assert recover(client, admin).status_code == 200
    with SessionLocal() as db: u = db.get(M.User, UID); u.phone, u.phone_verified = "+919876500077", True; db.commit()
    r = enter(client, "9876500077", code(client, "9876500077")); assert r.status_code == 200 and r.json()["user"]["id"] == UID and (user().verified, user().email_verified) == (True, False)
def test_one_ticket_one_recovery(client, admin):
    t = ticket(client); assert recover(client, admin, tid=t).status_code == 200 and recover(client, admin, new="second@example.com", tid=t).status_code == 409 and user().email == NEW
    for s in ("actioned", "closed", "rejected"): assert recover(client, admin, new="third@example.com", tid=ticket(client, status=s)).status_code == 409
@pytest.mark.parametrize("role", ["owner", "super_admin", "security_admin", "finance_admin", "support", "custom"])
def test_a_staff_account_only_by_the_owner(client, admin, role):
    with SessionLocal() as db: db.get(M.User, UID).role = role; a = db.query(M.User).filter_by(email="admin@vibeloop.app").one(); a.role = "super_admin"; db.commit()
    assert recover(client, admin).status_code == 403 and user().email == OLD
    with SessionLocal() as db: db.query(M.User).filter_by(email="admin@vibeloop.app").one().role = "owner"; db.commit()
    assert recover(client, admin).status_code == 200
def test_nobody_recovers_their_own_account(client, admin):
    with SessionLocal() as db: me = db.query(M.User).filter_by(email="admin@vibeloop.app").one().id
    assert recover(client, admin, uid=me).status_code == 403
def test_an_erased_account_is_not_recovered(client, admin):
    with SessionLocal() as db: db.get(M.User, UID).settings = {"deletedAt": 5, "deletedBy": "self"}; db.commit()
    assert recover(client, admin).status_code == 404 and user().email == OLD
def test_an_address_that_is_full_is_refused_and_nothing_is_touched(client, admin):
    with SessionLocal() as db:
        for i in range(5): db.add(M.User(id=f"full{i}", email=NEW, handle=f"@full{i}x", name="n", role="creator", hue=1, password_hash="x", verified=True))
        db.commit()
    t = ticket(client); was = user().password_hash; assert recover(client, admin, tid=t).status_code == 409 and user().email == OLD and user().password_hash == was
    with SessionLocal() as db: assert db.get(M.Ticket, t).status == "open"
def test_two_recoveries_with_one_ticket_at_once(client, admin):
    import threading
    t = ticket(client); out, gate = [], threading.Barrier(2); ratelimit.limiter.reset()
    def go(n): gate.wait(10); out.append(client.post(f"/admin/users/{UID}/recover", headers=admin, json={"newEmail": f"r{n}@example.com", "ticketId": t, "note": "verified by video call"}).status_code)
    ts = [threading.Thread(target=go, args=(n,)) for n in (1, 2)]; [x.start() for x in ts]; [x.join(30) for x in ts]; assert sorted(out) == [200, 409]
def test_one_list_for_both():
    import ast, pathlib
    from app import main
    out = set()
    for p in pathlib.Path(main.__file__).parent.rglob("*.py"):
        for f in ast.walk(ast.parse(p.read_text())):
            if isinstance(f, ast.FunctionDef) and any(isinstance(n, ast.Assign) and any(isinstance(t, ast.Attribute) and t.attr == "password_hash" for t in n.targets) for n in ast.walk(f)): out.add((p.name, f.name))
    assert out == {("signup_proof.py", "strip"), ("routes_trust.py", "purge_user"), ("review_account.py", "off"), ("review_account.py", "set_password"),
                   ("routes_password.py", "_apply"), ("set_password.py", "set_password"), ("main.py", "login")}, out   # login: the same password, just proved right, kept as a stronger hash. The two before it set a NEW password (by the person, by the owner's server command) and end every sign-in; review_account (#389): staff set or turn off the store-review account's own password

# ---- the address staff typed may be somebody's ----
def owner_of(client, email=NEW):
    ratelimit.limiter.reset(); r = client.post("/auth/register", json={"birthDate": "1995-01-01", "handle": "realowner", "name": "R", "email": email}).json(); ratelimit.limiter.reset(); x = client.post("/auth/otp/verify", json={"identifier": email, "code": r["demoCode"], "birthDate": "1995-01-01", "name": "R", "handle": "realowner"})      # no device id: own details (own-details)
    assert x.status_code == 200, x.text; return x.json()["user"]["id"]
@pytest.mark.parametrize("first", ["owner", "recovered"])
def test_it_stands_behind_whoever_proved_that_address(client, admin, monkeypatch, first):
    mine = owner_of(client) if first == "owner" else None; assert recover(client, admin).status_code == 200; mine = mine or owner_of(client)
    r = enter(client, NEW, code(client, NEW)); assert r.json()["user"]["id"] == mine and [a["id"] for a in r.json()["accounts"]] == [mine] and user().email_verified is False
    from app import google_signin as G, routes_integrations as RI
    monkeypatch.setattr(G, "verify", lambda t, ids: {"email": NEW, "sub": "123456789", "iat": 1}); monkeypatch.setattr(RI, "get_config", lambda db, k: {"enabled": True, "clientIds": "c"}); ratelimit.limiter.reset(); assert client.post("/auth/google", json={"idToken": "x" * 30}).json()["user"]["id"] == mine
    x = enter(client, "@riya.makes", code(client, "@riya.makes")); assert x.json()["user"]["id"] == UID and user().email_verified is True      # whoever it is for reaches it by its @ID, and that proves it
    with SessionLocal() as db: assert db.get(M.KV, (SP.GIVEN_BACK, UID)) is None
def test_it_takes_no_place_from_the_owner(client, admin):
    from tests.test_user_app import put
    assert recover(client, admin).status_code == 200; ratelimit.limiter.reset(); assert put(client, admin, "base", {"limits": {"maxAccounts": 1}}).status_code == 200; assert owner_of(client)
def test_a_code_for_one_never_proves_the_other(client, admin):
    mine = owner_of(client); assert recover(client, admin).status_code == 200; own, its = code(client, NEW), code(client, "@riya.makes"); assert enter(client, "@riya.makes", own).status_code == 400 or own == its
    assert user().email_verified is False and enter(client, "@riya.makes", its).json()["user"]["id"] == UID and user(mine).email_verified is True
def test_staff_and_the_ticket_see_the_address_masked(client, admin):
    t = ticket(client); r = recover(client, admin, tid=t); assert r.json()["email"] == "r***@example.com"
    with SessionLocal() as db: h = db.get(M.Ticket, t).history[-1]["public"]; assert "r***@example.com" in h and NEW not in h
def test_payouts_pause_for_72_hours_as_before(client, admin):
    from app.routes_recovery import COOLDOWN_MS, payout_cooldown
    now = M.now_ms(); r = recover(client, admin).json()
    with SessionLocal() as db: until = payout_cooldown(db, UID)
    assert until == r["payoutsPausedUntil"] and abs(until - now - COOLDOWN_MS) < 60_000 and COOLDOWN_MS == 72 * 3_600_000; enter(client, NEW, code(client, NEW))
    with SessionLocal() as db: assert payout_cooldown(db, UID) == until      # proving the address doesn't shorten it


def test_the_words_do_not_call_the_new_address_proved(client, admin):
    """Also not beside `verified`, until its own code has come back; an account from before email_verified keeps its words."""
    from app import auth_otp, routes_profile, routes_shield
    def said():
        with SessionLocal() as db:
            u = db.get(M.User, UID); a = db.query(M.User).filter(M.User.role == "owner").first()
            return auth_otp.my_contact(u, db)["emailVerified"], routes_profile.admin_user_detail(UID, a, db)["emailVerified"], next(i for i in routes_shield.shield(u, db)["items"] if i["id"] == "recovery_email")["status"] == "ok"
    with SessionLocal() as db: u = db.get(M.User, UID); u.verified, u.email_verified = True, False; db.commit()
    assert said() == (True, True, True), "older than the column"
    assert recover(client, admin).status_code == 200 and said() == (False, False, False)
    assert enter(client, NEW, code(client, NEW)).status_code == 200 and said() == (True, True, True)


@pytest.mark.parametrize("role,said", [("creator", False), ("moderator", True)])
def test_finished_by_phone_alone_is_not_called_proved(client, admin, role, said):
    """The codes of the address don't reach it, so nothing may say it can be recovered by e-mail. Staff aren't counted among them (by_phone_only)."""
    from app import auth_otp, routes_profile, routes_shield
    with SessionLocal() as db:
        u = db.get(M.User, UID); u.role, u.verified, u.email_verified, u.phone, u.phone_verified = role, True, False, "+919876500078", True; db.commit()
    with SessionLocal() as db:
        u = db.get(M.User, UID); a = db.query(M.User).filter(M.User.role == "owner").first(); c = next(i for i in routes_shield.shield(u, db)["items"] if i["id"] == "recovery_email")
        assert (auth_otp.my_contact(u, db)["emailVerified"], routes_profile.admin_user_detail(UID, a, db)["emailVerified"], c["status"] == "ok") == (said,) * 3
        assert said or "never confirmed" in c["why"]
    with SessionLocal() as db: db.get(M.User, UID).email_verified = True; db.commit()
    with SessionLocal() as db: assert auth_otp.my_contact(db.get(M.User, UID), db)["emailVerified"] is True
