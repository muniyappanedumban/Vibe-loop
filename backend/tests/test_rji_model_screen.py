"""R192 owner decision 7 + 12 Dec "admin model free, user side fee": admin picks the free on-device model
and device; the advanced cloud model is optional, OFF, and its fee is the admin-set plan price. No outside spend by default."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.rji_ai import ENGINES


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    def _on(off=()):
        for k in ("rji", *ENGINES): monkeypatch.setitem(BASE["features"], k, k not in off)
    return _on


def test_admin_model_catalogue_and_device(client, admin, on):
    on()
    c = client.get("/admin/rji/models", headers=admin).json()
    assert c["serverDevice"] == "cpu" and "catalogue" in c and c["devices"] == ["cpu", "gpu", "phone"]
    assert c["serverModel"] in c["catalogue"] and c["catalogue"][c["serverModel"]]["offline"] is True
    c = client.put("/admin/rji/models", headers=admin, json={"serverDevice": "gpu", "hfAccount": "owner-hf"}).json()
    assert c["serverDevice"] == "gpu" and c["hfAccount"] == "owner-hf"
    assert client.put("/admin/rji/models", headers=admin, json={"serverDevice": "quantum"}).status_code == 422


def test_user_model_screen_free_and_fee(client, riya, admin, on):
    on()
    # admin sets the Plus price (the fee) and grants advanced to Plus
    client.put("/admin/rji/plans", headers=admin, json={"plus": {"month": 14900}})
    client.put("/admin/rji/entitlements", headers=admin, json={"externalModels": {"plus": "advanced"}})
    m = client.get("/rji/model", headers=riya); assert m.status_code == 200, m.text
    m = m.json()
    assert m["free"]["cost"].startswith("Runs on your device") and m["free"]["active"] is True and m["free"]["offline"] is True
    assert m["advanced"]["adminEnabled"] is False                 # externalOn OFF by default = no outside spend
    assert m["advanced"]["unlockTier"] == "plus" and m["advanced"]["feeMonthPaise"] == 14900
    assert m["advanced"]["yourTier"] == "free" and m["advanced"]["availableToYou"] is False


def test_user_model_screen_off_when_rji_off(client, riya):
    assert client.get("/rji/model", headers=riya).status_code == 404


def test_phone_model_is_off_until_the_admin_enters_a_file_and_turns_it_on(client, riya, admin, monkeypatch):
    from app import config as cfg
    from app.config_resolver import BASE
    monkeypatch.setattr(cfg, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "rji", True)
    assert client.get("/rji/model/phone", headers=riya).status_code == 404                                    # off by default
    assert client.put("/admin/rji/models", headers=admin, json={"phoneOn": True}).status_code == 409          # no file yet
    assert client.put("/admin/rji/models", headers=admin, json={"phoneModelUrl": "http://x/m.gguf"}).status_code == 422      # https and .gguf only
    assert client.put("/admin/rji/models", headers=admin, json={"phoneModelMd5": "nothex"}).status_code == 422
    r = client.put("/admin/rji/models", headers=admin, json={"phoneOn": True, "phoneModelName": "Qwen 2.5 1.5B", "phoneModelUrl": "https://models.example/qwen.gguf", "phoneModelMb": 1000, "phoneModelMd5": "0" * 32})
    assert r.status_code == 200, r.text
    j = client.get("/rji/model/phone", headers=riya).json()
    assert j["url"].endswith(".gguf") and j["md5"] == "0" * 32 and j["sizeMb"] == 1000 and j["wifiOnly"] is True and "never leaves the phone" in j["note"]
    client.put("/rji/settings", headers=riya, json={"switches": {"chat": False}})
    assert client.get("/rji/model/phone", headers=riya).status_code == 403                                    # the person's own switch wins
    client.put("/admin/rji/models", headers=admin, json={"phoneOn": False}); client.put("/rji/settings", headers=riya, json={"switches": {"chat": True}})
    assert client.get("/rji/model/phone", headers=riya).status_code == 404
