"""Nobody is signed in by /auth/register/verify without a code proved in that very request."""
import pytest
from app import models as M, ratelimit
from app.db import SessionLocal

V, ME, HIM = "needscode@example.com", {"x-device-id": "phone-of-the-owner"}, {"x-device-id": "phone-of-a-stranger"}
def post(client, path, dev, **b): ratelimit.limiter.reset(); return client.post(path, json=b, headers=dev)
def register(client, dev, email, handle): r = post(client, "/auth/register", dev, birthDate="1995-01-01", handle=handle, name="N", email=email, phone="9876543299"); assert r.status_code == 200, r.text; return r.json()
def row():
    with SessionLocal() as db: u = db.query(M.User).filter_by(email=V).one(); return u.id, u.verified, u.email_verified, u.phone
@pytest.mark.parametrize("who", [ME, HIM, {}])
def test_a_number_taken_off_signs_nobody_in(client, who):
    """The address is proved, the phone not yet; a stranger signs up with the same number."""
    r = register(client, ME, V, "needscode1"); assert post(client, "/auth/register/verify", ME, email=V, emailCode=r["email"]["demoCode"]).json() == {"done": False, "emailVerified": True, "phoneVerified": False}
    register(client, HIM, "strangerof@example.com", "needscode2"); uid = row()[0]; assert row() == (uid, False, True, None)
    for c in ({}, {"emailCode": "000000"}, {"phoneCode": "000000"}, {"emailCode": ""}):
        x = post(client, "/auth/register/verify", who, email=V, **c)
        assert '"token"' not in x.text and "mfaTicket" not in x.text and row() == (uid, False, True, None), x.text   # nobody signed in, nothing changed
        assert x.status_code == 400 or x.json().get("done") is False, x.text                                       # the tip refuses (400) where the branch said done: false
    c = post(client, "/auth/otp/request", ME, identifier=V).json()["demoCode"]; x = post(client, "/auth/otp/verify", ME, identifier=V, code=c); assert x.status_code == 200 and x.json()["user"]["id"] == uid      # the owner goes on by a code to the address
def test_both_codes_one_after_the_other_still_finish(client):
    r = register(client, ME, V, "needscode1"); assert post(client, "/auth/register/verify", ME, email=V, phoneCode=r["phone"]["demoCode"]).json()["done"] is False
    x = post(client, "/auth/register/verify", ME, email=V, emailCode=r["email"]["demoCode"]); assert x.status_code == 200 and x.json()["done"] is True and x.json()["token"]
