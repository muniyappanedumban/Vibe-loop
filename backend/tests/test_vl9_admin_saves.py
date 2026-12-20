"""Admin check 20 Dec (vl9): a switch saved on the admin page reaches the server and the app, then OFF closes it again; a per-person OFF holds for that person only."""
from app import config
from app.cache import cache

PAGES = {"riskCases": "/admin/risk/cases", "devDocs": "/developers", "approvalFlows": "/admin/approvals/flows",
         "configPropagation": "/admin/config/propagation"}
TRAVEL = {"travel": True, "travelTickets": True, "travelPnr": True}


def save(client, admin, f):
    b = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    r = client.put("/admin/config/base", headers=admin, json={**b, "features": {**(b.get("features") or {}), **f}}); assert r.status_code == 200, r.text
    cache.clear()


def test_each_admin_switch_reaches_the_server(client, admin, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k, p in PAGES.items():
        save(client, admin, {k: True}); assert client.get(p, headers=admin).status_code == 200, k
        save(client, admin, {k: False}); assert client.get(p, headers=admin).status_code == 404, k


def test_travel_status_saved_on_and_off_for_one_person(client, admin, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setattr("app.adult.is_known_adult", lambda u: u is not None)      # travel is for adults
    save(client, admin, TRAVEL)
    assert client.get("/travel/pnr/1234567890", headers=riya).status_code == 200
    assert client.get("/app-config", headers=riya).json()["features"]["travelPnr"] is True            # the app reads the same answer
    k = "user:usr_riya"
    assert client.put(f"/admin/config/{k}/draft", headers=admin, json={"features": {"travelPnr": False}}).status_code == 200
    assert client.post(f"/admin/config/{k}/publish?was=none", headers=admin, json={"reason": "admin check"}).status_code == 200
    cache.clear(); assert client.get("/travel/pnr/1234567890", headers=riya).status_code == 404       # per-person OFF holds
    save(client, admin, {"travelPnr": False}); assert client.get("/travel/pnr/1234567890", headers=admin).status_code == 404
