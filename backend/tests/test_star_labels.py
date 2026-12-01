"""Curated #025: private labels on starred messages."""
from tests.test_v6 import u


def test_star_labels(client, riya):
    mid = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "dal recipe"}).json()["id"]
    assert client.put(f"/messages/{mid}/star-label", headers=riya, json={"label": "Recipes"}).status_code == 409  # star first
    client.post(f"/messages/{mid}/star", headers=riya)
    assert client.put(f"/messages/{mid}/star-label", headers=riya, json={"label": "  Recipes  "}).json()["starLabel"] == "Recipes"
    other = u(client, "u1")  # the other member doesn't see my label
    assert next(m for m in client.get("/conv/cv_u1/messages", headers=other).json() if m["id"] == mid)["starLabel"] is None
    assert client.put(f"/messages/{mid}/star-label", headers=riya, json={"label": None}).json()["starLabel"] is None
    assert client.put(f"/messages/{mid}/star-label", headers=u(client, "u2"), json={"label": "x"}).status_code in (403, 404)
