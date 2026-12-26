"""Owner, 12 Dec: the mobile number and its SMS code first, then the details, the @ID last. One door for sign-in and sign-up; the e-mail step is an admin switch
(access.emailRequiredAtSignup, ON = as before); @ID suggestions, a random 5-character @ID, and an @ID change any time (limits.handleChangeCooldownDays, 0)."""
import pytest
from app import auth_otp as AO
from app.db import SessionLocal
from app import models as M
from tests.test_hardcoded_a1_b8 import cfg
from app.cache import cache

SENT = []
DEV = {"x-device-id": "phone-one"}


@pytest.fixture(autouse=True)
def _capture(monkeypatch):
    SENT.clear()
    from app.feature_center import BASE
    monkeypatch.setitem(BASE["features"], "phoneFirstSignup", True); cache.clear()
    monkeypatch.setattr(AO, "deliver", lambda db, channel, target, name, code, **k: SENT.append((channel, target, code)))
    yield


def prove(client, phone="98111 22334", headers=DEV):
    r = client.post("/auth/phone/start", json={"phone": phone}, headers=headers); assert r.status_code == 200, r.text
    code = SENT[-1][2]; assert SENT[-1][:2] == ("sms", AO.normalize_phone(phone))
    v = client.post("/auth/phone/verify", json={"phone": phone, "code": code}, headers=headers); assert v.status_code == 200, v.text
    return v.json()


def test_new_number_is_proved_then_details_then_email_code(client):
    v = prove(client); assert v["signup"] is True and v["emailRequired"] is True and v["phoneProof"]
    n = len(SENT)
    r = client.post("/auth/register", headers=DEV, json={"handle": "tara.new", "name": "Tara", "email": "tara.new@example.com", "phone": "98111 22334", "birthDate": "1998-04-12", "phoneProof": v["phoneProof"]})
    assert r.status_code == 200, r.text
    j = r.json(); assert j["channel"] == "email" and j["phoneVerified"] is True and "phone" not in j
    assert [s[0] for s in SENT[n:]] == ["email"]      # no second SMS
    f = client.post("/auth/register/verify", headers=DEV, json={"email": "tara.new@example.com", "emailCode": SENT[-1][2], "ticket": j["signupTicket"]})
    assert f.status_code == 200, f.text
    assert f.json()["done"] is True and f.json()["user"]["handle"] == "@tara.new"


def test_proof_is_once_for_its_number_and_its_phone(client):
    v = prove(client)
    body = {"handle": "tara.two", "name": "Tara", "email": "tara.two@example.com", "phone": "98111 22334", "birthDate": "1998-04-12", "phoneProof": v["phoneProof"]}
    assert client.post("/auth/register", headers={"x-device-id": "another"}, json=body).status_code == 400      # another phone
    assert client.post("/auth/register", headers=DEV, json={**body, "phone": "98111 22335"}).status_code == 400   # another number
    assert client.post("/auth/register", headers=DEV, json={**body, "handle": "ab"}).status_code == 400          # a bad @ID leaves the proof
    assert client.post("/auth/register", headers=DEV, json=body).status_code == 200
    assert client.post("/auth/register", headers=DEV, json={**body, "handle": "tara.three", "email": "t3@example.com"}).status_code == 400   # used up


def test_wrong_code_gives_no_proof(client):
    client.post("/auth/phone/start", json={"phone": "98111 22334"}, headers=DEV)
    wrong = "000000" if SENT[-1][2] != "000000" else "111111"
    r = client.post("/auth/phone/verify", json={"phone": "98111 22334", "code": wrong}, headers=DEV)
    assert r.status_code == 400 and "phoneProof" not in r.text


