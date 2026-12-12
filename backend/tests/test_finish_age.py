"""No unfinished sign-up is finished without a date of birth and 18, whatever the settings and whichever the door. Finished accounts aren't asked."""
import ast, pathlib
from datetime import date, datetime, timedelta, timezone
import pytest
from app import main, models as M, ratelimit, signup_proof as SP
from app.activity import IST
from app.db import SessionLocal
from tests.conftest import login
from tests.test_signup_proof import HIM, ME, PW, V, code, enter, made, post, register, second, two_step, verify

def ago(years, days=0):
    """Born so many years ago; days later than that: still younger."""
    t = datetime.now(IST).date()
    try: d = t.replace(year=t.year - years)
    except ValueError: d = date(t.year - years, 3, 1)      # 29 February
    return (d + timedelta(days=days)).isoformat()
def born(uid, value):
    with SessionLocal() as db:
        u = db.get(M.User, uid); p = {k: v for k, v in (u.profile or {}).items() if k != "birthDate"}; u.profile = p if value is None else {**p, "birthDate": value}; db.commit()
def only():
    with SessionLocal() as db: return db.query(M.User).filter_by(email=V).one().id
def state(uid):
    """What a refusal must leave as it was."""
    with SessionLocal() as db:
        u = db.get(M.User, uid)
        kv = {ns: (k.value if (k := db.get(M.KV, (ns, uid))) else None) for ns in ("totpUsed", "email_change", "recovery_cooldown", SP.GIVEN_BACK, SP.NS, SP.LATE)}
        return (u.verified, u.email_verified, u.email, u.settings, kv, u.phone, u.phone_verified, u.password_hash, u.totp_secret, u.token_version, db.query(M.AuthSession).filter_by(user_id=uid, revoked_at=None).count(),
                sorted((r.id, r.used_at, r.verified) for r in db.query(M.OtpRequest).filter_by(user_id=uid)), db.query(M.Notice).filter_by(user_id=uid).count(),
                sorted((r.id, r.used_at) for r in db.query(M.RecoveryCode).filter_by(user_id=uid)), db.query(M.SecurityEvent).filter_by(user_id=uid).count(),
                db.query(M.Audit).filter(M.Audit.action.like("auth.%") | M.Audit.action.like("account.%")).count(), sorted(p.token for p in db.query(M.PushToken).filter_by(user_id=uid)),
                sorted((t.id, t.status, len(t.history or [])) for t in db.query(M.Ticket).filter_by(target_id=uid)))
def google_on(mp):
    from app import google_signin as G, routes_integrations as RI
    mp.setattr(G, "verify", lambda t, ids: {"email": V, "sub": "123456789", "iat": 1}); mp.setattr(RI, "get_config", lambda db, k: {"enabled": True, "clientIds": "c"})

def by_code(client, mp): c = register(client)["demoCode"]; return only(), lambda: enter(client, c)
def by_code_with_a_password(client, mp): u = post(client, "/auth/signup", ME, email=V, password=PW, name="S", handle="stranger1").json()["user"]["id"]; c = code(client); return u, lambda: enter(client, c)
def by_both_codes(client, mp): r = register(client, phone="9876543210"); return only(), lambda: verify(client, emailCode=r["email"]["demoCode"], phoneCode=r["phone"]["demoCode"])
def by_google(client, mp): register(client); google_on(mp); return only(), lambda: post(client, "/auth/google", idToken="x" * 30)
def raw(client): s = post(client, "/auth/signup", email=V, password=PW, name="O", handle="owner11").json(); born(s["user"]["id"], "1995-01-01"); return s["user"]["id"], {"Authorization": "Bearer " + s["token"], **ME}
def by_second_step(client, mp):
    u, _ = raw(client); s = two_step(u); r = enter(client, code(client)); assert r.json()["mfaRequired"] is True, r.text
    return u, lambda: second(client, r.json()["mfaTicket"], s)      # the date is changed after the ticket was given
