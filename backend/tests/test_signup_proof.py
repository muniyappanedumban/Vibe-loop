"""An address typed into a sign-up proves nothing. The cases marked * fail on f57ddeb4."""
import itertools
import pytest
from app import main, models as M, ratelimit, seed, signup_proof as SP
from app.db import SessionLocal
from app.security import verify_password
from tests.turns import blocked

V, PW = "victim@example.com", "Strong1pass"
ME, HIM = {"x-device-id": "phone-of-the-owner"}, {"x-device-id": "phone-of-a-stranger"}
N = itertools.count()
ADULT = "1995-01-01"   # sign-up asks a date of birth and 18+ (first release); pass birthDate=None to send none
def post(client, path, dev=ME, **b):
    ratelimit.limiter.reset()
    if path == "/auth/signup": b.setdefault("birthDate", ADULT)
    return client.post(path, json=b, headers=dev)
def signup(client, dev=ME, **b):
    """/auth/signup (post() sends an adult date, which the route stores since V9), and the same date written into the database again with teen False, for the cases
    here that finish such an account, or need its refusal to have another reason. post() is the raw route."""
    r = post(client, "/auth/signup", dev, **b); assert r.status_code == 200, r.text
    with SessionLocal() as db: u = db.get(M.User, r.json()["user"]["id"]); u.profile = {**(u.profile or {}), "birthDate": "1995-01-01", "teen": False}; db.commit()
    return r
def register(client, dev=ME, email=V, phone=None, handle=None):
    r = post(client, "/auth/register", dev, birthDate="1995-01-01", handle=handle or f"p{next(N):04d}x", name="N", email=email, **({"phone": phone} if phone else {})); assert r.status_code == 200, r.text; return r.json()
def code(client, ident=V, dev=ME): r = post(client, "/auth/otp/request", dev, identifier=ident); assert r.status_code == 200, r.text; return r.json()["demoCode"]
def mailed(client, ident):
    """The code as it was sent. A staff account's is never in the answer (demo_codes)."""
    from unittest.mock import patch
    from app import auth_otp
    with patch.object(auth_otp, "deliver") as d: code(client, ident)
    return d.call_args.args[4]
def enter(client, c, ident=V, dev=ME, **own): return post(client, "/auth/otp/verify", dev, identifier=ident, code=c, **own)
def own():
    """What whoever proves the address gives for a sign-up that isn't surely this phone's (own_details): their own date, name and a new @ID."""
    return {"birthDate": "1995-01-01", "name": "Me", "handle": f"own{next(N):04d}x"}
def verify(client, dev=ME, email=V, **c): return post(client, "/auth/register/verify", dev, email=email, **c)
def made(client, dev=ME, email=V): r = register(client, dev, email); x = enter(client, r["demoCode"], email, dev); assert x.status_code == 200, x.text; return x.json()
def users(email=V):
    with SessionLocal() as db: return {u.id: (u.verified, u.email_verified, u.phone_verified) for u in db.query(M.User).filter_by(email=email)}
def wrong(c): return f"{(int(c) + 1) % 10**6:06d}"

# (a) signed in to a stranger's account
@pytest.mark.parametrize("phone", [None, "9876543211"])
def test_a_strangers_sign_up_never_gets_the_owners_code(client, phone):      # *
    mine = made(client); register(client, HIM, phone=phone); c = code(client); r = enter(client, c); assert r.status_code == 200 and r.json()["user"]["id"] == mine["user"]["id"], r.text
def test_also_when_the_strangers_is_older(client):
    register(client, HIM); mine = made(client); assert enter(client, code(client)).json()["user"]["id"] == mine["user"]["id"] and sorted(users().values()).count((False, False, False)) == 1
def test_the_strangers_password_ends_when_the_owner_proves_the_address(client):      # *
    s = signup(client, HIM, email=V, password=PW, name="S", handle="stranger1").json(); hh = {"Authorization": "Bearer " + s["token"]}; assert client.get("/me", headers=hh).status_code == 200
    assert client.post("/push/token", headers=hh, json={"token": "ExponentPushToken[strange]", "platform": "ios"}).status_code == 200
    with SessionLocal() as db: u = db.get(M.User, s["user"]["id"]); u.phone = "+919876500099"; db.add(M.RecoveryCode(user_id=u.id, code_hash="y")); db.commit()
    r = enter(client, code(client), **own()); assert r.status_code == 200 and "token" in r.json() and r.json()["user"]["id"] == s["user"]["id"]
    assert client.get("/me", headers=hh).status_code == 401 and post(client, "/auth/login", HIM, email=V, password=PW).status_code == 401 and post(client, "/auth/refresh", HIM, refreshToken=s["refreshToken"]).status_code == 401
    with SessionLocal() as db:
        u = db.get(M.User, s["user"]["id"]); assert (u.password_hash, u.totp_secret, u.phone, u.verified, u.email_verified) == ("!otp-only", None, None, True, True) and db.query(M.RecoveryCode).filter_by(user_id=u.id).count() == 0
        assert db.get(M.PushToken, "ExponentPushToken[strange]") is None and db.query(M.Notice).filter_by(user_id=u.id, title="Your email is confirmed").count() == 1
def test_it_happens_once(client):
    s = signup(client, email=V, password=PW, name="S", handle="owner11").json(); enter(client, code(client))
    from app.security import hash_password
    with SessionLocal() as db: db.get(M.User, s["user"]["id"]).password_hash = hash_password(PW); db.commit()
    assert enter(client, code(client)).status_code == 200 and post(client, "/auth/login", email=V, password=PW).status_code == 200
