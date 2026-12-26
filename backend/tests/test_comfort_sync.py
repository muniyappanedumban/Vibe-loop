"""Curated P19: accessibility choices on the account. Opt-in, OFF by default, private, gone when removed."""
import pytest
from app import config
from app.config_resolver import BASE

MINE = {"text": "xl", "contrast": True, "plain": True, "buzz": "off", "motion": {"social": "off", "chat": "reduced"}}


@pytest.fixture(autouse=True)
def on(monkeypatch): monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "comfortSync", True)


def test_off_until_the_admin_turns_it_on_but_seeing_and_removing_always_work(client, riya, monkeypatch):
    client.put("/me/comfort", headers=riya, json={"choices": MINE, "turnOn": True})
    monkeypatch.setitem(BASE["features"], "comfortSync", False)
    assert client.get("/me/comfort", headers=riya).json() == {"saved": MINE}
    assert client.put("/me/comfort", headers=riya, json={"choices": MINE, "turnOn": True}).status_code == 403
    assert client.delete("/me/comfort", headers=riya).json() == {"saved": None} == client.get("/me/comfort", headers=riya).json()


def test_kept_only_after_the_person_turned_it_on_and_gone_when_removed(client, riya):
    client.delete("/me/comfort", headers=riya)
    assert client.put("/me/comfort", headers=riya, json={"choices": MINE}).json() == {"saved": None}
    assert client.put("/me/comfort", headers=riya, json={"choices": MINE, "turnOn": True}).json() == {"saved": MINE}
    assert client.put("/me/comfort", headers=riya, json={"choices": {**MINE, "text": "l"}}).json()["saved"]["text"] == "l"
    assert client.put("/me/comfort", headers=riya, json={"choices": {**MINE, "text": "l", "still": True}}).json()["saved"]["still"] is True      # moving pictures wait for a tap: kept too
    assert client.get("/me/comfort", headers=riya).json()["saved"]["text"] == "l"
    client.delete("/me/comfort", headers=riya)
    assert client.put("/me/comfort", headers=riya, json={"choices": MINE}).json() == {"saved": None}      # another phone can't bring it back
    assert client.get("/me/comfort", headers=riya).json() == {"saved": None}


def test_nobody_else_sees_it_and_the_settings_route_neither_shows_nor_writes_it(client, riya):
    client.put("/me/comfort", headers=riya, json={"choices": MINE, "turnOn": True})
    r = client.put("/settings", headers=riya, json={"_comfort": {"text": "s"}, "language": "en"})
    assert r.status_code == 200 and "_comfort" not in r.json() and client.get("/me/comfort", headers=riya).json()["saved"]["text"] == "xl"
    assert "_comfort" not in client.get("/bootstrap", headers=riya).text
    client.delete("/me/comfort", headers=riya)


def test_a_wrong_value_is_refused(client, riya):
    assert client.put("/me/comfort", headers=riya, json={"choices": {**MINE, "text": "huge"}, "turnOn": True}).status_code == 422
