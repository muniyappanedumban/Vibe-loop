from app.config_resolver import BASE
from tests.conftest import login


def test_switch_off_by_default(client, riya):
    assert BASE["features"]["socOriginals"] is False
    assert client.get("/fame", headers=riya).status_code == 404


def test_soc_originals(client, riya, admin, monkeypatch):
    monkeypatch.setitem(BASE["features"], "socOriginals", True)
    fan = login(client, "fan2@demo.vibeloop.app")
    rid = client.get("/me", headers=riya).json()["id"]
    # Secret Cheer: recipient never sees the sender
    assert client.post(f"/users/{rid}/cheer", headers=fan, json={"text": "x"}).status_code == 400
    assert client.post(f"/users/{rid}/cheer", headers=fan, json={"text": "Your chai videos make my mornings"}).json()["ok"] is True
    box = client.get("/me/cheers", headers=riya).json()
    assert box["items"][0]["text"].startswith("Your chai") and "from" not in box["items"][0]
    cid = box["items"][0]["id"]
    assert client.post(f"/me/cheers/{cid}/report", headers=riya).json() == {"ok": True}
    assert client.get("/me/cheers", headers=riya).json()["items"] == []
    assert client.get("/admin/cheers/reports", headers=admin).json()["items"][-1]["cheer"] == cid
    assert client.get("/admin/cheers/reports", headers=fan).status_code == 403
    client.put("/me/cheers", headers=riya, json={"on": False})
    assert client.post(f"/users/{rid}/cheer", headers=fan, json={"text": "again, thanks!"}).status_code == 403
    client.put("/me/cheers", headers=riya, json={"on": True})
    for i in range(4): client.post(f"/users/{rid}/cheer", headers=fan, json={"text": f"cheer number {i}"})
    assert client.post(f"/users/{rid}/cheer", headers=fan, json={"text": "one too many"}).status_code == 429
    # First 100 Club
    client.post(f"/edges/follow/{rid}", headers=fan)
    f = client.get(f"/users/{rid}/first100", headers=fan).json()
    assert f["youreIn"] is True and f["count"] >= 1
    # Color Day
    import time
    today = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 19800))
    assert client.put("/admin/colorday", headers=admin, json={"days": {today: {"name": "Teal", "hex": "zz"}}}).status_code == 400
    client.put("/admin/colorday", headers=admin, json={"days": {today: {"name": "Teal", "hex": "#008080"}}})
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "my teal day #colorday", "tags": ["colorday"]}).json()["id"]
    cd = client.get("/colorday", headers=fan).json()
    assert cd["color"] == {"name": "Teal", "hex": "#008080"} and pid in cd["posts"]
    # 60-Second Fame: someone with a recent public Drop and < 1000 followers
    fm = client.get("/fame", headers=fan).json()
    assert fm["creator"] is not None and fm["endsAt"] > 0
