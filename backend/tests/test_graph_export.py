"""L1650 personal graph export (features.graphExport OFF): my followers and following as CSV."""
from app.config_resolver import BASE


def test_graph_csv(client, riya, admin, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    me = client.get("/me", headers=riya).json()["id"]; ad = client.get("/me", headers=admin).json()
    assert client.get("/me/graph", headers=riya).status_code == 404
    monkeypatch.setitem(BASE["features"], "graphExport", True)
    client.post(f"/edges/follow/{me}", headers=admin)
    r = client.get("/me/graph", headers=riya)
    assert r.status_code == 200 and r.json()["followers"] >= 1
    lines = r.json()["csv"].strip().split("\n")
    assert lines[0] == "handle,name,follows_you,you_follow"
    row = next(x for x in lines[1:] if ad["handle"].lstrip("@") in x)
    assert ",yes," in row
