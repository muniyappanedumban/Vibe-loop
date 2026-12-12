"""Item 30 Creator Bridge (features.creatorBridge OFF): several creators on one Drop, each accepts first, anyone can leave."""
from app.config_resolver import BASE
from tests.conftest import login


def test_bridge(client, riya, admin, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "made together"}).json()["id"]
    ad = client.get("/me", headers=admin).json()
    assert client.put(f"/posts/{pid}/bridge", headers=riya, json={"handles": [ad["handle"]]}).status_code == 403
    assert client.get("/me/bridge-requests", headers=admin).status_code == 200          # open while off
    monkeypatch.setitem(BASE["features"], "creatorBridge", True)
    assert client.put(f"/posts/{pid}/bridge", headers=admin, json={"handles": []}).status_code == 403   # not the author
    assert client.put(f"/posts/{pid}/bridge", headers=riya, json={"handles": ["@nobody_here_x"]}).status_code == 404
    r = client.put(f"/posts/{pid}/bridge", headers=riya, json={"handles": [ad["handle"]]}).json()
    assert r["creators"] == [] and [x["id"] for x in r["asked"]] == [ad["id"]]
    assert client.get(f"/posts/{pid}/bridge", headers=admin).json()["creators"] == []    # not shown before yes
    assert [x["postId"] for x in client.get("/me/bridge-requests", headers=admin).json()] == [pid]
    assert client.post(f"/bridge-requests/{pid}", headers=admin, json={"accept": True}).json()["status"] == "accepted"
    assert [x["id"] for x in client.get(f"/posts/{pid}/bridge", headers=admin).json()["creators"]] == [ad["id"]]
    assert client.get("/me/bridge-requests", headers=admin).json() == []
    assert client.delete(f"/posts/{pid}/bridge/me", headers=admin).json()["ok"] is True
    assert client.get(f"/posts/{pid}/bridge", headers=riya).json()["creators"] == []
    client.put(f"/posts/{pid}/bridge", headers=riya, json={"handles": [ad["handle"]]})
    assert client.post(f"/bridge-requests/{pid}", headers=admin, json={"accept": False}).json()["status"] == "declined"
    assert client.get(f"/posts/{pid}/bridge", headers=riya).json()["asked"] == []
