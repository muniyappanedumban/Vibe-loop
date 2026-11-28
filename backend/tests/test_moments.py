# Moments (vlq #335): admin names, show time 1–60 s within the admin cap, replays once/one/many, Moods that end sooner.
from tests.test_v6 import u, upload_png

def test_moments_config_show_time_and_replays(client, riya, admin):
    c = client.get("/moments/config").json(); assert c["labelHush"] == "Moments" and c["labelGlow"] == "Sparks" and c["maxShowSec"] == 60 and c["manyMax"] == 5
    assert client.put("/admin/moments", headers=riya, json={}).status_code in (401, 403, 422)
    r = client.put("/admin/moments", headers=admin, json={"labelHush": "Moments", "labelGlow": "Sparks", "maxShowSec": 15, "defaultShowSec": 5, "replays": ["once", "one"], "manyMax": 3})
    assert r.status_code == 200, r.text
    a1 = u(client, "u1")
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"kind": "snap", "attachment": {"url": upload_png(client, riya)}, "showSec": 30}).status_code == 400   # over the cap
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"kind": "snap", "attachment": {"url": upload_png(client, riya)}, "replay": "many"}).status_code == 400  # turned off
    m = client.post("/conv/cv_u1/messages", headers=riya, json={"kind": "snap", "attachment": {"url": upload_png(client, riya)}, "showSec": 8, "replay": "one"}).json()
    o = client.post(f"/messages/{m['id']}/open", headers=a1).json(); assert o["showSec"] == 8 and o["replaysLeft"] == 1
    assert not next(x for x in client.get("/conv/cv_u1/messages", headers=a1).json() if x["id"] == m["id"])["opened"]   # one replay left
    assert client.post(f"/messages/{m['id']}/open", headers=a1).json()["replaysLeft"] == 0
    assert client.post(f"/messages/{m['id']}/open", headers=a1).status_code == 409
    d = client.post("/conv/cv_u1/messages", headers=riya, json={"kind": "snap", "attachment": {"url": upload_png(client, riya)}}).json()
    od = client.post(f"/messages/{d['id']}/open", headers=a1).json(); assert od["showSec"] == 5 and od["replaysLeft"] == 0   # default: once
    client.put("/admin/moments", headers=admin, json={"labelHush": "Moments", "labelGlow": "Sparks", "maxShowSec": 60, "defaultShowSec": 10, "replays": ["once", "one", "many"], "manyMax": 3})

def test_mood_can_end_sooner(client, riya):
    assert client.post("/status", headers=riya, json={"kind": "text", "text": "x", "hours": 500}).status_code == 422
    s = client.post("/status", headers=riya, json={"kind": "text", "text": "quick one", "hours": 2}).json()
    assert 1.9 * 3600_000 < s["expiresAt"] - s["at"] <= 2 * 3600_000
