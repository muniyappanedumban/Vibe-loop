"""What we send to Google Play and how its answers are read. No database, no network."""
import json
import httpx, jwt, pytest
from cryptography.hazmat.primitives import serialization as S
from cryptography.hazmat.primitives.asymmetric import rsa
from app.providers import google_play as GP
from app.providers.common import ProviderError, ProviderRefused

_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
def account_file() -> str:
    pem = _KEY.private_bytes(S.Encoding.PEM, S.PrivateFormat.PKCS8, S.NoEncryption()).decode()
    return json.dumps({"type": "service_account", "client_email": "play@loop.iam.gserviceaccount.com", "private_key": pem, "private_key_id": "k1", "token_uri": "https://evil.example/token"})

BUY = {"subscriptionState": "SUBSCRIPTION_STATE_ACTIVE", "acknowledgementState": "ACKNOWLEDGEMENT_STATE_PENDING", "externalAccountIdentifiers": {"obfuscatedExternalAccountId": "abc"},
       "lineItems": [{"productId": "backstage", "expiryTime": "2027-01-25T10:00:00.5Z", "latestSuccessfulOrderId": "GPA.1..0", "autoRenewingPlan": {"autoRenewEnabled": True}, "offerDetails": {"basePlanId": "monthly"}}]}


@pytest.fixture()
def net(monkeypatch):
    """Answers by the end of the path; every request is kept."""
    GP._tok.clear(); seen, answers = [], {"token": (200, {"access_token": "T", "expires_in": 3600})}
    class Http:
        HTTPError = httpx.HTTPError
        def _do(self, how, url, **kw):
            seen.append((how, url, kw)); code, body = next(v for k, v in answers.items() if url.endswith(k)); return httpx.Response(code, json=body)
        def get(self, url, **kw): return self._do("GET", url, **kw)
        def post(self, url, **kw): return self._do("POST", url, **kw)
    monkeypatch.setattr(GP, "httpx", Http()); return seen, answers


def test_the_key_file():
    k = GP.key_of(account_file()); assert k["email"].startswith("play@") and "token_uri" not in k
    for bad in ("", "[]", "{}", json.dumps({**json.loads(account_file()), "private_key": "-----BEGIN PRIVATE KEY-----\nSECRETWORD\n-----END PRIVATE KEY-----"}), json.dumps({**json.loads(account_file()), "client_email": "a@evil.example"})):
        with pytest.raises(ValueError) as e: GP.key_of(bad)
        assert "SECRETWORD" not in str(e.value)

def test_signing_in_goes_to_google_only_and_once(net):
    seen, answers = net; answers["tok-1"] = (200, BUY); k = GP.key_of(account_file()); GP.read(k, "app.x", "tok-1"); GP.read(k, "app.x", "tok-1")
    posts = [x for x in seen if x[0] == "POST"]; assert len(posts) == 1 and posts[0][1] == "https://oauth2.googleapis.com/token"
    c = jwt.decode(posts[0][2]["data"]["assertion"], _KEY.public_key(), algorithms=["RS256"], audience=GP.TOKEN_URL); assert c["scope"] == GP.SCOPE and c["exp"] - c["iat"] == 3600

def test_reading_a_purchase(net):
    seen, answers = net; answers["%2Fodd"] = (200, BUY); k = GP.key_of(account_file()); g = GP.read(k, "app.x", "tok/odd")
    assert seen[-1][1].endswith("/app.x/purchases/subscriptionsv2/tokens/tok%2Fodd")
    assert g == {"state": "active", "product": "backstage", "base": "monthly", "until": 1800871200500, "order": "GPA.1..0", "auto": True, "test": False, "account": "abc", "linked": "", "acked": False}
    for st, us in GP.USE.items(): answers["%2Fodd"] = (200, {**BUY, "subscriptionState": st, "testPurchase": {}}); g = GP.read(k, "app.x", "tok/odd"); assert g["state"] == us and g["test"]
    for body in ({**BUY, "subscriptionState": "SOMETHING_NEW"}, {**BUY, "lineItems": []}, {**BUY, "lineItems": BUY["lineItems"] * 2}):
        answers["%2Fodd"] = (200, body)
        with pytest.raises(ProviderError): GP.read(k, "app.x", "tok/odd")
    answers["%2Fodd"] = (410, {}); assert GP.read(k, "app.x", "tok/odd") is None
    answers["%2Fodd"] = (403, {})
    with pytest.raises(ProviderRefused): GP.read(k, "app.x", "tok/odd")
    answers["%2Fodd"] = (500, {})
    with pytest.raises(ProviderError): GP.read(k, "app.x", "tok/odd")

def test_money_and_returned_purchases(net):
    seen, answers = net; k = GP.key_of(account_file()); assert [GP.paise(m) for m in ({"units": "199"}, {"units": "99", "nanos": 500_000_000}, {"nanos": 10_000_000}, {}, None)] == [19900, 9950, 1, 0, 0]
    answers["GPA.1..0"] = (200, {"state": "PROCESSED", "total": {"units": "199", "currencyCode": "INR"}}); assert GP.order(k, "app.x", "GPA.1..0") == {"state": "PROCESSED", "amount": 19900, "currency": "INR"}
    answers["voidedpurchases"] = (200, {"voidedPurchases": [{"orderId": "A", "voidedReason": 7}, {"orderId": "B", "voidedReason": 1}]})
    assert GP.voided(k, "app.x", 5) == [{"order": "A", "why": "chargeback"}, {"order": "B", "why": "refund"}] and seen[-1][2]["params"]["type"] == 1
    answers[":acknowledge"] = (200, {}); GP.acknowledge(k, "app.x", "backstage", "tok-1"); assert seen[-1][1].endswith("/purchases/subscriptions/backstage/tokens/tok-1:acknowledge")
    answers[":acknowledge"] = (500, {})
    with pytest.raises(ProviderError): GP.acknowledge(k, "app.x", "backstage", "tok-1")
    answers[":cancel"] = (200, {}); GP.stop(k, "app.x", "tok/1"); assert seen[-1][1].endswith("/app.x/purchases/subscriptionsv2/tokens/tok%2F1:cancel") and seen[-1][2]["json"] == {"cancellationContext": {"cancellationType": "USER_REQUESTED_STOP_RENEWALS"}}
    answers[":cancel"] = (400, {})
    with pytest.raises(ProviderError): GP.stop(k, "app.x", "tok/1")
