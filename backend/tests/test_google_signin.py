"""#357 Sign in with Google: real RS256 tokens signed by a test key; Google's JWKS endpoint is replaced by that key."""
import time
import jwt, pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from app import google_signin as G

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER = rsa.generate_private_key(public_exponent=65537, key_size=2048)
CID = "123-test.apps.googleusercontent.com"


@pytest.fixture(autouse=True)
def fake_jwks(monkeypatch):
    monkeypatch.setattr(G, "_keys", lambda force=False: {"k1": KEY.public_key()})


def tok(email="riya@vibeloop.app", verified=True, aud=CID, iss="https://accounts.google.com", key=KEY, exp=3600, kid="k1"):
    now = int(time.time())
    return jwt.encode({"iss": iss, "aud": aud, "sub": "g-1234567", "email": email, "email_verified": verified, "iat": now, "exp": now + exp, "name": "Riya"},
                      key, algorithm="RS256", headers={"kid": kid})


def on(client, admin, enabled=True, ids=CID):
    r = client.put("/admin/integrations", headers=admin, json={"googleSignIn": {"clientIds": ids, "enabled": enabled}})
    assert r.status_code == 200, r.text


def test_off_by_default(client):
    assert client.post("/auth/google", json={"idToken": tok()}).status_code == 503


def test_existing_account_signs_in(client, admin):
    on(client, admin)
    r = client.post("/auth/google", json={"idToken": tok()})
    assert r.status_code == 200 and (r.json().get("token") or r.json().get("mfaRequired")), r.text
    if r.json().get("token"):
        assert client.get("/me", headers={"Authorization": f"Bearer {r.json()['token']}"}).json()["email"] == "riya@vibeloop.app"


def test_unknown_email_asks_for_normal_signup(client, admin):
    on(client, admin)
    r = client.post("/auth/google", json={"idToken": tok(email="new.person@gmail.com")})
    assert r.status_code == 404 and r.json()["needsSignup"] and r.json()["email"] == "new.person@gmail.com"


@pytest.mark.parametrize("bad", [
    dict(aud="someone-else.apps.googleusercontent.com"),   # token for another app
    dict(iss="https://evil.example"),                     # wrong issuer
    dict(verified=False),                                 # unverified email
    dict(exp=-60),                                        # expired
    dict(key=OTHER),                                      # forged signature
    dict(kid="unknown"),                                  # unknown key id
])
def test_bad_tokens_refused(client, admin, bad):
    on(client, admin)
    assert client.post("/auth/google", json={"idToken": tok(**bad)}).status_code == 401


def test_disabled_switch_and_no_client_id(client, admin):
    on(client, admin, enabled=False)
    assert client.post("/auth/google", json={"idToken": tok()}).status_code == 503
    on(client, admin, enabled=True, ids="")
    assert client.post("/auth/google", json={"idToken": tok()}).status_code == 503


def test_the_limit_is_per_connection_not_one_for_everybody(client, admin, monkeypatch):
    """It counted every Google sign-in of the platform together: the 11th person in the window was refused."""
    from app import ratelimit
    keys = []; monkeypatch.setattr(ratelimit, "enforce", lambda bucket, *k: keys.append((bucket, k)))
    monkeypatch.setattr("app.routes_integrations.get_config", lambda db, k: {"enabled": True, "clientIds": "c"})
    client.post("/auth/google", json={"idToken": "x" * 30}); assert len(keys) == 1 and keys[0][0] == "login" and len(keys[0][1]) == 1 and keys[0][1][0] != "google"


def test_public_config(client, admin):
    assert client.get("/auth/google/config").json() == {"enabled": False, "clientId": None}
    on(client, admin)
    assert client.get("/auth/google/config").json() == {"enabled": True, "clientId": CID}
