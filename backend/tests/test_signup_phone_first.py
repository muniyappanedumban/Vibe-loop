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
