"""EM-13-111: tagging a collaborator asks them first; the label shows to others only after they accept."""
from tests.test_v2 import u


def test_collab_needs_consent(client, riya):
    a1 = u(client, "u1"); h1 = client.get("/me", headers=a1).json()["handle"]
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "collab drop", "collab": h1}).json()["id"]
    other = u(client, "u4")
    assert client.get(f"/posts/{pid}", headers=other).json()["collab"] is None          # pending: not shown
    reqs = client.get("/me/collab-requests", headers=a1).json(); assert reqs and reqs[0]["postId"] == pid
    assert client.post(f"/collab-requests/{pid}", headers=other, json={"accept": True}).status_code == 404
    assert client.post(f"/collab-requests/{pid}", headers=a1, json={"accept": True}).json()["status"] == "accepted"
    assert client.get(f"/posts/{pid}", headers=other).json()["collab"]


def test_decline_removes_tag(client, riya):
    a1 = u(client, "u1"); h1 = client.get("/me", headers=a1).json()["handle"]
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "collab drop 2", "collab": h1}).json()["id"]
    client.post(f"/collab-requests/{pid}", headers=a1, json={"accept": False})
    assert client.get(f"/posts/{pid}", headers=riya).json()["collab"] is None
