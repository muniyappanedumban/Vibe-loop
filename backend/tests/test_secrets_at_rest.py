"""R97 encryption evidence (vibeloop5 security list, rows "PARTIAL"): a 2-step secret and an integration secret are stored as enc: ciphertext,
never as the plain value — in the pending setup, the enabled column, and the integrations KV."""
import json, time
from app.db import SessionLocal
from app import models as M
from app import routes_security as RS


def test_totp_secret_is_ciphertext_at_rest(client, riya):
    s = client.post("/me/2fa/setup", headers=riya).json()["secret"]
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); pend = (u.settings or {}).get("totpPending", "")
        assert pend.startswith("enc:") and s not in json.dumps(u.settings)
    code = RS.totp_at(s, int(time.time()) // 30)
    assert client.post("/me/2fa/enable", headers=riya, json={"code": code}).status_code == 200
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya")
        assert u.totp_secret.startswith("enc:") and s not in u.totp_secret and "totpPending" not in (u.settings or {})


def test_integration_secret_is_ciphertext_at_rest(client, admin):
    secret = "very-secret-value-at-rest-4242"
    assert client.put("/admin/integrations", headers=admin, json={"razorpay": {"keyId": "rzp_test_abc", "keySecret": secret}}).status_code == 200
    with SessionLocal() as db:
        raw = db.get(M.KV, ("integrations", "razorpay")).value
        assert raw["keySecret"].startswith("enc:") and secret not in json.dumps(raw)
