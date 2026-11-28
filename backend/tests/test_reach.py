"""EM-13-105: reach = distinct accounts that viewed a post (per post and across the period)."""
from tests.test_v2 import u


def test_reach_counts_people_not_views(client, riya):
    a, b = u(client, "u1"), u(client, "u4")
    p1 = client.post("/posts", headers=riya, json={"kind": "thought", "text": "reach one"}).json()["id"]
    p2 = client.post("/posts", headers=riya, json={"kind": "thought", "text": "reach two"}).json()["id"]
    for h, pid in ((a, p1), (a, p1), (b, p1), (a, p2)): client.post(f"/posts/{pid}/view", headers=h, json={})
    r = client.get("/me/creator/analytics?days=1", headers=riya).json()
    by = {x["id"]: x for x in r["topPosts"]}
    assert by[p1]["reach"] == 2 and by[p2]["reach"] == 1 and r["totals"]["reach"] >= 2
