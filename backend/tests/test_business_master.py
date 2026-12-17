"""features.loopvibBusiness: OFF = every business part is off, whatever its own switch says; ON = each part's own switch decides; then the
person's own on/off. This file is the one place the master starts OFF (see conftest._business_master_on)."""
import pytest
from app.config_resolver import BASE
from app.rji_ai import ENGINES

PARTS = ("businessPage", "glowBusiness", "hushBusiness", "bizCatalog", "bizInbox", "rajiBusiness")


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    def _on(master=True, parts=PARTS):
        monkeypatch.setitem(BASE["features"], "loopvibBusiness", master)
        for k in ("rji", *ENGINES): monkeypatch.setitem(BASE["features"], k, True)
        for k in PARTS: monkeypatch.setitem(BASE["features"], k, k in parts)
    return _on


def test_master_is_off_by_default_and_registered_under_every_part():
    from app.feature_registry import META
    from app.loopvib_business import UNDER
    assert BASE["features"]["loopvibBusiness"] is False
    assert all("loopvibBusiness" in META[k][3] for k in UNDER)


def test_master_off_turns_every_part_off_on_the_server_and_in_what_the_app_reads(client, riya, on):
    on(master=False)
    feats = client.get("/app-config", headers=riya).json()["features"]
    assert [k for k in PARTS if feats.get(k)] == []                                   # the app reads these: nothing business is shown
    assert client.get("/business/home", headers=riya).status_code == 404
    assert client.get("/raji/business", headers=riya).status_code == 404
    assert client.get("/me/hush-business", headers=riya).status_code in (403, 404)


def test_master_on_lets_each_parts_own_switch_decide(client, riya, on):
    on(master=True, parts=("hushBusiness", "rajiBusiness"))
    h = client.get("/business/home", headers=riya).json(); parts = {p["id"]: p for p in h["parts"]}
    assert h["on"] is True and parts["hush"]["on"] and parts["raji"]["on"] and not parts["page"]["on"] and not parts["inbox"]["on"]
    assert parts["raji"]["open"] == "RajiBusiness" and parts["hush"]["open"] == "HushBusiness"
    assert client.get("/raji/business", headers=riya).status_code == 200


def test_a_person_can_switch_business_off_for_themselves(client, riya, on):
    on()
    assert client.put("/business/me", headers=riya, json={"on": False}).json() == {"on": False}
    h = client.get("/business/home", headers=riya).json(); assert h["on"] is False and h["parts"] == [] and "switched Business off" in h["note"]
    assert client.put("/business/me", headers=riya, json={"on": True}).json() == {"on": True}
    assert len(client.get("/business/home", headers=riya).json()["parts"]) == 21      # with complaints, stays and travel requests, vehicles, shop visits, the come back offer, my week, the message plan, suppliers and places
    on(master=False); assert client.put("/business/me", headers=riya, json={"on": True}).status_code == 404      # a person can never switch on what the admin has off
