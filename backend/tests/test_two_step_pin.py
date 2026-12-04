"""R163 two-step PIN for everybody (features.twoStepPin, OFF): six digits after the password, on the authenticator's ticket; the password sets and removes it."""
import pytest
from app import seed
from app.config_resolver import BASE
from app.cache import cache
from tests.conftest import login

EMAIL = "u1@demo.vibeloop.app"


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "twoStepPin", True); cache.clear(); yield; cache.clear()


def sign_in(c): return c.post("/auth/login", json={"email": EMAIL, "password": seed.DEMO_PASSWORD}).json()


def test_off_cannot_be_set(client):
    h = login(client, EMAIL)
    assert client.put("/me/two-step-pin", headers=h, json={"pin": "482913", "password": seed.DEMO_PASSWORD}).status_code == 404
    assert client.get("/me/two-step-pin", headers=h).json() == {"available": False, "on": False}


def test_asked_after_the_password(client, on, monkeypatch):
    h = login(client, EMAIL)
    assert client.put("/me/two-step-pin", headers=h, json={"pin": "482913", "password": "wrong"}).status_code == 403
    for weak in ("111111", "123456", "654321"): assert client.put("/me/two-step-pin", headers=h, json={"pin": weak, "password": seed.DEMO_PASSWORD}).status_code == 400
    assert client.put("/me/two-step-pin", headers=h, json={"pin": "482913", "password": seed.DEMO_PASSWORD}).json()["on"] is True
    assert "totpPin" not in str(client.get("/me", headers=h).json())                                   # never echoed
    r = sign_in(client); assert r.get("mfaRequired") and r["method"] == "pin" and "token" not in r
    assert client.post("/auth/mfa/verify", json={"ticket": r["mfaTicket"], "code": "000000"}).status_code == 400
    ok = client.post("/auth/mfa/verify", json={"ticket": sign_in(client)["mfaTicket"], "code": "482913"}); assert ok.status_code == 200 and ok.json()["token"]
    monkeypatch.setitem(BASE["features"], "twoStepPin", False); cache.clear()
    assert "token" in sign_in(client)                                                                    # switched off: not asked
    assert client.request("DELETE", "/me/two-step-pin", headers=h, json={"password": seed.DEMO_PASSWORD}).json()["on"] is False   # removing always works
    monkeypatch.setitem(BASE["features"], "twoStepPin", True); cache.clear()
    assert "token" in sign_in(client)
