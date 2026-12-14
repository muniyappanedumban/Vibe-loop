"""Staff sign-in with Google: OFF by default, allowed list only, staff accounts only, the second step is never skipped."""
import time
import jwt, pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from app import google_signin as G, staff_google as SG
from app.config_resolver import BASE

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
CID = "123-test.apps.googleusercontent.com"


@pytest.fixture(autouse=True)
def fake_jwks(monkeypatch):
    monkeypatch.setattr(G, "_keys", lambda force=False: {"k1": KEY.public_key()})

@pytest.fixture
def switch(monkeypatch):
    monkeypatch.setitem(BASE["features"], SG.NAME, True)

def tok(email):
    now = int(time.time())
    return jwt.encode({"iss": "https://accounts.google.com", "aud": CID, "sub": "g-7654321", "email": email, "email_verified": True, "iat": now, "exp": now + 3600},
                      KEY, algorithm="RS256", headers={"kid": "k1"})

def google_on(client, admin):
    assert client.put("/admin/integrations", headers=admin, json={"googleSignIn": {"clientIds": CID, "enabled": True}}).status_code == 200

def allow(client, admin, *emails):
    r = client.put("/admin/staff-google", headers=admin, json={"allowed": list(emails), "reason": "test list"}); assert r.status_code == 200, r.text; return r.json()


def test_off_by_default_and_registered(client, admin):
    from app.feature_center import META
    assert BASE["features"][SG.NAME] is False and META[SG.NAME][2] == "high"
    google_on(client, admin)
    assert client.get("/auth/staff/google/config").json() == {"enabled": False, "clientId": None}
    assert client.post("/auth/staff/google", json={"idToken": tok("admin@vibeloop.app")}).status_code == 404

def test_needs_google_itself_switched_on(client, admin, switch):
    assert client.get("/auth/staff/google/config").json()["enabled"] is False
    assert client.post("/auth/staff/google", json={"idToken": tok("admin@vibeloop.app")}).status_code == 503

def test_only_the_allowed_list_and_only_staff(client, admin, switch):
    google_on(client, admin)
    assert client.get("/auth/staff/google/config").json() == {"enabled": True, "clientId": CID}
    r = client.post("/auth/staff/google", json={"idToken": tok("admin@vibeloop.app")})      # staff, but not on the list
    assert r.status_code == 403 and r.json()["detail"] == SG.REFUSED
    allow(client, admin, "riya@vibeloop.app", "nobody@example.com")
    for e in ("riya@vibeloop.app", "nobody@example.com"):      # on the list, but not a staff account / no account: the same answer
        r = client.post("/auth/staff/google", json={"idToken": tok(e)}); assert r.status_code == 403 and r.json()["detail"] == SG.REFUSED

def test_the_second_step_is_never_skipped(client, admin, switch, monkeypatch):
    google_on(client, admin); allow(client, admin, "Admin@VibeLoop.app ")
    from app import routes_security as RS
    monkeypatch.setattr(RS, "mfa_on", lambda db, u: False)
    r = client.post("/auth/staff/google", json={"idToken": tok("admin@vibeloop.app")})
    assert r.status_code == 403 and "second step" in r.json()["detail"] and "token" not in r.json()
    monkeypatch.setattr(RS, "mfa_on", lambda db, u: True)
    r = client.post("/auth/staff/google", json={"idToken": tok("admin@vibeloop.app")})
    assert r.status_code == 200 and r.json()["mfaRequired"] is True and "token" not in r.json(), r.text

def test_the_list_is_cleaned_checked_and_staff_only(client, admin, riya, switch):
    assert allow(client, admin, " A@b.co ", "a@b.co")["allowed"] == ["a@b.co"]
    assert client.put("/admin/staff-google", headers=admin, json={"allowed": ["not an address"], "reason": "test list"}).status_code == 422
    assert client.put("/admin/staff-google", headers=admin, json={"allowed": [], "reason": "no"}).status_code == 422
    assert client.get("/admin/staff-google", headers=riya).status_code in (401, 403)
    assert client.get("/admin/staff-google", headers=admin).json()["allowed"] == ["a@b.co"]