def test_email_is_required_unless_admin_switches_it_off(client, admin):
    v = prove(client)
    body = {"handle": "numonly", "name": "Num", "phone": "98111 22334", "birthDate": "1998-04-12", "phoneProof": v["phoneProof"]}
    assert client.post("/auth/register", headers=DEV, json=body).status_code == 400      # ON (default): as before
    cfg(client, admin, {"access": {"emailRequiredAtSignup": False}}); cache.clear()
    assert client.post("/auth/register", headers=DEV, json={k: v2 for k, v2 in body.items() if k != "phoneProof"}).status_code == 400   # never without a proved number
    r = client.post("/auth/register", headers=DEV, json=body); assert r.status_code == 200, r.text
    j = r.json(); assert j["done"] is True and j["addEmail"] is True and j["user"]["handle"] == "@numonly"
    with SessionLocal() as db:
        u = db.query(M.User).filter(M.User.handle == "@numonly").one()
        assert u.verified and u.phone_verified and not u.email_verified and AO.is_nomail(u.email)
    # the same number now signs in through the same door
    n = len(SENT); client.post("/auth/phone/start", json={"phone": "98111 22334"}, headers=DEV); assert len(SENT) == n + 1
    s = client.post("/auth/phone/verify", json={"phone": "98111 22334", "code": SENT[-1][2]}, headers=DEV)
    assert s.status_code == 200 and s.json().get("user", {}).get("handle") == "@numonly" and "phoneProof" not in s.json()
    # later: it adds an address, proved by a code to the phone and one to the address (own_email)
    tok = {"Authorization": f"Bearer {s.json()['token']}", **DEV}
    c = client.get("/me/contact", headers=tok).json(); assert c["noEmail"] is True and c["email"] == ""
    # the day-after reminder: not on the first day, not while its switch is off, and gone once an address is there
    assert "remindEmail" not in c
    with SessionLocal() as db:
        u = db.query(M.User).filter(M.User.handle == "@numonly").one(); u.created_at -= AO.REMIND_AFTER_MS + 1; db.commit()
    assert "remindEmail" not in client.get("/me/contact", headers=tok).json()
    from app.feature_center import BASE
    BASE["features"]["addEmailReminder"] = True; cache.clear()
    try: assert client.get("/me/contact", headers=tok).json().get("remindEmail") is True
    finally: BASE["features"]["addEmailReminder"] = False; cache.clear()
    assert client.post("/me/email/own/start", headers=tok, json={}).status_code == 400
    st = client.post("/me/email/own/start", headers=tok, json={"email": "Num.Only@example.com"}); assert st.status_code == 200, st.text
    d = st.json()["demoCodes"]
    ok = client.post("/me/email/own/confirm", headers=tok, json={"phoneCode": d["phone"], "emailCode": d["email"]}); assert ok.status_code == 200, ok.text
    with SessionLocal() as db:
        u = db.query(M.User).filter(M.User.handle == "@numonly").one(); assert u.email == "num.only@example.com" and u.email_verified
    BASE["features"]["addEmailReminder"] = True; cache.clear()
    try: assert "remindEmail" not in client.get("/me/contact", headers=tok).json()
    finally: BASE["features"]["addEmailReminder"] = False; cache.clear()
    cfg(client, admin, {"access": {"emailRequiredAtSignup": True}}); cache.clear()


def test_a_made_up_no_mail_address_is_refused(client):
    r = client.post("/auth/register", json={"handle": "sneaky", "name": "S", "email": "x@" + AO.NOMAIL, "birthDate": "1998-04-12"})
    assert r.status_code == 400


def test_under_age_is_refused_as_before(client):
    v = prove(client, "98111 22399")
    r = client.post("/auth/register", headers=DEV, json={"handle": "kid.one", "name": "Kid", "email": "kid@example.com", "phone": "98111 22399", "birthDate": "2015-04-12", "phoneProof": v["phoneProof"]})
    assert r.status_code in (400, 403), r.text


def test_taken_id_gets_three_free_suggestions_and_random_is_five(client, riya):
    mine = client.get("/me", headers=riya).json()["handle"]
    r = client.get(f"/handles/check?h={mine}").json()
    assert r["available"] is False and len(r["suggestions"]) == 3 and len(set(r["suggestions"])) == 3
    for s in r["suggestions"]: assert client.get(f"/handles/check?h={s[1:]}").json()["available"] is True
    assert "suggestions" not in client.get("/handles/check?h=free.name_77").json()
    h = client.get("/handles/random").json()["handle"]
    assert len(h) == 6 and h[0] == "@" and h[1:].isalnum() and client.get(f"/handles/check?h={h[1:]}").json()["available"] is True


