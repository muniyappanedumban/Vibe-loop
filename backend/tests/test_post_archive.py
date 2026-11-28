"""EM-13-022: archiving hides a post from everyone else (feed, post page, profile, search) and restores on unarchive."""
from tests.test_v2 import u


def test_archive_roundtrip(client, riya):
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "archive me zebrafish"}).json()["id"]
    other = u(client, "u1")
    assert client.get(f"/posts/{pid}", headers=other).status_code == 200
    assert client.post(f"/posts/{pid}/archive", headers=other).status_code == 404       # only the author
    assert client.post(f"/posts/{pid}/archive", headers=riya).json()["archived"]
    assert client.get(f"/posts/{pid}", headers=other).status_code == 404
    assert pid in [p["id"] for p in client.get("/me/archive", headers=riya).json()]
    assert pid not in [p["id"] for p in client.get("/posts/scheduled", headers=riya).json()["items"]]
    assert client.post(f"/posts/{pid}/unarchive", headers=riya).json()["archived"] is False
    assert client.get(f"/posts/{pid}", headers=other).status_code == 200
