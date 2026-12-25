from app.config_resolver import BASE
from app.cache import cache


def _on(mp):
    mp.setitem(BASE["features"], "staffBuild", True); cache.clear()


def test_off_by_default(client, admin):
    assert client.get("/me/build", headers=admin).status_code == 404


def test_staff_see_it_others_never(client, admin, riya, monkeypatch):
    _on(monkeypatch)
    r = client.get("/me/build", headers=admin)
    assert r.status_code == 200 and r.json()["environment"] in ("live", "test") and r.json()["server"]
    assert client.get("/me/build", headers=riya).status_code == 404
