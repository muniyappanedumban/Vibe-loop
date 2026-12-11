"""L744 (features.privateShareLinks, OFF): a post shared by a link that ends, counts its views and can be taken back; blocks hold."""
from app.config_resolver import BASE
from tests.conftest import login


def test_private_link_lifecycle(client, riya, monkeypatch):
    assert BASE["features"]["privateShareLinks"] is False
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "only by link", "audience": "circle"}).json()["id"]
    assert client.post(f"/posts/{pid}/private-links", headers=riya, json={"hours": 1}).status_code == 404
    monkeypatch.setitem(BASE["features"], "privateShareLinks", True)
    a, b = login(client, "u1@demo.vibeloop.app"), login(client, "u2@demo.vibeloop.app")
    assert client.post(f"/posts/{pid}/private-links", headers=a, json={"hours": 1}).status_code == 404       # not the author
    L = client.post(f"/posts/{pid}/private-links", headers=riya, json={"hours": 1, "maxViews": 1}).json()
    r = client.get(f"/private-links/{L['token']}", headers=a); assert r.status_code == 200 and r.json()["post"]["id"] == pid
    assert client.get(f"/private-links/{L['token']}", headers=b).status_code == 404                         # one view only
    assert client.get(f"/posts/{pid}/private-links", headers=riya).json()["links"][0]["views"] == 1
    L2 = client.post(f"/posts/{pid}/private-links", headers=riya, json={"hours": 2}).json()
    bid = client.get("/me", headers=b).json()["id"]
    client.post(f"/edges/block/{bid}", headers=riya)
    try: assert client.get(f"/private-links/{L2['token']}", headers=b).status_code == 404                  # blocked: same answer
    finally: client.post(f"/edges/block/{bid}", headers=riya, json={"on": False})
    assert client.delete(f"/posts/{pid}/private-links/{L2['token'][-6:]}", headers=riya).json() == {"ok": True}
    assert client.get(f"/private-links/{L2['token']}", headers=a).status_code == 404                        # taken back
    assert client.get("/private-links/not-a-real-token-xyz", headers=a).status_code == 404
