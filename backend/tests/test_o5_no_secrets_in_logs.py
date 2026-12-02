"""Security O5 (secrets in logs): drive the flows that carry secrets (password sign-in, refresh, provider keys saved by staff, a bad
webhook, a request carrying tokens in its address) with every log record captured as the running server writes it (root handler with the
redaction filter installed the way main.py does), then search the text for each secret. Nothing secret may appear in any line."""
import io, logging
import pytest
from app import logsafe, seed

PLANTED = {"keySecret": "s3cr3tKEYplantO5zz", "webhookSecret": "whsecPLANTo5qq", "secretKey": "cfSECplantO5ww"}

@pytest.fixture()
def logged():
    buf = io.StringIO(); h = logging.StreamHandler(buf); h.setFormatter(logging.Formatter("%(name)s %(message)s"))
    root = logging.getLogger(); old = root.level; root.addHandler(h); root.setLevel(logging.DEBUG); logsafe.install()
    for n in ("vibeloop", "vibeloop.request", "uvicorn", "uvicorn.access", "sqlalchemy.engine"): logging.getLogger(n).setLevel(logging.DEBUG)
    yield buf
    root.removeHandler(h); root.setLevel(old)
    for n in ("vibeloop", "vibeloop.request", "uvicorn", "uvicorn.access", "sqlalchemy.engine"): logging.getLogger(n).setLevel(logging.NOTSET)

def test_no_secret_reaches_a_log_line(client, logged):
    r = client.post("/auth/login", json={"email": "admin@vibeloop.app", "password": seed.DEMO_PASSWORD}); assert r.status_code == 200, r.text
    tok, rt = r.json()["token"], r.json().get("refreshToken"); admin = {"Authorization": f"Bearer {tok}"}
    secrets = [seed.DEMO_PASSWORD, tok, *PLANTED.values()]
    if rt:
        r2 = client.post("/auth/refresh", json={"refreshToken": rt}); secrets.append(rt)
        if r2.status_code == 200: secrets += [r2.json()["token"], r2.json().get("refreshToken") or ""]
    client.put("/admin/integrations", json={"razorpay": {"mode": "test", "keyId": "rzp_test_o5", "keySecret": PLANTED["keySecret"], "webhookSecret": PLANTED["webhookSecret"]}}, headers=admin)
    client.put("/admin/integrations", json={"cashfree": {"appId": "app_o5", "secretKey": PLANTED["secretKey"]}}, headers=admin)
    client.post("/payments/webhook/razorpay", content=b'{"event":"payment_link.paid"}', headers={"X-Razorpay-Signature": "bad"})
    client.get(f"/me?token={tok}&sig=abc123sigO5", headers=admin)                       # tokens in an address
    logging.getLogger("vibeloop.money").warning("provider said: Authorization: Bearer %s keySecret=%s", tok, PLANTED["keySecret"])   # a child logger's line
    text = logged.getvalue(); assert len(text) > 200, "nothing was captured, so nothing is proven"
    leaks = [s[:6] + "…" for s in secrets if s and s in text]
    assert not leaks, (leaks, [l[:300] for l in text.splitlines() if any(s and s in l for s in secrets)][:5])


def test_plain_words_stay_readable():
    """vibeloop2 LOW on 99b09ce0: prose with a colon keeps its meaning; only key-name forms are hidden."""
    for t in ("Invalid token: expired", "password: too short", "reset token: not found", "monkey: banana", "max_tokens=500"): assert logsafe.redact(t) == t, t
    for t in ("keySecret: abc123", "apiKey: zz9", "client_secret: cs", "webhookSecret=q", "token=abc"): assert "[REDACTED]" in logsafe.redact(t), t
