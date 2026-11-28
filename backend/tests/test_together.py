"""EM-14-013 Together: share a Save Stack collection with friends; they can add/remove posts; strangers can't."""
from tests.test_v2 import u


def test_shared_collection(client, riya):
    c = client.post("/collections", headers=riya, json={"name": "Goa trip"}).json()
    friend = next(x for x in ("u1", "u2", "u3", "u4", "u5", "u6") if client.post(f"/collections/{c['id']}/members", headers=riya, json={"userId": x}).status_code == 200)
    uf = u(client, friend)
    mine = [x for x in client.get("/collections", headers=uf).json() if x["id"] == c["id"]]
    assert mine and mine[0]["mine"] is False and mine[0]["shared"]
    pid = client.post("/posts", headers=uf, json={"kind": "thought", "text": "beach shack list"}).json()["id"]
    assert client.post(f"/collections/{c['id']}/items", headers=uf, json={"postId": pid}).json()["count"] == 1
    stranger = next(x for x in ("u1", "u2", "u3", "u4", "u5", "u6") if x != friend and client.post(f"/collections/{c['id']}/members", headers=riya, json={"userId": x}).status_code == 400) if True else None
    if stranger:
        assert client.post(f"/collections/{c['id']}/items", headers=u(client, stranger), json={"postId": pid}).status_code == 404
    assert client.delete(f"/collections/{c['id']}/members/{friend}", headers=uf).json() == {"left": True}
    assert client.post(f"/collections/{c['id']}/items", headers=uf, json={"postId": pid}).status_code == 404