def test_nobody_who_was_proved_before_loses_anything(client):
    """The seeded, staff and every finished account: their passwords stay, also when they use a code for the first time."""
    for e in ("riya@vibeloop.app", "admin@vibeloop.app"):
        r = enter(client, mailed(client, e), e); assert r.status_code == 200
        with SessionLocal() as db: assert all(verify_password(seed.DEMO_PASSWORD, u.password_hash) for u in db.query(M.User).filter_by(email=e) if not u.password_hash.startswith("!"))
        assert post(client, "/auth/login", email=e, password=seed.DEMO_PASSWORD).status_code == 200
def test_staff_are_never_changed_by_it(client):
    s = signup(client, email=V, password=PW, name="S", handle="staffer1").json()
    with SessionLocal() as db: db.get(M.User, s["user"]["id"]).role = "support"; db.commit()
    enter(client, code(client))
    with SessionLocal() as db: assert verify_password(PW, db.get(M.User, s["user"]["id"]).password_hash)
def test_google_proves_the_address_too(client, monkeypatch):      # *
    from app import google_signin as G, routes_integrations as RI
    monkeypatch.setattr(G, "verify", lambda t, ids: {"email": V, "sub": "123456789", "iat": 1}); monkeypatch.setattr(RI, "get_config", lambda db, k: {"enabled": True, "clientIds": "c"})
    go = lambda: post(client, "/auth/google", idToken="x" * 30); register(client, HIM, phone="9876543211"); assert go().status_code == 404      # not finished this way
    signup(client, HIM, email=V, password=PW, name="S", handle="stranger1"); assert go().status_code == 404      # begun on another phone: not finished this way either
    s = signup(client, email=V, password="Other1pass", name="S", handle="owner11").json(); r = go(); assert r.status_code == 200 and r.json()["user"]["id"] == s["user"]["id"] and post(client, "/auth/login", email=V, password="Other1pass").status_code == 401
    with SessionLocal() as db: u = db.get(M.User, s["user"]["id"]); u.verified = u.email_verified = False; db.commit()
    mine = made(client); assert go().json()["user"]["id"] == mine["user"]["id"]      # a finished one first

# (b) locked out by a stranger's phone
def test_a_strangers_phone_doesnt_lock_the_owner_out(client):      # *
    mine = made(client); register(client, HIM, phone="9876543211"); r = enter(client, code(client)); assert r.status_code == 200 and r.json()["user"]["id"] == mine["user"]["id"]
def test_wrong_guesses_count_for_the_address_not_per_account(client):
    made(client); mail = register(client, ME)["demoCode"]; c = code(client); bad = next(f"{i:06d}" for i in range(9) if f"{i:06d}" not in (mail, c))
    assert [enter(client, bad).status_code for _ in range(5)] == [400] * 4 + [429] and enter(client, c).status_code == 429 and enter(client, mail).status_code == 429
    assert enter(client, code(client)).status_code == 200      # a new code is a new start, the old one stays shut
def test_each_of_several_sign_ups_is_opened_by_its_own_code_and_five_are_asked(client):
    made(client); rs = [register(client, ME)["demoCode"] for _ in range(3)]; ids = [enter(client, x).json()["user"]["id"] for x in rs]; assert len(set(ids)) == 3
    with SessionLocal() as db: [setattr(u, "verified", False) for u in db.query(M.User).filter_by(email=V) if u.id in ids[1:]]; db.commit()
    cs = [register(client, ME)["demoCode"] for _ in range(6)]; assert enter(client, cs[0]).status_code == 400 and enter(client, cs[1]).status_code == 200

# (c) the accounts of an address used up by strangers
def test_unfinished_ones_dont_use_up_the_accounts(client):      # *
    for _ in range(7): register(client, HIM)
    assert made(client)["user"]["id"] and post(client, "/auth/register", birthDate="1995-01-01", handle="stillroom", name="N", email=V).status_code == 200
def test_finished_ones_do_and_it_is_asked_again_at_the_end(client):
    from tests.test_user_app import put
    from tests.conftest import login
    ratelimit.limiter.reset(); adm = login(client, "admin@vibeloop.app"); assert put(client, adm, "base", {"limits": {"maxAccounts": 1}}).status_code == 200
    a, b = register(client), register(client); assert enter(client, b["demoCode"]).status_code == 200; r = enter(client, a["demoCode"]); assert r.status_code in (400, 409) and sum(v for v, *_ in users().values()) == 1
    assert post(client, "/auth/register", birthDate="1995-01-01", handle="noroom1", name="N", email=V).status_code == 409
def test_a_strangers_password_account_doesnt_block_the_owners_sign_up(client):      # *
    post(client, "/auth/signup", HIM, email=V, password=PW, name="S", handle="stranger1"); r = post(client, "/auth/signup", email=V, password="Other1pass", name="O", handle="owner11"); assert r.status_code == 200
    assert post(client, "/auth/signup", email=V, password="Other1pass", name="O", handle="owner12").status_code == 409 and post(client, "/auth/signup", email=V, password="Third1pass", name="O", handle="owner11").status_code == 409
    made(client, email="done@example.com"); assert post(client, "/auth/signup", email="done@example.com", password=PW, name="O", handle="owner13").status_code == 409

# a sign-up is finished by whoever began it
def test_a_code_the_strangers_sign_up_sent_finishes_nothing_for_anybody(client):      # *
    s = register(client, HIM, phone="9876543211"); r = verify(client, ME, emailCode=s["email"]["demoCode"]); assert r.status_code == 400 and list(users().values()) == [(False, False, False)]
    assert verify(client, HIM, phoneCode=s["phone"]["demoCode"]).json() == {"done": False, "emailVerified": False, "phoneVerified": True} and enter(client, s["email"]["demoCode"]).status_code == 400
def test_a_stranger_who_comes_after_doesnt_take_over_the_owners_sign_up(client):      # *
    a = register(client, ME, phone="9876543210"); register(client, HIM, phone="9876543211")
    assert verify(client, ME, emailCode=a["email"]["demoCode"]).json()["emailVerified"] is True; r = verify(client, ME, phoneCode=a["phone"]["demoCode"]); assert r.status_code == 200 and r.json()["done"] is True
