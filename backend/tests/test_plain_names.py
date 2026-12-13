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
