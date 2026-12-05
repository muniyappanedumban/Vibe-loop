"""R153: up to 5 accounts with one mobile number. An SMS alone never opens one of several."""
import threading
import pytest
from app import models as M, phone_accounts as PA
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_signup_proof import HIM, ME, code, enter, made, post, register, verify, wrong

PH = "+919876543211"
mail = lambda n: f"shop{n}@example.com"   # noqa: E731


@pytest.fixture(autouse=True)
def _on(monkeypatch): monkeypatch.setitem(BASE["features"], "phoneAccounts", True)


@pytest.fixture(autouse=True)
def _no_resend_wait(monkeypatch):
    """These tests ask for several codes in a row; the 30 s resend wait (auth_otp.RESEND_SEC) is tested on its own and isn't what is proven here."""
    from app import auth_otp; monkeypatch.setattr(auth_otp, "RESEND_SEC", 0)


def first(client):
    r = register(client, email=mail(1), phone=PH); x = verify(client, email=mail(1), emailCode=r["email"]["demoCode"], phoneCode=r["phone"]["demoCode"], ticket=r["signupTicket"]); assert x.status_code == 200, x.text
    return who(x.json())
def who(j): return {"id": j["user"]["id"], "handle": j["user"]["handle"], "h": {"Authorization": "Bearer " + j["token"]}}
def another(client, n): return who(made(client, email=mail(n)))
def ask(client, u):
    r = post(client, "/me/phone/start", u["h"], phone=PH); assert r.status_code == 200, r.text
    return post(client, "/me/phone/confirm", u["h"], code=r.json()["demoCode"])
def answer(client, a, u, yes=True): return post(client, f"/me/phone/accounts/{u['id']}", a["h"], yes=yes)
def group(client, n=2):
    a = first(client); us = [another(client, i) for i in range(2, n + 1)]
    for u in us: r = ask(client, u); assert r.status_code == 200 and r.json()["waiting"], r.text; assert answer(client, a, u).status_code == 200
    return [a, *us]
def ticket(client, dev=ME): r = enter(client, code(client, PH, dev), PH, dev); assert r.status_code == 200 and "token" not in r.json(), r.text; return r.json()["phoneTicket"]
def key(client, u): return post(client, "/me/phone/key", u["h"]).json()["key"]


def test_the_first_account_decides_and_nobody_gets_a_phone_of_their_own(client):
    a, u, v = first(client), another(client, 2), another(client, 3); assert ask(client, u).json()["phoneVerified"] is False and ask(client, v).status_code == 200
    m = client.get("/me/phone/accounts", headers=a["h"]).json(); assert {x["id"] for x in m["asks"]} == {u["id"], v["id"]} and m["accounts"] == []
    assert answer(client, v, u).status_code == 404 and answer(client, a, v, False).json()["accounts"] == [] and [x["id"] for x in answer(client, a, u).json()["accounts"]] == [u["id"]]
    assert answer(client, a, v).status_code == 404                                   # a no is a no
    with SessionLocal() as db: x = db.get(M.User, u["id"]); assert (x.phone, x.phone_verified) == (None, False) and PA.has_mobile(db, x)
    assert client.get("/me/phone/accounts", headers=u["h"]).json()["sharedBy"]["id"] == a["id"]


def test_the_sixth_is_refused_also_when_two_come_at_once(client):
    a, *us = group(client, 4); last = [another(client, 6), another(client, 7)]
    for u in last: assert ask(client, u).status_code == 200
    out = []
    def yes(u): out.append(client.post(f"/me/phone/accounts/{u['id']}", headers=a["h"], json={"yes": True}).status_code)
    ts = [threading.Thread(target=yes, args=(u,)) for u in last]; [t.start() for t in ts]; [t.join() for t in ts]
    assert sorted(out) == [200, 409] and len(client.get("/me/phone/accounts", headers=a["h"]).json()["accounts"]) == 4


def test_the_admins_limit_counts(client, monkeypatch):
    monkeypatch.setitem(BASE["limits"], "accountsPerPhone", 2); a, u = group(client, 2); v = another(client, 3); assert ask(client, v).status_code == 200 and answer(client, a, v).status_code == 409


def test_an_sms_alone_opens_nothing_and_names_nobody(client):
    a, u = group(client); r = enter(client, code(client, PH, HIM), PH, HIM).json()
    assert set(r) == {"chooseAccount", "phoneTicket", "expiresIn"} and not any(x in str(r) for x in (a["handle"], a["id"], u["id"]))
    assert post(client, "/auth/phone/known", HIM, ticket=r["phoneTicket"], keys=[f"{a['id']}.guessguessguessguess"]).json() == {"accounts": []}