def test_both_codes_belong_to_one_sign_up(client):
    a, b = register(client, ME, phone="9876543210"), register(client, ME, phone="9876543211"); r = verify(client, ME, emailCode=b["email"]["demoCode"], phoneCode=a["phone"]["demoCode"])
    assert r.status_code == 400 and set(users().values()) == {(False, False, False)}; assert verify(client, ME, emailCode=b["email"]["demoCode"], phoneCode=b["phone"]["demoCode"]).json()["done"] is True
def test_resend_is_for_ones_own(client):
    a = register(client, ME, phone="9876543210"); register(client, HIM, phone="9876543211")
    with SessionLocal() as db:
        for r in db.query(M.OtpRequest): r.expires_at -= 60_000
        db.commit()
    c = post(client, "/auth/otp/resend", ME, email=V, channel="email").json()["demoCode"]; assert verify(client, ME, emailCode=c).json()["emailVerified"] is True
    assert sorted(users().values()) == [(False, False, False), (False, True, False)]
def test_older_apps_email_only_sign_up_still_works(client):
    """Apps that send no device id, by @ID and by address, with and without a finished account on that address."""
    for ident in (None, "@oldapp1"):
        e = f"old{next(N)}@example.com"; h = "oldapp1" if ident else None; r = register(client, {}, e, handle=h); x = enter(client, r["demoCode"], ident or e, {}, **own()); assert x.status_code == 200 and users(e) == {x.json()["user"]["id"]: (True, True, False)}
        r = register(client, {}, e); y = enter(client, r["demoCode"], e, {}, **own()); assert y.status_code == 200 and y.json()["user"]["id"] != x.json()["user"]["id"] and all(v for v, *_ in users(e).values())
def test_a_sign_up_begun_before_this_rule_can_be_finished(client):
    r = register(client, HIM)
    with SessionLocal() as db: [db.delete(k) for k in db.query(M.KV).filter_by(ns=SP.NS)]; db.commit()
    assert enter(client, r["demoCode"], **own()).status_code == 200      # not surely this phone's: own details (own-details)
def test_two_codes_alive_at_once_each_opens_its_own(client):
    mine = made(client)["user"]["id"]; c = code(client); r = register(client, ME)["demoCode"]; y = enter(client, r); assert y.status_code == 200 and y.json()["user"]["id"] != mine and enter(client, c).json()["user"]["id"] == mine
def test_a_code_works_once(client): made(client); c = code(client); assert enter(client, c).status_code == 200 and enter(client, c).status_code == 400
@pytest.mark.parametrize("c", ["", "12345", "1234567", "abcdef", "١٢٣٤٥٦", "      ", "-12345"])
def test_what_is_no_code(client, c): made(client); code(client); assert enter(client, c).status_code in (400, 422)
def test_nothing_is_said_about_who_exists(client):
    made(client); a = post(client, "/auth/otp/request", identifier=V).json(); b = post(client, "/auth/otp/request", identifier="nobody@example.com").json(); assert set(a) == set(b)
    assert (enter(client, wrong(a["demoCode"])).status_code, enter(client, b["demoCode"], "nobody@example.com").status_code) == (400, 400)
def test_the_phones_id_is_forgotten_at_the_end_and_by_an_erasure(client):
    made(client); register(client, HIM)
    with SessionLocal() as db:
        left = {k.key for k in db.query(M.KV).filter_by(ns=SP.NS)}; un = next(i for i, (v, *_) in users().items() if not v); assert left == {un}
        from app.routes_trust import purge_user
        purge_user(db, db.get(M.User, un), "t"); db.commit(); assert db.query(M.KV).filter_by(ns=SP.NS).count() == 0
def test_two_guesses_at_the_same_moment_count_as_two(client):
    import threading
    made(client); c = code(client); out, gate = [], threading.Barrier(4)
    def go(): gate.wait(10); out.append(client.post("/auth/otp/verify", json={"identifier": V, "code": wrong(c)}, headers=ME).status_code)
    ratelimit.limiter.reset(); ts = [threading.Thread(target=go) for _ in range(4)]; [t.start() for t in ts]; [t.join(30) for t in ts]
    with SessionLocal() as db: assert max(r.attempts for r in db.query(M.OtpRequest).filter(M.OtpRequest.code_hash.isnot(None), M.OtpRequest.used_at.is_(None))) == 4 and out == [400] * 4

# ---- clients without an id of their own ----
def test_two_clients_without_an_id_are_not_the_same_phone(client):      # *
    """The stranger's sign-up (no id) after the owner's (no id): the owner's codes finish the owner's; the stranger's code, typed by the owner, finishes nothing."""
    a = register(client, {}, phone="9876543210"); s = register(client, {}, phone="9876543211")
    assert verify(client, {}, emailCode=s["email"]["demoCode"]).status_code == 400 and verify(client, {}, emailCode=s["email"]["demoCode"], phoneCode=a["phone"]["demoCode"]).status_code == 400 and verify(client, {}, phoneCode=s["phone"]["demoCode"]).status_code == 400
    assert set(users().values()) == {(False, False, False)}; r = verify(client, {}, emailCode=a["email"]["demoCode"], phoneCode=a["phone"]["demoCode"], **own()); assert r.status_code == 200 and r.json()["done"] is True
