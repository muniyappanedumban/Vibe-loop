"""vlq #349 V2 F003 LoopTrail + F011 Skill Journey."""
from tests.conftest import login
from tests.test_glow_discovery import _cfg

def _posts(c, h, n):
    return [c.post("/posts", json={"kind": "thought", "text": f"step {i}"}, headers=h).json()["id"] for i in range(n)]

def test_off_by_default(client, riya):
    assert client.post("/trails", json={"kind": "trail", "title": "Chai", "items": ["p9", "p9"]}, headers=riya).status_code == 403

def test_trail_resume_and_complete(client, admin, riya):
    _cfg(client, admin, loopTrails=True)
    ids = _posts(client, riya, 3)
    assert client.post("/trails", json={"kind": "trail", "title": "Chai trail", "items": ids[:1]}, headers=riya).status_code == 400   # min 2
    u5 = login(client, "u5@demo.vibeloop.app")
    assert client.post("/trails", json={"kind": "trail", "title": "Not mine", "items": ids}, headers=u5).status_code == 400       # others' Drops
    t = client.post("/trails", json={"kind": "trail", "title": "Chai trail", "items": ids}, headers=riya).json(); tid = t["id"]
    assert [p["id"] for p in client.get(f"/trails/{tid}", headers=u5).json()["items"]] == ids
    r = client.post(f"/trails/{tid}/progress", json={"postId": ids[0]}, headers=u5).json(); assert r["progress"] == {"position": 0, "done": 1, "completed": False}
    assert client.get("/me/trails", headers=u5).json()[0]["id"] == tid                       # resume list
    for i in ids[1:]: r = client.post(f"/trails/{tid}/progress", json={"postId": i}, headers=u5).json()
    assert r["progress"]["completed"] is True
    _cfg(client, admin, loopTrails=False)
    assert client.get("/me/trails", headers=u5).json()[0]["progress"]["completed"] is True  # OFF keeps progress
    assert client.post(f"/trails/{tid}/progress", json={"postId": ids[0]}, headers=u5).status_code == 403

def test_skill_categories_and_percent_rule(client, admin, riya):
    _cfg(client, admin, skillJourney=True)
    client.put("/admin/glow/trails", json={"completeRule": "percent", "percent": 50}, headers=admin)
    ids = _posts(client, riya, 4)
    assert client.post("/trails", json={"kind": "skill", "title": "Knife skills", "category": "Juggling", "items": ids}, headers=riya).status_code == 400
    t = client.post("/trails", json={"kind": "skill", "title": "Knife skills", "category": "Cooking", "items": ids}, headers=riya).json()
    assert t["note"] == "Progress only — not a certificate"
    u5 = login(client, "u5@demo.vibeloop.app")
    client.post(f"/trails/{t['id']}/progress", json={"postId": ids[0]}, headers=u5)
    assert client.post(f"/trails/{t['id']}/progress", json={"postId": ids[1]}, headers=u5).json()["progress"]["completed"] is True
    assert client.put("/admin/glow/trails", json={"percent": 5}, headers=admin).status_code == 400
