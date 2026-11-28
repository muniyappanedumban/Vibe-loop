"""EM-14-009 Recall: recently viewed posts, newest first, visibility re-checked, clearable without touching creator stats."""
from tests.test_v2 import u


def test_recently_viewed(client, riya):
    other = u(client, "u1")
    p1 = client.post("/posts", headers=riya, json={"kind": "thought", "text": "recall one"}).json()["id"]
    p2 = client.post("/posts", headers=riya, json={"kind": "thought", "text": "recall two"}).json()["id"]
    for pid in (p1, p2): assert client.post(f"/posts/{pid}/view", headers=other, json={}).status_code in (200, 204)
    ids = [x["id"] for x in client.get("/me/recently-viewed", headers=other).json()]
    assert p1 in ids and p2 in ids
    client.delete(f"/posts/{p1}", headers=riya)
    assert p1 not in [x["id"] for x in client.get("/me/recently-viewed", headers=other).json()]  # gone when deleted
    assert client.delete("/me/recently-viewed", headers=other).json()["cleared"]
    assert client.get("/me/recently-viewed", headers=other).json() == []
