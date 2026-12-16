"""One list of plain names (data/plain_names.json) for the admin panel, the Ads website and the landing site, behind the Skyline switch."""
import json, pathlib
from app.cache import cache
from tests.test_trust_safety import cfg
from tests.conftest import login

def test_the_list_is_served_while_skyline_is_on_and_empty_when_off(client):
    admin = login(client, "admin@vibeloop.app")
    r = client.get("/plain-names"); assert r.status_code == 200
    j = r.json(); assert j["on"] is True and j["names"]["Blinks"] == "Stories" and j["names"]["VibeLink"] == "Circuit Mode" and "Adforge" in j["inText"]
    assert j["names"] == json.loads((pathlib.Path(__file__).parent.parent / "app/data/plain_names.json").read_text())["names"]
    cfg(client, admin, {"features": {"skyline": False}}); cache.clear()
    try: assert client.get("/plain-names").json() == {"on": False, "names": {}, "inText": []}
    finally: cfg(client, admin, {"features": {"skyline": True}}); cache.clear()

def test_every_word_swapped_inside_a_sentence_has_a_plain_name():
    L = json.loads((pathlib.Path(__file__).parent.parent / "app/data/plain_names.json").read_text())
    assert all(w in L["names"] for w in L["inText"]) and all(v and v not in L["inText"] for v in L["names"].values())

def test_circuit_mode_is_the_name_in_settings_search():
    from app import settings_registry as SR
    src = pathlib.Path(SR.__file__).read_text(); assert 'name="Circuit Mode"' in src and 'name="VibeLink"' not in src


def test_loopvib_names_are_off_by_default_and_the_admin_changes_them(client, riya, monkeypatch):
    from app import config
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); admin = login(client, "admin@vibeloop.app")
    assert BASE["features"]["ownNames"] is False and "own" not in client.get("/plain-names").json()
    cache.clear(); assert "ownNames" not in client.get("/app-config", headers=riya).json()
    monkeypatch.setitem(BASE["features"], "ownNames", True); cache.clear()
    got = client.get("/app-config", headers=riya).json()["ownNames"]; assert got["words"]["watch"] == "Watch" and got["words"]["talks"] == "Talks" and got["mayGoBack"] is True
    put = lambda h=admin, **b: client.put("/admin/own-names", headers=h, json={"words": {}, "mayGoBack": True, "was": got, "reason": "owner asked", **b})
    assert put(h=riya).status_code in (401, 403) and put(words={"nope": "x"}).status_code == 422 and put(words={"watch": "Home"}).status_code == 422 and put(words={"watch": "x" * 19}).status_code == 422
    r = put(words={"watch": " Look  on "}, mayGoBack=False); assert r.status_code == 200 and r.json()["words"]["watch"] == "Look on" and r.json()["mayGoBack"] is False
    assert put().status_code == 409                                                       # the page was old
    assert client.get("/app-config", headers=riya).json()["ownNames"]["words"]["watch"] == "Look on"
    got = r.json(); assert put(words={"watch": ""}, mayGoBack=True).json()["words"]["watch"] == "Watch"      # empty = the list's own word

def test_own_look_is_the_persons_own_setting(client, riya):
    assert client.put("/settings", headers=riya, json={"ownLook": {"plain": True}}).status_code == 200
    assert client.put("/settings", headers=riya, json={"ownLook": {"plain": "yes"}}).status_code == 422
    assert client.put("/settings", headers=riya, json={"ownLook": {}}).status_code == 200
