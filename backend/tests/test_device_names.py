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