def by_recovery_code(client, mp):
    from app.routes_security import rc_hash
    u, _ = raw(client); two_step(u); c = "abcdefgh23456789"
    with SessionLocal() as db: db.add(M.RecoveryCode(user_id=u, code_hash=rc_hash(c))); db.commit()
    r = enter(client, code(client)); assert r.json()["mfaRequired"] is True, r.text
    return u, lambda: post(client, "/auth/mfa/verify", ticket=r.json()["mfaTicket"], code=c)
def change(client, h, **more):
    ratelimit.limiter.reset(); c = client.post("/me/email/change/start", headers=h, json={"newEmail": "moved@example.com"}).json()["demoCodes"]
    def go(): ratelimit.limiter.reset(); return client.post("/me/email/change/confirm", headers=h, json={"currentCode": c["current"], "newCode": c["new"], **{k: v() for k, v in more.items()}})
    return go
def by_change(client, mp): u, h = raw(client); return u, change(client, h)
def by_change_with_two_step(client, mp):
    import time
    from app.routes_security import totp_at
    u, h = raw(client); s = two_step(u); return u, change(client, h, totp=lambda: totp_at(s, int(time.time()) // 30))
DOORS = {f.__name__: f for f in (by_code, by_code_with_a_password, by_both_codes, by_google, by_second_step, by_recovery_code, by_change, by_change_with_two_step)}
BAD = {"none": lambda: None, "empty": lambda: "", "word": lambda: "x", "number": lambda: 1995, "list": lambda: ["1995-01-01"], "future": lambda: "2999-01-01", "17": lambda: ago(17), "18 tomorrow": lambda: ago(18, 1)}

@pytest.mark.parametrize("bad", BAD)
@pytest.mark.parametrize("door", DOORS)
def test_refused_and_nothing_is_changed(client, monkeypatch, door, bad):
    uid, go = DOORS[door](client, monkeypatch); born(uid, BAD[bad]()); was = state(uid); r = go()
    assert r.status_code == 403 and r.json()["detail"] == (SP.NO_DATE if bad not in ("17", "18 tomorrow") else "You need to be at least 18 to use VibeLoop. This sign-up can't be finished.")
    assert "token" not in r.json() and "mfaTicket" not in r.json() and state(uid) == was
    born(uid, ago(18)); r = go(); assert r.status_code == 200 and "token" in r.json(), r.text      # nothing was used up: the same codes
@pytest.mark.parametrize("door", DOORS)
def test_eighteen_today_is_enough(client, monkeypatch, door):
    uid, go = DOORS[door](client, monkeypatch); born(uid, ago(18)); r = go(); assert r.status_code == 200 and "token" in r.json(), r.text
    assert state(uid)[:2] == (True, True)
def test_the_first_of_two_codes_is_refused_too(client):
    """Not only at the end: nothing of somebody who may not join is proved on the way."""
    for which in ("emailCode", "phoneCode"):
        with SessionLocal() as db:
            for x in db.query(M.User).filter_by(email=V): db.query(M.OtpRequest).filter_by(user_id=x.id).delete(); db.delete(x)
            db.commit()
        r = register(client, phone="9876543210"); uid = only(); born(uid, ago(17)); was = state(uid)
        x = verify(client, **{which: r["email" if which == "emailCode" else "phone"]["demoCode"]}); assert x.status_code == 403 and state(uid) == was, which
def test_no_ticket_for_the_second_step(client):
    u, _ = raw(client); two_step(u); c = code(client); born(u, None); r = enter(client, c); assert r.status_code == 403 and "mfaTicket" not in r.json()
def by_password(client, mp): u, _ = raw(client); return u, lambda: post(client, "/auth/login", email=V, password=PW)
def by_password_and_second_step(client, mp):
    u, _ = raw(client); s = two_step(u); t = post(client, "/auth/login", email=V, password=PW).json()["mfaTicket"]; return u, lambda: second(client, t, s)
SIGN_INS = {f.__name__: f for f in (by_password, by_password_and_second_step)}
@pytest.mark.parametrize("bad", BAD)
@pytest.mark.parametrize("door", SIGN_INS)
def test_a_password_is_no_way_in_either(client, monkeypatch, door, bad):
    """It finishes nothing, but it was a sign-in. Nothing is used up: with the date it works, and the account is still unfinished."""
    uid, go = SIGN_INS[door](client, monkeypatch); born(uid, BAD[bad]()); was = state(uid); r = go()
    assert r.status_code == 403 and "token" not in r.json() and "mfaTicket" not in r.json() and state(uid) == was
    born(uid, ago(18)); r = go(); assert r.status_code == 200 and "token" in r.json() and state(uid)[0] is False, r.text
def role(uid, r):
    with SessionLocal() as db: db.get(M.User, uid).role = r; db.commit()
STAFF_AGES = {"none": lambda: None, "17": lambda: ago(17)}
@pytest.mark.parametrize("age", STAFF_AGES)
@pytest.mark.parametrize("door", SIGN_INS)
@pytest.mark.parametrize("r,status", [("owner", 200), ("support", 200), ("creator", 403)])
def test_staff_are_not_locked_out_and_stay_unfinished(client, monkeypatch, r, status, door, age):      # O1
    """The role counts at the moment of the sign-in: when it is taken away, the rule is back."""
    uid, go = SIGN_INS[door](client, monkeypatch); role(uid, r); born(uid, STAFF_AGES[age]()); x = go()
    assert x.status_code == status and ("token" in x.json()) is (status == 200) and state(uid)[:2] == (False, False), x.text
    if r != "creator": role(uid, "creator"); assert post(client, "/auth/login", email=V, password=PW).status_code == 403
@pytest.mark.parametrize("r", ["owner", "support"])
def test_a_role_lost_between_the_password_and_the_second_step(client, r):
    u, _ = raw(client); s = two_step(u); role(u, r); born(u, None); t = post(client, "/auth/login", email=V, password=PW).json()["mfaTicket"]; role(u, "creator"); was = state(u)
    x = second(client, t, s); assert x.status_code == 403 and "token" not in x.json() and state(u) == was
@pytest.mark.parametrize("r", ["owner", "support"])
def test_staff_still_need_the_second_step_and_not_to_be_suspended(client, r):
    u, _ = raw(client); s = two_step(u); role(u, r); born(u, None); x = post(client, "/auth/login", email=V, password=PW).json(); assert x["mfaRequired"] is True and "token" not in x
    assert post(client, "/auth/mfa/verify", ticket=x["mfaTicket"], code="abcdef").status_code == 400
    with SessionLocal() as db: db.get(M.User, u).suspended = True; db.commit()
    assert post(client, "/auth/login", email=V, password=PW).status_code == 403 and second(client, x["mfaTicket"], s).status_code == 401
@pytest.mark.parametrize("r", ["owner", "support"])
@pytest.mark.parametrize("door", DOORS)
def test_a_role_finishes_nobodys_sign_up(client, monkeypatch, door, r):
    uid, go = DOORS[door](client, monkeypatch); role(uid, r); born(uid, None); was = state(uid); x = go(); assert x.status_code == 403 and "token" not in x.json() and state(uid) == was
def test_nor_does_it_by_a_recovery(client):
    u, _ = raw(client)
    from tests.test_staff_recover import ticket
    from app.perms import STAFF_ROLES
    with SessionLocal() as db: boss = db.query(M.User).filter_by(role="owner").first(); mail = boss.email if boss else None
    assert mail, "the seed has an owner"
    role(u, "support"); born(u, None); ratelimit.limiter.reset(); h = login(client, mail); t = ticket(client, u); was = state(u); ratelimit.limiter.reset()
    x = client.post(f"/admin/users/{u}/recover", headers=h, json={"newEmail": "moved@example.com", "ticketId": t, "note": "verified by video call with ID"})
    assert "support" in STAFF_ROLES and x.status_code == 403 and x.json()["detail"] == SP.NO_DATE and state(u) == was
def test_no_ticket_for_a_password_either(client):
    u, _ = raw(client); two_step(u); born(u, None); r = post(client, "/auth/login", email=V, password=PW); assert r.status_code == 403 and "mfaTicket" not in r.json()
def test_a_wrong_password_says_nothing_about_the_age(client):
    u, _ = raw(client); born(u, ago(17)); r = post(client, "/auth/login", email=V, password="Wrong1pass"); assert r.status_code == 401 and "18" not in r.text
def test_a_finished_one_signs_in_with_its_password_as_before(client):
    from app import seed
    born("usr_riya", "2012-01-01"); assert post(client, "/auth/login", email="riya@vibeloop.app", password=seed.DEMO_PASSWORD).status_code == 200
def test_the_raw_route_stores_its_date_and_the_code_finishes_it(client):
    """V9 landed: /auth/signup asks a date (18+) and stores it, so its own sign-in code finishes the account. Without a date it is refused (400) and nothing is made."""
    assert post(client, "/auth/signup", email="nodate@example.com", password=PW, name="O", handle="owner12", birthDate=None).status_code == 400
    with SessionLocal() as db: assert not db.query(M.User).filter_by(email="nodate@example.com").count()
    u = post(client, "/auth/signup", email=V, password=PW, name="O", handle="owner11").json()["user"]["id"]
    with SessionLocal() as db: assert (db.get(M.User, u).profile or {}).get("birthDate") == "1995-01-01"
    r = enter(client, code(client)); assert r.status_code == 200 and r.json()["user"]["id"] == u, r.text

def recovery(client, uid):
    from tests.test_staff_recover import recover, ticket
    ratelimit.limiter.reset(); a = login(client, "admin@vibeloop.app"); t = ticket(client, uid); return lambda: recover(client, a, uid, "moved@example.com", t)
@pytest.mark.parametrize("bad", BAD)
def test_a_recovery_by_staff_doesnt_finish_it_either(client, bad):
    """Refused: the ticket stays open, and whoever is signed in stays signed in."""
    u, h = raw(client); go = recovery(client, u); born(u, BAD[bad]()); was = state(u); r = go()
    assert r.status_code == 403 and r.json()["detail"] in (SP.NO_DATE, "You need to be at least 18 to use VibeLoop. This sign-up can't be finished.") and state(u) == was and was[-1][0][1] == "open"
def test_a_recovery_of_an_adult_goes_on(client): u, _ = raw(client); go = recovery(client, u); born(u, ago(18)); assert go().status_code == 200 and state(u)[:3] == (True, False, "moved@example.com")
@pytest.mark.parametrize("value", [None, "2012-01-01"])
@pytest.mark.parametrize("by", ["change", "recovery"])
def test_a_finished_one_moves_and_is_recovered_without_being_asked(client, by, value):
    s = made(client); u = s["user"]["id"]; born(u, value); r = (recovery(client, u) if by == "recovery" else change(client, {"Authorization": "Bearer " + s["token"], **ME}))()
    assert r.status_code == 200 and state(u)[2] == "moved@example.com", r.text
@pytest.mark.parametrize("value,want", [("x", 18), (None, 18), ([], 18), (10, 18), (21, 21), ("21", 21), (float("inf"), 18)])
def test_a_setting_that_is_no_number_changes_nothing(monkeypatch, value, want):
    from app import user_app
    monkeypatch.setattr(user_app, "setting", lambda db, p: value); assert SP.least_age(None) == want
def test_the_day_is_indias(monkeypatch):
    """19:00 UTC is already the next day in India."""
    from app import routes_trust as RT
    class At(datetime):
        @classmethod
        def now(cls, tz=None): return datetime(2026, 11, 29, 19, 0, tzinfo=timezone.utc).astimezone(tz)
    monkeypatch.setattr(RT, "datetime", At); assert RT.age_of("2008-11-30") == 18 and RT.age_of("2008-12-01") == 17 and RT.age_of("2026-12-01") is None

def test_a_wrong_code_says_nothing_about_the_age(client):
    r = register(client, phone="9876543210"); born(only(), ago(17)); c = f"{(int(r['email']['demoCode']) + 1) % 10**6:06d}"
    x = verify(client, emailCode=c); assert x.status_code == 400 and "18" not in x.text and "birth" not in x.text
@pytest.mark.parametrize("safety", [{"ageGate": False}, {"ageGate": False, "minAge": 18}])
def test_no_setting_makes_it_less(client, admin, safety):
    from tests.test_user_app import put
    c = register(client)["demoCode"]; born(only(), ago(17)); ratelimit.limiter.reset(); assert put(client, login(client, "admin@vibeloop.app"), "base", {"safety": safety}).status_code == 200
    assert enter(client, c).status_code == 403
def test_a_setting_can_make_it_more(client, admin):
    from tests.test_user_app import put
    c = register(client)["demoCode"]; born(only(), ago(20)); ratelimit.limiter.reset(); assert put(client, login(client, "admin@vibeloop.app"), "base", {"safety": {"minAge": 21}}).status_code == 200
    r = enter(client, c); assert r.status_code == 403 and "at least 21" in r.json()["detail"]
@pytest.mark.parametrize("value", [None, "2012-01-01"])
def test_a_finished_account_is_not_asked(client, monkeypatch, value):
    c = register(client)["demoCode"]; assert enter(client, c).status_code == 200; uid = only(); born(uid, value)
    assert enter(client, code(client)).status_code == 200; google_on(monkeypatch); assert post(client, "/auth/google", idToken="x" * 30).status_code == 200
def test_whoever_is_refused_can_start_again_with_a_date(client, monkeypatch):
    """Also by Google, with the old one standing first by age."""
    register(client); old = only(); born(old, None); google_on(monkeypatch); assert post(client, "/auth/google", idToken="x" * 30).status_code == 403
    register(client); r = post(client, "/auth/google", idToken="x" * 30); assert r.status_code == 200 and r.json()["user"]["id"] != old
    with SessionLocal() as db: assert db.get(M.User, old).verified is False
def ages(*uids):
    """Which is older: in this order, whatever the clock said."""
    with SessionLocal() as db:
        for n, u in enumerate(uids, 1): db.get(M.User, u).created_at = n
        db.commit()
def two(client, first, then):
    register(client, first); a = only(); register(client, then)
    with SessionLocal() as db: b = db.query(M.User).filter(M.User.email == V, M.User.id != a).one().id
    ages(a, b); return a, b
@pytest.mark.parametrize("dev", [ME, {"x-device-id": "a-third-phone"}, {}], ids=["same phone", "another", "no id"])
def test_a_strangers_date_doesnt_bring_its_sign_up_forward(client, monkeypatch, dev):      # A3
    own, strange = two(client, ME, HIM); born(own, None); google_on(monkeypatch); was = state(own), state(strange)
    r = post(client, "/auth/google", dev, idToken="x" * 30); assert r.status_code == (403 if dev is ME else 404) and (state(own), state(strange)) == was
def test_an_older_strangers_isnt_chosen(client, monkeypatch):
    strange, own = two(client, HIM, ME); google_on(monkeypatch)
    assert post(client, "/auth/google", idToken="x" * 30).json()["user"]["id"] == own and state(strange)[0] is False

def test_nothing_else_finishes_an_account():
    """Text: everybody under app/ who writes X.verified (anything but False) is named here, and the three that finish a person ask the age before. Not seen: setattr, bulk updates."""
    writes = set(); asks = {("signup_proof.py", "done"), ("routes_recovery.py", "change_confirm"), ("routes_recovery.py", "staff_recover")}
    other = {("signup_proof.py", "use"), ("auth_otp.py", "check"), ("routes_device_login.py", "decide"), ("device_qr_pair.py", "decide"), ("auth_otp.py", "phone_first_verify")}      # a code's row (QR sign-in: the OtpRequest row of an existing account, never a new one)
    for p in pathlib.Path(main.__file__).parent.rglob("*.py"):
        for fn in ast.walk(ast.parse(p.read_text())):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)): continue
            for n in ast.walk(fn):
                if not isinstance(n, (ast.Assign, ast.AugAssign, ast.AnnAssign)) or (isinstance(n.value, ast.Constant) and n.value.value is False): continue
                hit = [t for x in (n.targets if isinstance(n, ast.Assign) else [n.target]) for t in ast.walk(x) if isinstance(t, ast.Attribute) and t.attr == "verified" and isinstance(t.ctx, ast.Store)]
                if not hit: continue
                writes.add((p.name, fn.name))
                if (p.name, fn.name) in asks:
                    assert any(isinstance(c, ast.Call) and getattr(c.func, "attr", getattr(c.func, "id", "")) == "of_age" and c.lineno < n.lineno for c in ast.walk(fn)), (p.name, fn.name)
    assert writes - {("brands.py", "_apply")} == asks | other, writes
