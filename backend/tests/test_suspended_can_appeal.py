"""A suspension that ends every session still leaves a way to appeal: signing in with a code, also with 2-step sign-in on."""
import pytest
from app import models as M
from app.db import SessionLocal
from app.routes_speakup import mark_suspended
from tests.test_login_safety import H, code_now, otp_login


@pytest.mark.parametrize("two_step", [False, True])
def test_appeal_after_every_session_ended(client, two_step):
    old = otp_login(client, "@riya.makes").json()["token"]
    if two_step:
        secret = client.post("/me/2fa/setup", headers=H(old)).json()["secret"]
        assert client.post("/me/2fa/enable", headers=H(old), json={"code": code_now(secret)}).status_code == 200
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.suspended = True; u.token_version = (u.token_version or 0) + 1; mark_suspended(db, u); db.commit()
    assert client.get("/me/standing", headers=H(old)).status_code == 401
    r = otp_login(client, "@riya.makes", "dev-b").json()
    if two_step:
        assert "token" not in r
        r = client.post("/auth/mfa/verify", json={"ticket": r["mfaTicket"], "code": code_now(secret, 1)}).json()
    h = H(r["token"])
    assert client.get("/me", headers=h).status_code == 403 and client.get("/me/standing", headers=h).json()["suspended"]
    assert client.post("/appeals", headers=h, json={"kind": "ban", "reason": "I think this was a mistake, please check again."}).status_code == 200
    assert client.post("/posts", headers=h, json={"kind": "thought", "text": "hi"}).status_code == 403