def test_the_ticket_is_as_good_as_the_phone(client):
    a = register(client, {}, phone="9876543210"); s = register(client, {}, phone="9876543211"); go = lambda t, **c: verify(client, {}, ticket=t, **c)
    assert a["signupTicket"] != s["signupTicket"] and go(a["signupTicket"], emailCode=a["email"]["demoCode"]).json()["emailVerified"] is True and go("x" * 32, phoneCode=a["phone"]["demoCode"]).status_code == 400
    assert go(a["signupTicket"], phoneCode=a["phone"]["demoCode"]).json()["done"] is True
    with SessionLocal() as db: assert all(a["signupTicket"] not in str(k.value) and s["signupTicket"] not in str(k.value) for k in db.query(M.KV).filter_by(ns=SP.NS))
    with SessionLocal() as db:
        for r in db.query(M.OtpRequest): r.expires_at -= 60_000
        db.commit()
    assert post(client, "/auth/otp/resend", {}, email=V, channel="email", ticket=s["signupTicket"]).status_code == 200
def test_by_email_only_without_an_id_the_code_decides(client):
    a, s = register(client, {})["demoCode"], register(client, {})["demoCode"]; x = enter(client, a, V, {}, **own()); assert x.status_code == 200 and sum(v for v, *_ in users().values()) == 1
def test_begun_before_this_rule_with_a_phone_needs_both_at_once(client):
    a = register(client, HIM, phone="9876543210")
    with SessionLocal() as db: [db.delete(k) for k in db.query(M.KV).filter_by(ns=SP.NS)]; db.commit()
    assert verify(client, ME, emailCode=a["email"]["demoCode"]).status_code == 400 and verify(client, ME, emailCode=a["email"]["demoCode"], phoneCode=a["phone"]["demoCode"], **own()).json()["done"] is True

# ---- a second factor ----
def two_step(uid):
    from app.crypto_store import encrypt
    from app.routes_security import new_secret
    s = new_secret()
    with SessionLocal() as db: db.get(M.User, uid).totp_secret = encrypt(s); db.commit()
    return s
