"""My buttons (owner 20 Dec): each person hides buttons they never use; OFF by default; must-haves never go off; the app gets one merged table."""
from app.cache import cache
from app.config_resolver import BASE


def test_off_by_default(client, riya):
    assert client.get("/me/buttons", headers=riya).status_code == 404


def test_hide_show_and_must_haves(client, riya, admin, monkeypatch):
    monkeypatch.setitem(BASE["features"], "myButtons", True); cache.clear()
    assert client.put("/me/buttons", headers=riya, json={"screen": "Profile", "words": "Report", "on": False}).status_code == 422      # safety stays
    assert client.put("/me/buttons", headers=riya, json={"screen": "Profile", "words": "Share profile", "on": False}).json()["off"] == {"Profile": {"Share profile": False}}
    assert client.get("/app-config", headers=riya).json()["buttons"]["Profile"]["Share profile"] is False
    assert "Profile" not in (client.get("/app-config", headers=admin).json().get("buttons") or {})      # only hers
    assert client.put("/me/buttons", headers=riya, json={"screen": "Profile", "words": "Share profile", "on": True}).json()["off"] == {}
    monkeypatch.setitem(BASE["features"], "myButtons", False); cache.clear()
    assert client.get("/me/buttons", headers=riya).status_code == 404


def test_search_never_offers_a_must_have(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "myButtons", True); cache.clear()
    from app import button_rules as B
    r = client.get("/me/buttons?q=re", headers=riya).json()["found"]
    assert r and len(r) <= 40 and not any(B.must_have(x["screen"], x["words"]) for x in r)
