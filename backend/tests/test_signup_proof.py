"""An address typed into a sign-up proves nothing. The cases marked * fail on f57ddeb4."""
import itertools
import pytest
from app import main, models as M, ratelimit, seed, signup_proof as SP
from app.db import SessionLocal
from app.security import verify_password

V, PW = "victim@example.com", "Strong1pass"
ME, HIM = {"x-device-id": "phone-of-the-owner"}, {"x-device-id": "phone-of-a-stranger"}
N = itertools.count()
def post(client, path, dev=ME, **b): ratelimit.limiter.reset(); return client.post(path, json=b, headers=dev)
def register(client, dev=ME, email=V, phone=None, handle=None):
    r = post(client, "/auth/register", dev, birthDate="1995-01-01", handle=handle or f"p{next(N):04d}x", name="N", email=email, **({"phone": phone} if phone else {})); assert r.status_code == 200, r.text; return r.json()
def code(client, ident=V, dev=ME): r = post(client, "/auth/otp/request", dev, identifier=ident); assert r.status_code == 200, r.text; return r.json()["demoCode"]
def enter(client, c, ident=V, dev=ME): return post(client, "/auth/otp/verify", dev, identifier=ident, code=c)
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
    s = post(client, "/auth/signup", HIM, email=V, password=PW, name="S", handle="stranger1").json(); hh = {"Authorization": "Bearer " + s["token"]}; assert client.get("/me", headers=hh).status_code == 200
    assert client.post("/push/token", headers=hh, json={"token": "ExponentPushToken[strange]", "platform": "ios"}).status_code == 200
    with SessionLocal() as db: u = db.get(M.User, s["user"]["id"]); u.totp_secret = "x"; u.phone = "+919876500099"; db.add(M.RecoveryCode(user_id=u.id, code_hash="y")); db.commit()
    r = enter(client, code(client)); assert r.status_code == 200 and "token" in r.json() and r.json()["user"]["id"] == s["user"]["id"]
    assert client.get("/me", headers=hh).status_code == 401 and post(client, "/auth/login", HIM, email=V, password=PW).status_code == 401 and post(client, "/auth/refresh", HIM, refreshToken=s["refreshToken"]).status_code == 401
    with SessionLocal() as db:
        u = db.get(M.User, s["user"]["id"]); assert (u.password_hash, u.totp_secret, u.phone, u.verified, u.email_verified) == ("!otp-only", None, None, True, True) and db.query(M.RecoveryCode).filter_by(user_id=u.id).count() == 0
        assert db.get(M.PushToken, "ExponentPushToken[strange]") is None and db.query(M.Notice).filter_by(user_id=u.id, title="Your email is confirmed").count() == 1
def test_it_happens_once(client):
    s = post(client, "/auth/signup", email=V, password=PW, name="S", handle="owner11").json(); enter(client, code(client))
    from app.security import hash_password
    with SessionLocal() as db: db.get(M.User, s["user"]["id"]).password_hash = hash_password(PW); db.commit()
    assert enter(client, code(client)).status_code == 200 and post(client, "/auth/login", email=V, password=PW).status_code == 200
def test_nobody_who_was_proved_before_loses_anything(client):
    """The seeded, staff and every finished account: their passwords stay, also when they use a code for the first time."""
    for e in ("riya@vibeloop.app", "admin@vibeloop.app"):
        r = enter(client, code(client, e), e); assert r.status_code == 200
        with SessionLocal() as db: assert all(verify_password(seed.DEMO_PASSWORD, u.password_hash) for u in db.query(M.User).filter_by(email=e) if not u.password_hash.startswith("!"))
        assert post(client, "/auth/login", email=e, password=seed.DEMO_PASSWORD).status_code == 200
def test_staff_are_never_changed_by_it(client):
    s = post(client, "/auth/signup", email=V, password=PW, name="S", handle="staffer1").json()
    with SessionLocal() as db: db.get(M.User, s["user"]["id"]).role = "support"; db.commit()
    enter(client, code(client))
    with SessionLocal() as db: assert verify_password(PW, db.get(M.User, s["user"]["id"]).password_hash)
def test_google_proves_the_address_too(client, monkeypatch):      # *
    from app import google_signin as G, routes_integrations as RI
    monkeypatch.setattr(G, "verify", lambda t, ids: {"email": V, "sub": "123456789", "iat": 1}); monkeypatch.setattr(RI, "get_config", lambda db, k: {"enabled": True, "clientIds": "c"})
    go = lambda: post(client, "/auth/google", idToken="x" * 30); register(client, HIM, phone="9876543211"); assert go().status_code == 404      # not finished this way
    s = post(client, "/auth/signup", HIM, email=V, password=PW, name="S", handle="stranger1").json(); r = go(); assert r.status_code == 200 and r.json()["user"]["id"] == s["user"]["id"] and post(client, "/auth/login", HIM, email=V, password=PW).status_code == 401
    with SessionLocal() as db: db.get(M.User, s["user"]["id"]).verified = False; db.get(M.User, s["user"]["id"]).email_verified = False; db.commit()
    mine = made(client); assert go().json()["user"]["id"] == mine["user"]["id"]      # a finished one first

# (b) locked out by a stranger's phone
def test_a_strangers_phone_doesnt_lock_the_owner_out(client):      # *
    mine = made(client); register(client, HIM, phone="9876543211"); r = enter(client, code(client)); assert r.status_code == 200 and r.json()["user"]["id"] == mine["user"]["id"]
def test_wrong_guesses_count_for_the_address_not_per_account(client):
    made(client); mail = register(client, ME)["demoCode"]; c = code(client); bad = next(f"{i:06d}" for i in range(9) if f"{i:06d}" not in (mail, c))
    assert [enter(client, bad).status_code for _ in range(5)] == [400] * 4 + [429] and enter(client, c).status_code == 429 and enter(client, mail).status_code == 429
    assert enter(client, code(client)).status_code == 200      # a new code is a new start, the old one stays shut
def test_many_unfinished_ones_dont_multiply_a_guess(client):
    made(client); codes = [register(client, ME)["demoCode"] for _ in range(3)]; c = code(client)
    assert len({*codes, c}) < 4 or [enter(client, x).status_code for x in codes[:2]] == [400, 400]      # only the newest sign-up is asked, beside the finished account
    assert enter(client, c).status_code == 200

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
        e = f"old{next(N)}@example.com"; h = "oldapp1" if ident else None; r = register(client, {}, e, handle=h); x = enter(client, r["demoCode"], ident or e, {}); assert x.status_code == 200 and users(e) == {x.json()["user"]["id"]: (True, True, False)}
        r = register(client, {}, e); y = enter(client, r["demoCode"], e, {}); assert y.status_code == 200 and y.json()["user"]["id"] != x.json()["user"]["id"] and all(v for v, *_ in users(e).values())
def test_a_sign_up_begun_before_this_rule_can_be_finished(client):
    r = register(client, HIM)
    with SessionLocal() as db: [db.delete(k) for k in db.query(M.KV).filter_by(ns=SP.NS)]; db.commit()
    assert enter(client, r["demoCode"]).status_code == 200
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