def test_id_changes_any_time_and_the_admin_can_set_a_wait(client, riya, admin):
    old = client.get("/me", headers=riya).json()["handle"]
    assert client.post("/me/handle", headers=riya, json={"handle": "riya.first"}).status_code == 200
    r = client.post("/me/handle", headers=riya, json={"handle": "riya.second"}); assert r.status_code == 200, r.text      # at once: no wait by default
    assert r.json()["nextHandleChangeAt"] is None
    assert client.get(f"/handles/check?h={old[1:]}").json()["available"] is False      # the old one stays reserved
    from tests.test_v6 import u as user
    other = user(client, "u1")
    assert client.get(f"/users/lookup?handle={old[1:]}", headers=other).json()["handle"] == "@riya.second"      # the old @ID still finds the person
    r2 = client.get(f"/_site/{old}", follow_redirects=False); assert r2.status_code == 302 and r2.headers["location"].endswith("/@riya.second")   # and the old link leads to the new one
    cfg(client, admin, {"limits": {"handleChangeCooldownDays": 7}}); cache.clear()
    assert client.post("/me/handle", headers=riya, json={"handle": "riya.third"}).status_code == 429
    assert client.get("/me/profile", headers=riya).json()["nextHandleChangeAt"] is not None
    cfg(client, admin, {"limits": {"handleChangeCooldownDays": 0}}); cache.clear()
    assert client.post("/me/handle", headers=riya, json={"handle": old[1:]}).status_code == 200      # back to one's own old @ID


def test_the_switch_is_off_by_default(client, monkeypatch):
    from app.feature_center import BASE, META
    monkeypatch.setitem(BASE["features"], "phoneFirstSignup", False); cache.clear()
    assert META["phoneFirstSignup"][1] == "vibeloop2"
    assert client.post("/auth/phone/start", json={"phone": "98111 22334"}).status_code == 404
    assert client.post("/auth/phone/verify", json={"phone": "98111 22334", "code": "123456"}).status_code == 404


def test_the_demo_code_shown_for_a_new_number_is_the_one_that_verifies(client, monkeypatch):
    monkeypatch.setattr(AO, "DEMO_OTP", True, raising=False)
    import app.config as C; monkeypatch.setattr(C, "DEMO_OTP", True)
    r = client.post("/auth/phone/start", json={"phone": "98111 77665"}, headers=DEV); assert r.status_code == 200, r.text
    assert r.json().get("demoCode") == SENT[-1][2]
    v = client.post("/auth/phone/verify", json={"phone": "98111 77665", "code": r.json()["demoCode"]}, headers=DEV)
    assert v.status_code == 200 and v.json().get("phoneProof"), v.text


def test_a_number_only_account_shows_no_address_and_changes_none(client, admin):
    cfg(client, admin, {"access": {"emailRequiredAtSignup": False}}); cache.clear()
    try:
        v = prove(client, "98111 55443")
        r = client.post("/auth/register", headers=DEV, json={"handle": "nomailx", "name": "No Mail", "phone": "98111 55443", "birthDate": "1998-04-12", "phoneProof": v["phoneProof"]})
        assert r.status_code == 200, r.text
        tok = {"Authorization": f"Bearer {r.json()['token']}", **DEV}
        me = client.get("/me", headers=tok).json(); assert "vibeloop.invalid" not in str(me) and (me.get("email") or me.get("user", {}).get("email") or "") == ""
        assert "vibeloop.invalid" not in client.get("/me/accounts", headers=tok).text
        c = client.post("/me/email/change/start", headers=tok, json={"newEmail": "x@example.com"}); assert c.status_code == 400 and "no email" in c.text
        # staff: the users list, the user page and a search for the marker never show the placeholder
        uid = r.json()["user"]["id"]
        for path in ("/admin/users?q=nomailx", f"/admin/users/{uid}", "/admin/users?q=vibeloop.invalid"):
            a = client.get(path, headers=admin); assert a.status_code == 200 and "vibeloop.invalid" not in a.text, path
        # a lawful request for the address on file gets none
        from app import lawful_requests as LR, v2common as V
        assert V.real_email("ab12@phone.vibeloop.invalid") == "" and V.mask_email("ab12@phone.vibeloop.invalid") == "" and V.real_email("a@b.co") == "a@b.co"
        assert 'real_email(u.email)' in open(LR.__file__).read()
        # by its @ID nothing is mailed and nothing verifiable is made: it signs in with its number
        n = len(SENT); assert client.post("/auth/otp/request", json={"identifier": "@nomailx"}, headers=DEV).status_code == 200; assert len(SENT) == n
        # nobody can take the placeholder as an address
        assert client.post("/auth/register", headers=DEV, json={"handle": "taker", "name": "T", "email": "a@phone.vibeloop.invalid", "phone": "98111 00001", "birthDate": "1998-04-12"}).status_code == 400
    finally: cfg(client, admin, {"access": {"emailRequiredAtSignup": True}}); cache.clear()