def test_a_known_phone_sees_and_opens_only_its_own_accounts_once(client):
    a, u = group(client); k = key(client, u); t = ticket(client); r = post(client, "/auth/phone/known", ticket=t, keys=[k, "nobody." + "x" * 30]).json()["accounts"]; assert [x["id"] for x in r] == [u["id"]]
    x = post(client, "/auth/phone/open", ticket=t, key=k); assert x.status_code == 200 and x.json()["user"]["id"] == u["id"] and x.json()["token"] and x.json()["needsPhone"] is False
    assert post(client, "/auth/phone/open", ticket=t, key=k).status_code == 400                       # the ticket is used up
    assert post(client, "/auth/phone/open", ticket=ticket(client), key=k).status_code == 400          # and so is the key


def test_a_ticket_is_for_one_phone_and_two_minutes(client):
    _, u = group(client); k = key(client, u); t = ticket(client); assert post(client, "/auth/phone/open", HIM, ticket=t, key=k).status_code == 400
    with SessionLocal() as db: r = db.query(M.KV).filter_by(ns=PA.TICKET).one(); r.value = {**r.value, "exp": M.now_ms() - 1}; db.commit()
    assert post(client, "/auth/phone/open", ticket=t, key=k).status_code == 400


@pytest.mark.parametrize("how", ["everywhere", "from another phone", "on the phone itself"])
def test_a_phone_that_was_signed_out_is_not_known(client, how):
    _, u = group(client); k = key(client, u)
    if how == "everywhere": assert client.post("/auth/logout-all", headers=u["h"]).status_code == 200
    elif how == "on the phone itself": assert client.post("/auth/logout", headers=u["h"]).status_code == 200      # it may be somebody else's phone
    else:
        from app.security import decode_access
        sid = decode_access(u["h"]["Authorization"][7:])["sid"]; other = who(enter(client, code(client, mail(2)), mail(2)).json()); assert client.delete(f"/me/sessions/{sid}", headers=other["h"]).status_code == 200
    t = ticket(client); assert post(client, "/auth/phone/known", ticket=t, keys=[k]).json() == {"accounts": []} and post(client, "/auth/phone/open", ticket=t, key=k).status_code == 400


def test_a_code_mailed_to_the_old_address_opens_nothing(client):
    _, u = group(client); t = ticket(client, HIM); c = post(client, "/auth/phone/ask", HIM, ticket=t, account=u["handle"]).json()["demoCode"]
    with SessionLocal() as db: db.get(M.User, u["id"]).email = "new2@example.com"; db.commit()
    assert post(client, "/auth/phone/prove", HIM, ticket=t, account=u["handle"], code=c).status_code == 400


def test_a_new_phone_needs_the_accounts_own_email(client):
    a, u = group(client); t = ticket(client, HIM); asked = [post(client, "/auth/phone/ask", HIM, ticket=t, account=x).json() for x in ("@" + u["handle"].lstrip("@"), "@nobodyhere")]
    assert set(asked[0]) == set(asked[1]) and asked[0]["message"] == asked[1]["message"]
    c = asked[0]["demoCode"]; no = [post(client, "/auth/phone/prove", HIM, ticket=t, account=x, code=y) for x, y in ((u["handle"], wrong(c)), ("@nobodyhere", c), (a["handle"], c))]
    assert {(r.status_code, r.text) for r in no} == {(400, no[0].text)}
    x = post(client, "/auth/phone/prove", HIM, ticket=t, account=u["handle"], code=c); assert x.status_code == 200 and x.json()["user"]["id"] == u["id"] and len(x.json()["accounts"]) == 1


def test_five_wrong_codes_end_the_ticket(client):
    _, u = group(client); t = ticket(client, HIM); c = post(client, "/auth/phone/ask", HIM, ticket=t, account=u["handle"]).json()["demoCode"]
    for _ in range(5): assert post(client, "/auth/phone/prove", HIM, ticket=t, account=u["handle"], code=wrong(c)).status_code == 400
    assert post(client, "/auth/phone/prove", HIM, ticket=t, account=u["handle"], code=c).status_code == 400


