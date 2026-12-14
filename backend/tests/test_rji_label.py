"""TRAVEL_14DEC item 8: the assistant's name, version, line and "what is new" come from admin; the release decides who sees the new words;
one step back; and a label never changes a switch or a model."""
import copy
from app.cache import cache
from app.config_resolver import BASE
from app import rji_label as L

NEW = {"name": "RAJI", "version": "1.1", "line": "Your personal agent, day and night", "whatsNew": ["Fills the easy ad form", "  ", "Reads your day"]}
def seen(client, h=None): return client.get("/app-config", headers=h or {}).json()["assistant"]

def test_defaults_and_staff_only(client, admin, riya):
    a = seen(client, riya); assert a == {**L.DEFAULT, "label": "RAJI 1.0"} and seen(client) == a      # signed out too
    assert client.get("/admin/raji/label", headers=riya).status_code == 403 and client.put("/admin/raji/label", headers=riya, json=NEW).status_code == 403
    for bad in ({**NEW, "name": ""}, {**NEW, "name": "<b>RAJI</b>"}, {**NEW, "version": "!!"}, {**NEW, "whatsNew": ["x" * 141]}):
        assert client.put("/admin/raji/label", headers=admin, json=bad).status_code == 422

def test_release_keep_and_back_change_words_only(client, admin, riya, monkeypatch):
    feats = copy.deepcopy({k: v for k, v in BASE["features"].items() if k != L.KEY}); models = client.get("/admin/rji/models", headers=admin).json()
    r = client.put("/admin/raji/label", headers=admin, json=NEW); assert r.status_code == 200, r.text
    assert r.json()["next"]["whatsNew"] == ["Fills the easy ad form", "Reads your day"] and r.json()["live"]["version"] == "1.0"
    assert seen(client, riya)["label"] == "RAJI 1.0"                                    # written, not released: nobody sees it
    monkeypatch.setitem(BASE["features"], L.KEY, True); cache.clear()                  # the release reaches this person
    assert seen(client, riya)["label"] == "RAJI 1.1" and seen(client, riya)["line"] == NEW["line"]
    monkeypatch.setitem(BASE["features"], L.KEY, False); cache.clear()                 # the registry takes it back: the old words, at once
    assert seen(client, riya)["label"] == "RAJI 1.0"
    assert client.post("/admin/raji/label/keep", headers=admin).json()["live"]["version"] == "1.1"
    assert seen(client, riya)["label"] == "RAJI 1.1" and seen(client)["label"] == "RAJI 1.1"      # kept: everyone, whatever the release says
    assert client.post("/admin/raji/label/keep", headers=admin).status_code == 409
    b = client.post("/admin/raji/label/back", headers=admin).json(); assert b["did"] == "went back one version" and b["live"]["version"] == "1.0"
    assert seen(client, riya)["label"] == "RAJI 1.0" and client.post("/admin/raji/label/back", headers=admin).status_code == 409
    assert {k: v for k, v in BASE["features"].items() if k != L.KEY} == feats and client.get("/admin/rji/models", headers=admin).json() == models


def test_saving_the_live_words_again_is_not_a_release(client, admin):
    live = client.get("/admin/raji/label", headers=admin).json()["live"]
    r = client.put("/admin/raji/label", headers=admin, json={**live, "version": "9.9"}); assert r.status_code == 200 and r.json()["next"]["version"] == "9.9"
    r = client.put("/admin/raji/label", headers=admin, json=live); assert r.status_code == 200 and r.json()["next"] is None      # put back: nothing is "being released"
