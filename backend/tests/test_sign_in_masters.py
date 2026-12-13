"""R185 item 2 (owner, 8 Dec): password sign-in and code sign-in each have a global master (ON). Switched OFF, ordinary people can't sign in
that way; staff can still sign in (so the console is never locked out). Switched back ON, both work again at once."""
import pytest
from app import config, seed
from app.cache import cache
from tests.test_trust_safety import cfg


@pytest.fixture()
def fresh(monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear(); yield; cache.clear()


def test_password_master_refuses_people_not_staff(client, admin, fresh):
    from app import ato
    ato.reset()
    pw = {"email": "riya@vibeloop.app", "password": seed.DEMO_PASSWORD}
    assert client.post("/auth/login", json=pw).status_code == 200                      # ON by default
    cfg(client, admin, {"features": {"passwordLogin": False}}); cache.clear(); ato.reset()
    r = client.post("/auth/login", json=pw)
    assert r.status_code == 403 and "Password sign-in" in r.text, r.text[:200]
    staff = client.post("/auth/login", json={"email": "admin@vibeloop.app", "password": seed.DEMO_PASSWORD})
    assert staff.status_code == 200                                                       # staff always get in
    cfg(client, admin, {"features": {"passwordLogin": True}}); cache.clear(); ato.reset()
    assert client.post("/auth/login", json=pw).status_code == 200


def test_code_master_refuses_people_not_staff(client, admin, fresh):
    cfg(client, admin, {"features": {"codeLogin": False}}); cache.clear()
    r = client.post("/auth/otp/request", json={"identifier": "riya@vibeloop.app"})
    assert r.status_code == 403 and "code sign-in" in r.text.lower(), r.text[:200]
    same = client.post("/auth/otp/request", json={"identifier": "admin@vibeloop.app"})      # staff get the same refusal: no way to tell staff from anyone else
    assert same.status_code == 403 and same.text == r.text, (same.text, r.text)
    assert client.post("/auth/otp/request", json={"identifier": "nobody@vibeloop.app"}).text == r.text
    cfg(client, admin, {"features": {"codeLogin": True}}); cache.clear()
    assert client.post("/auth/otp/request", json={"identifier": "riya@vibeloop.app"}).status_code == 200


def test_sms_and_email_codes_each_have_a_switch_and_one_way_always_stays(client, admin, fresh):
    from app import sign_in_masters as SM
    cfg(client, admin, {"features": {"smsCodeLogin": False}}); cache.clear()
    r = client.post("/auth/otp/request", json={"identifier": "+919811111111"}); assert r.status_code == 403 and r.json()["detail"] == SM.WAY_WORDS["sms"]
    assert client.post("/auth/otp/request", json={"identifier": "+919822222222"}).text == r.text                  # the same for every number
    assert client.post("/auth/otp/request", json={"identifier": "riya@vibeloop.app"}).status_code == 200            # the email code is its own switch
    cfg(client, admin, {"features": {"smsCodeLogin": True, "emailCodeLogin": False}}); cache.clear()
    assert client.post("/auth/otp/request", json={"identifier": "riya@vibeloop.app"}).json()["detail"] == SM.WAY_WORDS["email"]
    cfg(client, admin, {"features": {"smsCodeLogin": False, "emailCodeLogin": False, "passwordLogin": False}}); cache.clear()
    assert client.post("/auth/otp/request", json={"identifier": "+919811111111"}).status_code != 403               # every way OFF: the SMS code stays open
    cfg(client, admin, {"features": {"smsCodeLogin": True, "emailCodeLogin": True, "passwordLogin": True}}); cache.clear()