@pytest.mark.parametrize("two", [True, False])
def test_the_second_step_is_never_skipped(client, monkeypatch, two):
    """Also an account with an authenticator while two-step is switched off: its email then decides, the authenticator's code opens nothing."""
    from app import routes_security as RS
    from app.crypto_store import encrypt
    _, u = group(client); sec = RS.new_secret()
    with SessionLocal() as db: db.get(M.User, u["id"]).totp_secret = encrypt(sec); db.commit()
    monkeypatch.setattr(RS, "mfa_on", lambda db, x: bool(x.totp_secret) and two); k = key(client, u); x = post(client, "/auth/phone/open", ticket=ticket(client), key=k).json(); assert ("token" in x) is not two and bool(x.get("mfaRequired")) is two
    t = ticket(client, HIM); assert post(client, "/auth/phone/prove", HIM, ticket=t, account=u["handle"], code="000000").status_code == 400


def test_a_number_that_changes_ends_the_group(client):
    a, u = group(client); k = key(client, u); r = post(client, "/me/phone/start", a["h"], phone="9876543299"); assert post(client, "/me/phone/confirm", a["h"], code=r.json()["demoCode"]).json()["phoneVerified"]
    assert client.get("/me/phone/accounts", headers=u["h"]).json()["sharedBy"] is None and k
    with SessionLocal() as db: assert db.query(M.Notice).filter_by(user_id=u["id"], title="Your shared number has ended").count() == 1 and not PA.has_mobile(db, db.get(M.User, u["id"]))
    assert enter(client, code(client, "9876543299"), "9876543299").json()["token"]      # one account again: as always


def test_leaving_and_ending(client):
    a, u, v = group(client, 3); assert client.delete(f"/me/phone/accounts/{v['id']}", headers=u["h"]).status_code == 404
    assert client.delete("/me/phone/accounts/me", headers=u["h"]).status_code == 200 and client.delete(f"/me/phone/accounts/{v['id']}", headers=a["h"]).json()["accounts"] == []
    assert enter(client, code(client, PH), PH).json()["token"]


def test_an_account_with_its_own_number_or_a_blocked_one(client):
    a, u = first(client), another(client, 2)
    with SessionLocal() as db: db.add(M.Edge(user_id=a["id"], kind="block", target=u["id"])); db.commit()
    assert ask(client, u).json()["waiting"] and client.get("/me/phone/accounts", headers=a["h"]).json()["asks"] == []      # the same answer, nobody is bothered
    v = another(client, 3); r = post(client, "/me/phone/start", v["h"], phone="9876543288"); post(client, "/me/phone/confirm", v["h"], code=r.json()["demoCode"])
    with SessionLocal() as db: db.query(M.OtpRequest).filter_by(user_id=v["id"], purpose="change_phone").update({"expires_at": M.OtpRequest.expires_at - 60_000}); db.commit()      # past the 30 s resend wait, as a person asking a minute later
    assert ask(client, v).status_code == 409


def test_off_is_as_before(client, monkeypatch):
    a, u = group(client); monkeypatch.setitem(BASE["features"], "phoneAccounts", False); x = enter(client, code(client, PH), PH).json(); assert x.get("token"), x; assert x["token"] and x["user"]["id"] == a["id"]
    assert post(client, "/me/phone/start", another(client, 3)["h"], phone=PH).status_code == 409 and answer(client, a, u).status_code == 403 and client.get("/me/phone/accounts", headers=u["h"]).json()["on"] is False


def test_five_accounts_get_no_more_codes_than_one(client):
    group(client, 3); from app import ratelimit
    ratelimit.limiter.reset(); got = [client.post("/auth/otp/request", json={"identifier": PH}).status_code for _ in range(7)]; assert got.count(200) <= ratelimit.LIMITS["otp_request"]


def test_erased_and_exported(client):
    from app.erase_extra import run
    a, u = group(client); key(client, a); key(client, u)
    with SessionLocal() as db:
        assert PA.export(db, db.get(M.User, a["id"])) == {"sharedBy": None, "sharedWith": [u["handle"]], "askedBy": 0}; assert PH not in str([r.value for r in db.query(M.KV).filter(M.KV.ns.like("phone_%"))])
        run(db, a["id"]); db.commit(); assert PA.first_of(db, db.get(M.User, u["id"])) is None and [r.key for r in db.query(M.KV).filter(M.KV.ns.like("phone_%"))] == [u["id"]]


def test_an_erased_account_leaves_the_lists(client):
    from app.erase_extra import run
    a, u = group(client); v = another(client, 3); ask(client, v)
    with SessionLocal() as db:
        for x in (u, v): run(db, x["id"])
        db.commit(); r = db.get(M.KV, (PA.LIST, a["id"])).value; assert r["ids"] == [] and r["asks"] == {}