def test_no_sender_ever_mails_an_invalid_domain():
    from app.providers import smtp, msg91
    cfg = {"host": "127.0.0.1", "port": 1, "from": "a@b.co", "authKey": "k", "emailSender": "s", "emailTemplate": "t"}
    to = "ab12cd@phone.vibeloop.invalid"
    assert smtp.send_note(cfg, to=to, subject="s", body="b") == {"ok": False, "message": "no address"}
    assert smtp.send_email_otp(cfg, to=to, name="N", code="123456") == {"ok": False, "message": "no address"}
    assert msg91.send_email_otp(cfg, to=to, name="N", code="123456") == {"ok": False, "message": "no address"}


def test_wrong_tries_are_capped_across_new_codes_for_a_number(client, monkeypatch):
    monkeypatch.setattr(AO, "_pre_wait", lambda db, phone: 0)
    phone = "98111 31313"
    for _ in range(3):
        assert client.post("/auth/phone/start", json={"phone": phone}, headers=DEV).status_code == 200
        real = SENT[-1][2]; wrong = "000000" if real != "000000" else "111111"
        for _ in range(4): client.post("/auth/phone/verify", json={"phone": phone, "code": wrong}, headers=DEV)
    assert client.post("/auth/phone/start", json={"phone": phone}, headers=DEV).status_code == 200
    r = client.post("/auth/phone/verify", json={"phone": phone, "code": SENT[-1][2]}, headers=DEV)
    assert r.status_code == 429 and "phoneProof" not in r.text      # even the right code: ten wrong in the hour


def test_a_long_unused_number_only_account_is_not_opened_from_a_new_phone(client, admin):
    cfg(client, admin, {"access": {"emailRequiredAtSignup": False}}); cache.clear()
    try:
        phone = "98111 42424"; v = prove(client, phone)
        r = client.post("/auth/register", headers=DEV, json={"handle": "oldowner", "name": "Old", "phone": phone, "birthDate": "1998-04-12", "phoneProof": v["phoneProof"]}); assert r.status_code == 200, r.text
        NEW = {"x-device-id": "another-phone"}
        # used lately: the number signs in to its account, from any phone
        client.post("/auth/phone/start", json={"phone": phone}, headers=NEW); s = client.post("/auth/phone/verify", json={"phone": phone, "code": SENT[-1][2]}, headers=NEW)
        assert s.status_code == 200 and s.json().get("user", {}).get("handle") == "@oldowner"
        with SessionLocal() as db:      # a year unused
            u = db.query(M.User).filter(M.User.handle == "@oldowner").one(); u.created_at -= 400 * 86_400_000; u.last_seen_at = u.created_at
            for x in db.query(M.AuthSession).filter(M.AuthSession.user_id == u.id): x.last_seen = u.created_at
            db.query(M.OtpRequest).filter(M.OtpRequest.identifier == AO.normalize_phone(phone)).delete(); db.commit(); uid = u.id
        # the phone it was made on still opens it
        client.post("/auth/phone/start", json={"phone": phone}, headers=DEV); s = client.post("/auth/phone/verify", json={"phone": phone, "code": SENT[-1][2]}, headers=DEV)
        assert s.status_code == 200 and s.json().get("user", {}).get("handle") == "@oldowner"
        with SessionLocal() as db:
            for x in db.query(M.AuthSession).filter(M.AuthSession.user_id == uid): x.last_seen = 1
            u = db.get(M.User, uid); u.last_seen_at = u.created_at; db.query(M.OtpRequest).filter(M.OtpRequest.identifier == AO.normalize_phone(phone)).delete(); db.commit()
        # a phone it was never on: the new-number way, and the old account lets the number go when the new one is made
        THIRD = {"x-device-id": "recycled-sim-phone"}
        client.post("/auth/phone/start", json={"phone": phone}, headers=THIRD); s = client.post("/auth/phone/verify", json={"phone": phone, "code": SENT[-1][2]}, headers=THIRD)
        assert s.status_code == 200 and s.json().get("signup") is True and "user" not in s.json()
        n = client.post("/auth/register", headers=THIRD, json={"handle": "newholder", "name": "New", "phone": phone, "birthDate": "1998-04-12", "phoneProof": s.json()["phoneProof"]}); assert n.status_code == 200, n.text
        assert n.json().get("olderAccount") is True      # told once: support can bring the older account back
        with SessionLocal() as db:
            old = db.get(M.User, uid); assert old is not None and old.phone is None and not old.phone_verified
            assert db.query(M.User).filter(M.User.handle == "@newholder").one().phone_verified
        # an old account with money in it is never let go of: whoever proves the number is sent to support
        import inspect
        src = inspect.getsource(AO.phone_first_verify); assert "holds_money(db, acct)" in src and "OLDER_MONEY" in src
        with SessionLocal() as db: assert AO.holds_money(db, db.query(M.User).filter(M.User.handle == "@newholder").one()) is False
        # 0 days = never
        cfg(client, admin, {"limits": {"phoneOnlyIdleDays": 0}}); cache.clear()
        with SessionLocal() as db: assert AO.idle_number(db, db.query(M.User).filter(M.User.handle == "@newholder").one(), None) is False
    finally: cfg(client, admin, {"access": {"emailRequiredAtSignup": True}, "limits": {"phoneOnlyIdleDays": 180}}); cache.clear()


