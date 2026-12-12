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
    assert m["free"]["cost"].startswith("Free forever") and m["free"]["active"] is True and m["free"]["offline"] is True
    assert m["advanced"]["adminEnabled"] is False                 # externalOn OFF by default = no outside spend
    assert m["advanced"]["unlockTier"] == "plus" and m["advanced"]["feeMonthPaise"] == 14900
    assert m["advanced"]["yourTier"] == "free" and m["advanced"]["availableToYou"] is False


def test_user_model_screen_off_when_rji_off(client, riya):
    assert client.get("/rji/model", headers=riya).status_code == 404
