"""CAT10K M082 idea board: suggest, vote toggle, top/new, my ideas, staff status + merge, privacy of author, switches."""
from app import catalog10k as K
from app.db import SessionLocal
from tests.test_v6 import u

def test_idea_board(client, admin, riya):
    i = client.post("/ideas", headers=riya, json={"title": "Dark mode schedule", "body": "Switch at sunset", "module": "glow"}).json()
    assert i["votes"] == 1 and i["voted"] and i["author"] == "Riya" and "authorHandle" not in i
    a1 = u(client, "u1")
    j = client.post("/ideas", headers=a1, json={"title": "Sunset dark theme", "module": "glow"}).json()
    assert client.post(f"/ideas/{i['id']}/vote", headers=a1).json()["votes"] == 2
    assert client.post(f"/ideas/{i['id']}/vote", headers=a1).json()["votes"] == 1        # toggle off
    client.post(f"/ideas/{i['id']}/vote", headers=a1)
    assert [x["id"] for x in client.get("/ideas?sort=top", headers=a1).json()["items"]][:2] == [i["id"], j["id"]]
    assert client.post(f"/admin/ideas/{i['id']}/status", headers=riya, json={"status": "planned"}).status_code == 403
    assert client.post(f"/admin/ideas/{i['id']}/status", headers=admin, json={"status": "planned", "note": "Next release"}).json()["status"] == "planned"
    assert client.get("/me/ideas", headers=riya).json()["items"][0]["status"] == "planned"
    m = client.post(f"/admin/ideas/{j['id']}/merge", headers=admin, json={"into": i["id"]}).json(); assert m["votes"] == 2
    assert j["id"] not in [x["id"] for x in client.get("/ideas", headers=riya).json()["items"]]

def test_switch(client, riya):
    with SessionLocal() as db:
        st = K.state(db); K.set_switch(st, "M082", "glow", False); K.save(db, st); db.commit()
    assert client.post("/ideas", headers=riya, json={"title": "Anything at all", "module": "glow"}).status_code == 403
    assert client.post("/ideas", headers=riya, json={"title": "Hush idea works", "module": "hush"}).status_code == 200   # Hush still on

def test_screenshot_consent(client, admin, riya):
    from tests.test_v4 import upload, PNG
    shot = upload(client, riya, "s.png", PNG)["url"]
    assert client.post("/ideas", headers=riya, json={"title": "Bug on chat list", "screenshotUrl": shot}).status_code == 400   # no consent
    i = client.post("/ideas", headers=riya, json={"title": "Bug on chat list", "screenshotUrl": shot, "screenshotConsent": True}).json()
    assert i["hasScreenshot"] and "screenshot" not in i
    pub = client.get("/ideas?sort=new", headers=u(client, "u1")).json()["items"]
    assert all("screenshot" not in x and "hasScreenshot" not in x for x in pub)
    staff = next(x for x in client.get("/admin/ideas", headers=admin).json()["items"] if x["id"] == i["id"])
    assert staff["screenshot"]["url"] == shot and staff["screenshot"]["consentAt"]
