"""City/state launch checklist: OFF answers 404; staff tick steps (who/when kept, audited); ready only when all are ticked; switches nothing on."""
from app.config_resolver import BASE
from app.cache import cache


def test_place_launch(client, admin, monkeypatch):
    assert client.get("/admin/place-launch", headers=admin).status_code == 404
    monkeypatch.setitem(BASE["features"], "placeLaunch", True); cache.clear()
    r = client.get("/admin/place-launch", headers=admin).json(); steps = list(r["steps"])
    assert r["places"] == [] and len(steps) == 8
    for s in steps[:-1]:
        x = client.put("/admin/place-launch/Coimbatore", json={"step": s, "done": True}, headers=admin).json()
    assert x["done"] == 7 and not x["ready"]
    x = client.put("/admin/place-launch/Coimbatore", json={"step": steps[-1], "done": True, "note": "ok"}, headers=admin).json()
    assert x["ready"] and x["steps"][-1]["by"]
    assert client.put("/admin/place-launch/Coimbatore", json={"step": "nope", "done": True}, headers=admin).status_code == 422
    assert client.put("/admin/place-launch/%3Cx%3E", json={"step": "zones", "done": True}, headers=admin).status_code == 422
    assert [p["place"] for p in client.get("/admin/place-launch", headers=admin).json()["places"]] == ["Coimbatore"]
    gone = client.delete("/admin/place-launch/Coimbatore", headers=admin); assert gone.json()["ok"]


def test_place_launch_staff_only(client, monkeypatch):
    from tests.conftest import login
    monkeypatch.setitem(BASE["features"], "placeLaunch", True); cache.clear()
    u = login(client, "riya@vibeloop.app")      # an ordinary member
    assert client.get("/admin/place-launch", headers=u).status_code in (401, 403)