def test_staff_recovery_and_change_refuse_the_placeholder():
    import inspect
    from app import routes_recovery as RR
    assert 'new.endswith(".invalid")' in inspect.getsource(RR) and "is_nomail(new)" in inspect.getsource(RR.change_start)


def test_an_idle_number_whose_old_account_holds_money_goes_to_support(client, admin, monkeypatch):
    cfg(client, admin, {"access": {"emailRequiredAtSignup": False}}); cache.clear()
    try:
        phone = "98111 53535"; v = prove(client, phone)
        r = client.post("/auth/register", headers=DEV, json={"handle": "richold", "name": "Rich", "phone": phone, "birthDate": "1998-04-12", "phoneProof": v["phoneProof"]}); assert r.status_code == 200, r.text
        with SessionLocal() as db:
            u = db.query(M.User).filter(M.User.handle == "@richold").one(); u.created_at -= 400 * 86_400_000; u.last_seen_at = u.created_at
            for x in db.query(M.AuthSession).filter(M.AuthSession.user_id == u.id): x.last_seen = 1
            db.query(M.OtpRequest).filter(M.OtpRequest.identifier == AO.normalize_phone(phone)).delete(); db.commit()
        monkeypatch.setattr(AO, "holds_money", lambda db, u: True)
        NEW = {"x-device-id": "someone-elses-phone"}
        assert client.post("/auth/phone/start", json={"phone": phone}, headers=NEW).status_code == 200
        s = client.post("/auth/phone/verify", json={"phone": phone, "code": SENT[-1][2]}, headers=NEW)
        assert s.status_code == 409 and "support" in s.text.lower() and "phoneProof" not in s.text
        with SessionLocal() as db: assert db.query(M.User).filter(M.User.handle == "@richold").one().phone_verified      # nothing was taken from it
    finally: cfg(client, admin, {"access": {"emailRequiredAtSignup": True}}); cache.clear()


def test_no_answer_to_a_number_only_account_carries_the_placeholder(client, admin):
    cfg(client, admin, {"access": {"emailRequiredAtSignup": False}}); cache.clear()
    try:
        phone = "98111 64646"; v = prove(client, phone)
        r = client.post("/auth/register", headers=DEV, json={"handle": "noleak", "name": "No Leak", "phone": phone, "birthDate": "1998-04-12", "phoneProof": v["phoneProof"]}); assert r.status_code == 200, r.text
        assert "vibeloop.invalid" not in r.text
        tok = {"Authorization": f"Bearer {r.json()['token']}", **DEV}
        paths = sorted(k for k, v in client.app.openapi()["paths"].items() if "get" in v and "{" not in k and not k.startswith("/admin"))
        seen = 0; codes = {}
        for path in paths:
            try: g = client.get(path, headers=tok)
            except Exception: continue
            codes[g.status_code] = codes.get(g.status_code, 0) + 1
            if g.status_code == 200: seen += 1; assert "vibeloop.invalid" not in g.text, path
        assert seen > 20, (len(paths), codes)
    finally: cfg(client, admin, {"access": {"emailRequiredAtSignup": True}}); cache.clear()


def test_refused_sms_is_said_not_called_sent(client, monkeypatch):
    """26 Dec: "some phones get the code, some do not". A new number whose SMS was refused was told "sent"."""
    monkeypatch.setattr("app.config.DEMO_OTP", False); monkeypatch.setattr(AO, "deliver", lambda *a, **k: False)
    r = client.post("/auth/phone/start", json={"phone": "98111 22399"}, headers=DEV)
    assert r.status_code == 503 and r.json()["detail"] == AO.SMS_FAIL
    monkeypatch.setattr(AO, "deliver", lambda *a, **k: True)
    assert client.post("/auth/phone/start", json={"phone": "98111 22398"}, headers=DEV).json()["sent"] is True