def second(client, ticket, secret):
    import time
    from app.routes_security import totp_at
    return post(client, "/auth/mfa/verify", ticket=ticket, code=totp_at(secret, int(time.time()) // 30))
def test_whoever_reads_the_mailbox_doesnt_pass_the_second_step(client):
    """The owner set password and second step before proving the address: a code to it takes neither away."""
    s = signup(client, email=V, password=PW, name="O", handle="owner11").json(); secret = two_step(s["user"]["id"]); r = enter(client, code(client)); assert r.status_code == 200 and r.json()["mfaRequired"] is True and "token" not in r.json() and "user" not in r.json()
    with SessionLocal() as db: u = db.get(M.User, s["user"]["id"]); assert verify_password(PW, u.password_hash) and u.totp_secret and (u.verified, u.email_verified) == (False, False)
    assert second(client, r.json()["mfaTicket"], secret).status_code == 200
    with SessionLocal() as db: u = db.get(M.User, s["user"]["id"]); assert verify_password(PW, u.password_hash) and u.totp_secret and (u.verified, u.email_verified) == (True, True)      # both shown: everything stays
def test_a_strangers_second_step_locks_nobody_out(client):
    s = signup(client, HIM, email=V, password=PW, name="S", handle="stranger1").json(); two_step(s["user"]["id"]); assert enter(client, code(client), **own()).json()["mfaRequired"] is True
    mine = made(client); assert mine["user"]["id"] != s["user"]["id"] and enter(client, code(client)).json()["user"]["id"] == mine["user"]["id"]
def test_password_and_second_step_prove_no_address(client):
    s = signup(client, email=V, password=PW, name="O", handle="owner11").json(); secret = two_step(s["user"]["id"]); t = post(client, "/auth/login", email=V, password=PW).json()["mfaTicket"]; assert second(client, t, secret).status_code == 200 and users()[s["user"]["id"]] == (False, False, False)
def test_two_step_switched_off_for_everybody_is_no_second_step(client, monkeypatch):
    from app import routes_security as RS
    s = signup(client, email=V, password=PW, name="O", handle="owner11").json(); two_step(s["user"]["id"]); monkeypatch.setattr(RS, "mfa_on", lambda db, u: False); assert "token" in enter(client, code(client)).json()
    with SessionLocal() as db: assert db.get(M.User, s["user"]["id"]).password_hash == "!otp-only"

# ---- a refusal uses nothing up ----
def test_no_room_leaves_both_codes_unused(client, monkeypatch):
    from fastapi import HTTPException
    a = register(client, ME, phone="9876543210"); m = register(client, ME, email="two@example.com")["demoCode"]
    def full(*x): raise HTTPException(409, "This email already has 1 accounts")
    with monkeypatch.context() as mp:
        mp.setattr(SP, "room", full); assert verify(client, ME, emailCode=a["email"]["demoCode"], phoneCode=a["phone"]["demoCode"]).status_code == 409 and enter(client, m, "two@example.com").status_code == 409
        with SessionLocal() as db: assert db.query(M.OtpRequest).filter(M.OtpRequest.used_at.isnot(None)).count() == 0
        assert set(users().values()) == {(False, False, False)}
    assert verify(client, ME, emailCode=a["email"]["demoCode"], phoneCode=a["phone"]["demoCode"]).json()["done"] is True and enter(client, m, "two@example.com").status_code == 200
def test_two_finishes_at_once_dont_pass_the_limit(client):
    import threading
    from tests.conftest import login
    from tests.test_user_app import put
    ratelimit.limiter.reset(); assert put(client, login(client, "admin@vibeloop.app"), "base", {"limits": {"maxAccounts": 1}}).status_code == 200
    cs = [register(client, ME)["demoCode"] for _ in range(2)]; out, gate = [], threading.Barrier(2); ratelimit.limiter.reset()
    def go(c): gate.wait(10); out.append(client.post("/auth/otp/verify", json={"identifier": V, "code": c}, headers=ME).status_code)
    ts = [threading.Thread(target=go, args=(c,)) for c in cs]; [t.start() for t in ts]; [t.join(30) for t in ts]; assert sorted(out) == [200, 409] and sum(v for v, *_ in users().values()) == 1
def test_a_finish_beside_an_erasure_makes_no_circle(client):
    import threading
    r = register(client, ME); uid = next(iter(users())); out = []; ratelimit.limiter.reset()
    with SessionLocal() as db:
        db.get(M.User, uid, with_for_update=True); t = threading.Thread(target=lambda: out.append(client.post("/auth/otp/verify", json={"identifier": V, "code": r["demoCode"]}, headers=ME).status_code)); t.start(); assert blocked(t)
        for x in db.query(M.OtpRequest).filter_by(user_id=uid).with_for_update(): db.delete(x)
        db.commit()
    t.join(30); assert out == [400]
def test_signing_up_is_no_way_to_try_passwords(client):
    post(client, "/auth/signup", HIM, email=V, password=PW, name="S", handle="stranger1"); ratelimit.limiter.reset(); out = [client.post("/auth/signup", json={"email": V, "password": f"Guess{i}pass", "name": "G", "handle": f"guess{i}x", "birthDate": ADULT}, headers=ME).status_code for i in range(8)]; assert out[-1] == 429

# ---- what a stranger can come back with (vibeloop3's P1) ----
def test_the_strangers_own_phone_goes_too_also_a_proved_one(client):      # *
    s = signup(client, HIM, email=V, password=PW, name="S", handle="stranger1").json(); hh = {"Authorization": "Bearer " + s["token"], **HIM}; ratelimit.limiter.reset()
    c = client.post("/me/phone/start", headers=hh, json={"phone": "9876500077"}).json()["demoCode"]; assert client.post("/me/phone/confirm", headers=hh, json={"code": c}).status_code == 200
    sms = post(client, "/auth/otp/request", HIM, identifier="9876500077").json()["demoCode"]      # a sign-in code already on the stranger's phone
    assert enter(client, code(client), **own()).status_code == 200 and enter(client, sms, "9876500077", HIM).status_code == 400
    with SessionLocal() as db:
        for r in db.query(M.OtpRequest): r.expires_at -= 60_000
        db.commit()
    assert enter(client, post(client, "/auth/otp/request", HIM, identifier="9876500077").json()["demoCode"], "9876500077", HIM).status_code == 400
    with SessionLocal() as db: u = db.get(M.User, s["user"]["id"]); assert (u.phone, u.phone_verified) == (None, False)
def test_a_phone_or_address_change_under_way_ends(client):
    s = signup(client, HIM, email=V, password=PW, name="S", handle="stranger1").json(); hh = {"Authorization": "Bearer " + s["token"], **HIM}; ratelimit.limiter.reset()
    client.post("/me/phone/start", headers=hh, json={"phone": "9876500077"}); ratelimit.limiter.reset(); client.post("/me/email/change/start", headers=hh, json={"newEmail": "strange@example.com"})
    with SessionLocal() as db: db.merge(M.KV(ns="email_change", key=s["user"]["id"], value={"newEmail": "strange@example.com", "exp": M.now_ms() + 600_000})); db.commit()
    assert enter(client, code(client), **own()).status_code == 200
    with SessionLocal() as db: assert db.get(M.KV, ("email_change", s["user"]["id"])) is None and db.query(M.OtpRequest).filter(M.OtpRequest.user_id == s["user"]["id"], M.OtpRequest.used_at.is_(None)).count() == 0
def test_two_first_proofs_at_once_are_one(client):
    import threading
    s = signup(client, HIM, email=V, password=PW, name="S", handle="stranger1").json(); c = code(client); mine = own(); out, gate = [], threading.Barrier(2); ratelimit.limiter.reset()
    def go(): gate.wait(10); out.append(client.post("/auth/otp/verify", json={"identifier": V, "code": c, **mine}, headers=ME).status_code)
    ts = [threading.Thread(target=go) for _ in range(2)]; [t.start() for t in ts]; [t.join(30) for t in ts]; assert sorted(out) == [200, 400]
    with SessionLocal() as db: assert db.query(M.Notice).filter_by(user_id=s["user"]["id"], title="Your email is confirmed").count() == 1 and db.get(M.User, s["user"]["id"]).password_hash == "!otp-only"
def test_signing_up_is_counted_per_person_behind_a_proxy(client, monkeypatch):
    """Behind the load balancer everybody comes from one address: the limit is for whoever it names, not for all of them together."""
    monkeypatch.setattr(ratelimit, "TRUST_PROXY", True); monkeypatch.setattr(ratelimit, "TRUST_PROXY_HOPS", 2); ratelimit.limiter.reset()      # a load balancer and our own proxy
    monkeypatch.setitem(ratelimit.NET_LIMITS, "register", 5)      # dc8d044bb: an address has its own, higher limit (shared networks); small here so it is reached
    go = lambda i, ip: client.post("/auth/signup", json={"email": f"px{i}@example.com", "password": PW, "name": "P", "handle": f"proxy{i}x", "birthDate": ADULT}, headers={"x-forwarded-for": f"{ip}, 10.0.0.1"}).status_code
    assert [go(i, f"203.0.113.{i}") for i in range(8)] == [200] * 8 and [go(20 + i, "203.0.113.99") for i in range(6)][-1] == 429

# ---- a phone proves a phone (vibeloop3's P7) ----
def test_a_proved_phone_finishes_no_password_account(client):      # *
    s = signup(client, HIM, email=V, password=PW, name="S", handle="stranger1").json(); hh = {"Authorization": "Bearer " + s["token"], **HIM}; ratelimit.limiter.reset()
    c = client.post("/me/phone/start", headers=hh, json={"phone": "9876500077"}).json()["demoCode"]; assert client.post("/me/phone/confirm", headers=hh, json={"code": c}).status_code == 200
    r = enter(client, code(client, "9876500077", HIM), "9876500077", HIM); assert r.status_code == 403 and "token" not in r.text and users()[s["user"]["id"]] == (False, False, True)
    mine = made(client); assert mine["user"]["id"] != s["user"]["id"] and users()[s["user"]["id"]][0] is False and enter(client, code(client)).json()["user"]["id"] == mine["user"]["id"]
    assert post(client, "/auth/login", HIM, email=V, password=PW).json()["user"]["id"] == s["user"]["id"]      # the stranger has what they made, the owner's account has nothing of it
def test_a_proved_phone_finishes_no_sign_up(client):      # *
    s = register(client, HIM, phone="9876543211"); assert verify(client, HIM, phoneCode=s["phone"]["demoCode"]).json() == {"done": False, "emailVerified": False, "phoneVerified": True}; sid = next(iter(users()))
    with SessionLocal() as db:
        for r in db.query(M.OtpRequest): r.expires_at -= 60_000
        db.commit()
    r = enter(client, code(client, "9876543211", HIM), "9876543211", HIM); assert r.status_code == 403 and "token" not in r.text; mine = made(client); assert mine["user"]["id"] != sid and users()[sid][0] is False and enter(client, code(client)).json()["user"]["id"] == mine["user"]["id"]
def test_finishing_asks_for_the_address_wherever_it_is_called_from():
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as e: SP.done(None, M.User(id="x", email=V, verified=False, email_verified=False))
    assert e.value.status_code == 403
def test_by_phone_a_finished_account_signs_in_as_always(client):
    s = register(client, ME, phone="9876543210"); assert verify(client, ME, emailCode=s["email"]["demoCode"], phoneCode=s["phone"]["demoCode"]).json()["done"] is True
    with SessionLocal() as db: uid = next(iter(users())); db.get(M.User, uid).email_verified = False; db.commit()      # an older finished account, or one given back by staff
    assert enter(client, code(client, "9876543210"), "9876543210").status_code == 200
@pytest.mark.parametrize("who", [ME, HIM, {}])
@pytest.mark.parametrize("old", [False, True])
def test_nobody_is_signed_in_without_a_code(client, who, old):      # *
    """The address is proved, the phone not yet; a stranger signs up with the same number, so it is taken off this one: without a code that isn't "done" for anybody."""
    r = register(client, ME, phone="9876543210"); assert verify(client, ME, emailCode=r["email"]["demoCode"]).json() == {"done": False, "emailVerified": True, "phoneVerified": False}; uid = next(iter(users()))
    if old:
        with SessionLocal() as db: db.delete(db.get(M.KV, (SP.NS, uid))); db.commit()      # begun before this rule
    register(client, HIM, email="stranger@example.com", phone="9876543210")
    with SessionLocal() as db: assert db.get(M.User, uid).phone is None
    for c in ({}, {"emailCode": "000000"}, {"phoneCode": "000000"}, {"emailCode": ""}):
        x = verify(client, who, **c); assert "token" not in x.text and "mfaTicket" not in x.text and users()[uid][0] is False, x.text
    x = enter(client, code(client), **own()); assert x.status_code == 200 and x.json()["user"]["id"] == uid      # the owner goes on with a code to the address (own details where it isn't surely this phone)
class Rows:
    """Only what done() asks of a session."""
    def __init__(self): self.gone = []
    def get(self, m, k): return k
    def delete(self, k): self.gone.append(k)
@pytest.mark.parametrize("verified,email,ok", [(True, False, True), (True, True, True), (False, True, True), (False, False, False)])
def test_unit_only_finishing_asks_for_the_address(verified, email, ok, monkeypatch):
    from fastapi import HTTPException
    monkeypatch.setattr(SP, "of_age", lambda db, u: None)      # the age has its own file (test_finish_age); this stub has no settings
    db, u = Rows(), M.User(id="x", email=V, verified=verified, email_verified=email, profile={"birthDate": "1995-01-01"})      # an adult: only the address is asked here
    if ok: SP.done(db, u); assert u.verified is True and u.email_verified is email and db.gone == [(SP.NS, "x")]
    else:
        with pytest.raises(HTTPException): SP.done(db, u)
        assert u.verified is False and db.gone == []
def finished(client, **kw):
    """Finished, address not proved (given back by staff, seeded, by phone before this rule)."""
    with SessionLocal() as db: db.add(M.User(**{"id": "usr_done", "email": V, "handle": "@done1x", "name": "D", "role": "creator", "hue": 1, "password_hash": "!otp-only", "verified": True, "email_verified": False, "created_at": 1, **kw})); db.commit()
PHONE = {"phone": "+919876500077", "phone_verified": True}
@pytest.mark.parametrize("role", ["creator", "support"])
def test_a_finished_one_by_sms(client, role):
    finished(client, role=role, **PHONE); r = enter(client, mailed(client, "9876500077"), "9876500077"); assert r.status_code == 200 and r.json()["user"]["id"] == "usr_done" and users()["usr_done"] == (True, False, True)
@pytest.mark.parametrize("ident", [V, "@done1x"])
def test_a_finished_one_by_the_address(client, ident):
    finished(client); r = enter(client, code(client, ident), ident); assert r.status_code == 200 and r.json()["user"]["id"] == "usr_done" and users()["usr_done"] == (True, True, False)
def test_a_finished_one_by_google(client, monkeypatch):
    from app import google_signin as G, routes_integrations as RI
    monkeypatch.setattr(G, "verify", lambda t, ids: {"email": V, "sub": "123456789", "iat": 1}); monkeypatch.setattr(RI, "get_config", lambda db, k: {"enabled": True, "clientIds": "c"})
    finished(client); r = post(client, "/auth/google", idToken="x" * 30); assert r.status_code == 200 and r.json()["user"]["id"] == "usr_done"
@pytest.mark.parametrize("by", ["sms", "email", "password"])
def test_a_finished_one_with_a_second_step(client, by):
    from app.security import hash_password
    finished(client, **(PHONE if by == "sms" else {}), **({"password_hash": hash_password(PW)} if by == "password" else {})); secret = two_step("usr_done")
    r = post(client, "/auth/login", email=V, password=PW) if by == "password" else enter(client, code(client, "9876500077" if by == "sms" else V), "9876500077" if by == "sms" else V)
    assert r.status_code == 200 and "mfaTicket" in r.json(), r.text; x = second(client, r.json()["mfaTicket"], secret); assert x.status_code == 200 and x.json()["user"]["id"] == "usr_done", x.text
def test_a_finished_one_by_its_password(client):
    from app.security import hash_password
    finished(client, password_hash=hash_password(PW)); assert post(client, "/auth/login", email=V, password=PW).json()["user"]["id"] == "usr_done" and users()["usr_done"] == (True, False, False)
def test_a_sign_up_under_way_changes_nothing_for_a_finished_one(client):
    finished(client, **PHONE); r = register(client, ME); assert verify(client, ME, emailCode=r["demoCode"]).status_code == 400 and users()["usr_done"] == (True, False, True)
    assert enter(client, code(client, "9876500077"), "9876500077").json()["user"]["id"] == "usr_done"
def test_nobody_is_verified_anywhere_else():
    """Who may write verified=True: done(), and the two in routes_recovery."""
    import ast, pathlib
    out = set()
    for p in pathlib.Path(main.__file__).parent.rglob("*.py"):
        for f in ast.walk(ast.parse(p.read_text())):
            if isinstance(f, ast.FunctionDef):
                for n in ast.walk(f):
                    if isinstance(n, ast.Assign) and any(isinstance(t, ast.Attribute) and t.attr == "verified" and getattr(t.value, "id", "") in ("u", "user", "x", "a", "me") for t in n.targets) and ast.unparse(n.value) != "False" and p.name != "business_brands.py": out.add((p.name, f.name))
    assert out == {("signup_proof.py", "done"), ("routes_recovery.py", "change_confirm"), ("routes_recovery.py", "staff_recover")}, out
def test_an_old_second_step_ticket_doesnt_survive_a_first_proof(client):
    s = signup(client, HIM, email=V, password=PW, name="S", handle="stranger1").json(); secret = two_step(s["user"]["id"]); t = post(client, "/auth/login", HIM, email=V, password=PW).json()["mfaTicket"]
    with SessionLocal() as db: u = db.get(M.User, s["user"]["id"]); u.token_version = (u.token_version or 0) + 1; db.commit()
    assert second(client, t, secret).status_code == 401

# ---- accounts that were finished by phone only, before this rule ----
def phone_only(client, phone="+919876500077", email=V):
    with SessionLocal() as db: db.add(M.User(id="usr_byphone", email=email, handle="@byphone1", name="P", role="creator", hue=1, password_hash="!otp-only", verified=True, email_verified=False, phone=phone, phone_verified=True, created_at=1)); db.commit()
def test_they_keep_what_they_have(client):
    from app.security import hash_password
    phone_only(client); pw = hash_password(PW)
    with SessionLocal() as db: db.get(M.User, "usr_byphone").password_hash = pw; db.commit()
    assert enter(client, code(client, "9876500077"), "9876500077").json()["user"]["id"] == "usr_byphone" and post(client, "/auth/login", email=V, password=PW).json()["user"]["id"] == "usr_byphone"
    made(client)
    with SessionLocal() as db: u = db.get(M.User, "usr_byphone"); assert (u.verified, u.email_verified, u.phone, u.phone_verified, u.password_hash) == (True, False, "+919876500077", True, pw)
def test_they_are_not_the_addresss(client):      # *
    """Older than the owner's account, so it would have been the first to be taken."""
    phone_only(client); c = code(client); assert enter(client, c).status_code == 400      # the address has no account yet: the same answer as for any address, and no code was made
    with SessionLocal() as db: assert db.query(M.OtpRequest).filter_by(user_id="usr_byphone").count() == 0
    mine = made(client); r = enter(client, code(client)); assert r.json()["user"]["id"] == mine["user"]["id"] and [a["id"] for a in r.json()["accounts"]] == [mine["user"]["id"]]
def test_they_take_no_place_and_block_no_sign_up(client):      # *
    from tests.conftest import login
    from tests.test_user_app import put
    ratelimit.limiter.reset(); assert put(client, login(client, "admin@vibeloop.app"), "base", {"limits": {"maxAccounts": 1}}).status_code == 200; phone_only(client)
    assert post(client, "/auth/signup", email=V, password=PW, name="O", handle="owner11").status_code == 200 and made(client)["user"]["id"] != "usr_byphone"
def test_google_doesnt_take_them_for_the_addresss(client, monkeypatch):
    from app import google_signin as G, routes_integrations as RI
    monkeypatch.setattr(G, "verify", lambda t, ids: {"email": V, "sub": "123456789", "iat": 1}); monkeypatch.setattr(RI, "get_config", lambda db, k: {"enabled": True, "clientIds": "c"}); phone_only(client)
    assert post(client, "/auth/google", idToken="x" * 30).status_code == 404; mine = made(client); assert post(client, "/auth/google", idToken="x" * 30).json()["user"]["id"] == mine["user"]["id"]
@pytest.mark.parametrize("kw,is_", [({}, True), ({"email_verified": True}, False), ({"phone_verified": False}, False), ({"verified": False}, False), ({"role": "support"}, False), ({"role": "owner"}, False)])
def test_how_they_are_told_apart(kw, is_): assert SP.by_phone_only(M.User(**{"id": "x", "role": "creator", "verified": True, "email_verified": False, "phone_verified": True, **kw})) is is_
def test_seeded_and_staff_accounts_are_none_of_them(client):
    with SessionLocal() as db: assert [u.id for u in db.query(M.User) if SP.by_phone_only(u)] == []

@pytest.mark.parametrize("when", [1, 9_999_999_999_999])
def test_who_proved_the_address_stands_before_who_didnt(client, monkeypatch, when):
    """A finished account that never proved it (a seeded one, or one given back by staff), older or newer than the owner's."""
    mine = made(client)["user"]["id"]
    with SessionLocal() as db: db.add(M.User(id="usr_other", email=V, handle="@other1x", name="O", role="creator", hue=1, password_hash="!otp-only", verified=True, email_verified=False, created_at=when)); db.commit()
    assert enter(client, code(client)).json()["user"]["id"] == mine
    from app import google_signin as G, routes_integrations as RI
    monkeypatch.setattr(G, "verify", lambda t, ids: {"email": V, "sub": "123456789", "iat": 1}); monkeypatch.setattr(RI, "get_config", lambda db, k: {"enabled": True, "clientIds": "c"}); assert post(client, "/auth/google", idToken="x" * 30).json()["user"]["id"] == mine
    r = enter(client, code(client, "@other1x"), "@other1x"); assert r.json()["user"]["id"] == "usr_other"      # by its @ID, with a code to the same mailbox, the other one is reached

@pytest.mark.parametrize("pw", [False, True])
def test_nor_do_they_become_it_by_their_own_id(client, pw):      # *
    """A code asked for by its @ID would go to the address it never proved; typed there, it would make the account the address's, with everything its maker put on it."""
    from app.security import hash_password
    phone_only(client)
    if pw:
        with SessionLocal() as db: db.get(M.User, "usr_byphone").password_hash = hash_password(PW); db.commit()
    a, b = post(client, "/auth/otp/request", identifier="@byphone1").json(), post(client, "/auth/otp/request", identifier="@nobody.x").json(); assert set(a) == set(b) and enter(client, a["demoCode"], "@byphone1").status_code == 400
    with SessionLocal() as db:      # and a code made before this rule
        from app.routes_identity import otp_hash
        r = M.OtpRequest(user_id="usr_byphone", identifier="@byphone1", ip="", expires_at=M.now_ms() + 300_000, channel="email", purpose="login"); db.add(r); db.flush(); r.code_hash = otp_hash(r.id, "123456"); db.commit()
    assert enter(client, "123456", "@byphone1").status_code == 400 and users()["usr_byphone"] == (True, False, True)
    mine = made(client)["user"]["id"]; assert enter(client, code(client)).json()["user"]["id"] == mine and enter(client, code(client, "9876500077"), "9876500077").json()["user"]["id"] == "usr_byphone"
def test_an_email_only_sign_up_is_finished_by_its_sign_in_code_not_by_register_verify(client):      # vibeloop3's question: the door is named, not only implied by setup
    r = register(client); assert "demoCode" in r and "email" not in r and "phone" not in r      # the sign-in code's shape, not the two sign-up codes
    assert verify(client, emailCode=r["demoCode"]).status_code == 400 and enter(client, r["demoCode"]).status_code == 200

def test_resend_is_limited_per_address_and_per_ip(client, monkeypatch):      # security sweep: a sign-up's codes can't be sent without end, also for unknown addresses
    from app.ratelimit import LIMITS
    register(client); ratelimit.limiter.reset(); n = LIMITS["otp_request"]; monkeypatch.setitem(ratelimit.NET_LIMITS, "otp_request", n)
    out = [client.post("/auth/otp/resend", json={"email": f"x{i}@example.com", "channel": "email"}, headers=ME).status_code for i in range(n + 1)]
    assert out[0] == 200 and out[-1] == 429, out      # the IP limit: different addresses, one IP (issue() counts the IP as well, so it comes sooner)
    monkeypatch.setattr(ratelimit, "TRUST_PROXY", True); ratelimit.limiter.reset(); nobody = "nobody.at.all@example.com"      # unknown: resend_wait never runs, so only the new limit can answer 429
    out = [client.post("/auth/otp/resend", json={"email": nobody, "channel": "email"}, headers={"x-forwarded-for": f"203.0.113.{i}"}).status_code for i in range(n + 2)]
    assert out[0] == 200 and out[-1] == 429, out      # one address, changing IPs: the per-address limit
    r = client.post("/auth/otp/resend", json={"email": nobody, "channel": "email"}, headers={"x-forwarded-for": "198.51.100.9"}); assert r.status_code == 429 and r.json()["detail"].startswith("Too many attempts") and r.headers.get("retry-after")


def test_closing_the_app_before_the_codes_doesnt_cost_the_id_or_the_number(client):
    """The same phone signs up again: its own unfinished sign-up holds neither. Another phone's does."""
    mail, n, h = f"half{next(N)}@example.com", "9876501234", f"half{next(N):04d}x"
    first = register(client, email=mail, phone=n, handle=h); r = verify(client, email=mail, phoneCode=first["phone"]["demoCode"]); assert r.json()["phoneVerified"] is True
    ok = lambda dev: client.get(f"/handles/check?h={h}", headers=dev).json()["available"]
    ratelimit.limiter.reset(); assert ok(ME) is True and ok(HIM) is False
    b = dict(birthDate="1995-01-01", name="N", email=mail, phone=n)
    assert post(client, "/auth/register", HIM, handle=h, **b).status_code == 409 and post(client, "/auth/register", HIM, handle=h + "2", **b).status_code == 409
    again = register(client, email=mail, phone=n, handle=h)
    assert verify(client, email=mail, emailCode=first["email"]["demoCode"]).status_code == 400      # the code of the sign-up left behind finishes nothing
    done = verify(client, email=mail, emailCode=again["email"]["demoCode"], phoneCode=again["phone"]["demoCode"]); assert done.status_code == 200 and done.json()["done"] is True, done.text
    assert ok(ME) is False and post(client, "/auth/register", handle=h, **b).status_code == 409      # finished: taken, also on the same phone
