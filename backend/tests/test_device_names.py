"""R163 linked devices: a device's owner names it (features.deviceNames, OFF). Only their own, live sessions."""
import pytest
from app.config_resolver import BASE
from app.cache import cache
from tests.test_v2 import u


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "deviceNames", True); cache.clear(); yield; cache.clear()


def sid(client, h): return next(x["id"] for x in client.get("/me/sessions", headers=h).json()["items"] if x["current"])


def test_off(client, riya):
    assert client.put(f"/me/sessions/{sid(client, riya)}/name", headers=riya, json={"name": "Office"}).status_code == 404


def test_rename_own_only(client, riya, on):
    me = sid(client, riya)
    assert client.put(f"/me/sessions/{me}/name", headers=riya, json={"name": "  Office   laptop "}).json()["device"] == "Office laptop"
    assert next(x for x in client.get("/me/sessions", headers=riya).json()["items"] if x["id"] == me)["device"] == "Office laptop"
    for bad in ("", "x" * 61, "a\x07b", 5): assert client.put(f"/me/sessions/{me}/name", headers=riya, json={"name": bad}).status_code == 400
    assert client.put(f"/me/sessions/{me}/name", headers=u(client, "u1"), json={"name": "mine now"}).status_code == 404


def test_a_phone_is_named_by_the_android_people_know(client, riya):
    """Apps send "Android 33" (the number programmers use); the owner of the phone knows it as Android 13. Older rows are read the same way."""
    from app import models as M
    from app.db import SessionLocal
    from app.routes_security import plain_device
    for was, now in {"V2058 (Android 33)": "V2058 (Android 13)", "RMX3741 (Android 35) · phone code": "RMX3741 (Android 15) · phone code", "Old (Android 13)": "Old (Android 13)", "X (Android 8.1.0)": "X (Android 8.1.0)",
                     "New (Android 99)": "New (Android 99)", "iPhone (iOS 26.1)": "iPhone (iOS 26.1)", "Web browser": "Web browser", "": "", None: ""}.items(): assert plain_device(was) == now
    me = sid(client, riya)
    with SessionLocal() as db: db.get(M.AuthSession, me).device_name = "V2058 (Android 33)"; db.add(M.SecurityEvent(user_id="usr_riya", kind="sign_in", detail="V2058 (Android 33) · phone code")); db.commit()
    assert next(x for x in client.get("/me/sessions", headers=riya).json()["items"] if x["id"] == me)["device"] == "V2058 (Android 13)"
    assert any(e["detail"] == "V2058 (Android 13) · phone code" for e in client.get("/me/security-events", headers=riya).json()["items"])
    assert "Android 33" not in client.get("/me/privacy/dashboard", headers=riya).text
