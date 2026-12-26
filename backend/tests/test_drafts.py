# Draftbox: server-synced drafts with version conflicts, limits and the admin switch.
from tests.conftest import login
from tests.test_v5 import set_features

def test_draft_sync_and_conflict(client, riya):
    a = client.put("/me/drafts/dr_test1", headers=riya, json={"kind": "post", "body": {"text": "half a thought", "mediaUrl": "file:///local.jpg", "lens": "warm"}, "device": "phone"}).json()
    assert a["version"] == 1 and a["title"] == "half a thought" and "mediaUrl" not in a["body"]     # local files never sync
    b = client.put("/me/drafts/dr_test1", headers=riya, json={"body": {"text": "half a thought, more"}, "baseVersion": 1, "device": "tablet"}).json(); assert b["version"] == 2
    stale = client.put("/me/drafts/dr_test1", headers=riya, json={"body": {"text": "old copy"}, "baseVersion": 1})
    assert stale.status_code == 409 and stale.json()["current"]["version"] == 2
    assert client.put("/me/drafts/dr_test1", headers=riya, json={"body": {"text": "mine wins"}, "baseVersion": 1, "force": True}).json()["version"] == 3
    items = client.get("/me/drafts", headers=riya).json()["items"]; assert items[0]["id"] == "dr_test1"
    other = login(client, "u1@demo.vibeloop.app")
    assert client.put("/me/drafts/dr_test1", headers=other, json={"body": {}}).status_code == 404
    gone = client.delete("/me/drafts/dr_test1", headers=other); assert gone.status_code == 404
    save = lambda t, v, **c: client.put("/me/drafts/dr_test1", headers=riya, json={"body": {"text": "", "lens": "warm"}, "baseVersion": v, "textChange": {"at": 0, "cut": 0, "put": "", "was": 0, **c}})      # only the change travels (Handy answers)
    r = save("", 3, at=5, cut=4, put="🙂 holds", was=9); assert r.status_code == 200 and r.json()["version"] == 4 and r.json()["body"] == {"text": "mine 🙂 holds", "lens": "warm"} and r.json()["title"] == "mine 🙂 holds"
    assert save("", 4, at=7, cut=5, put="wins", was=12).json()["body"]["text"] == "mine 🙂 wins"      # an emoji is one sign, as on the phone
    assert save("", 5, at=0, cut=0, put="x", was=99).status_code == 422 and save("", 5, at=9, cut=9, put="x", was=11).status_code == 422 and save("", 4, was=11).status_code == 409 and save("", 6, was=11).status_code == 422      # another text here: the phone sends all of it
    assert client.put("/me/drafts/dr_new9", headers=riya, json={"body": {"text": ""}, "textChange": {"at": 0, "cut": 0, "put": "x", "was": 0}}).status_code == 422
    gone = client.delete("/me/drafts/dr_test1", headers=riya); assert gone.json()["ok"]

def test_draft_limits_and_switch(client, riya, admin):
    assert client.put("/me/drafts/x", headers=riya, json={"body": {}}).status_code == 400            # bad id
    assert client.put("/me/drafts/dr_big", headers=riya, json={"body": {"text": "x" * 70000}}).status_code == 413
    r = client.put("/admin/config/base", headers=admin, json={"limits": {"maxDrafts": 1}}); assert r.status_code == 200, r.text
    assert client.put("/me/drafts/dr_one", headers=riya, json={"body": {"text": "1"}}).status_code == 200
    assert client.put("/me/drafts/dr_two", headers=riya, json={"body": {"text": "2"}}).status_code == 409
    set_features(client, admin, drafts=False)
    assert client.get("/me/drafts", headers=riya).status_code == 403


def test_a_studio_project_is_saved_and_opened_again(client, riya, monkeypatch):
    """R135 3: a draft of kind studio. Own clips only; an older app's Draftbox never shows one; off with the Studio switch."""
    from app import config, models as M
    from app.cache import cache
    from app.config_resolver import BASE
    from app.db import SessionLocal
    from tests.conftest import login
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    with SessionLocal() as db:
        for i, o in (("aaaaprojclip1", "usr_riya"), ("aaaaprojclip2", "u1")): db.add(M.MediaFile(id=i, owner_id=o, mime="video/mp4", size=1, kind="video", scan_status="clean"))
        db.commit()
    body = {"title": "Trip", "clips": [{"url": "/media/aaaaprojclip1.mp4", "start": 0, "end": 3}]}
    put = lambda b, h=riya, i="proj_1", k="studio", **x: client.put(f"/me/drafts/{i}", headers=h, json={"kind": k, "body": b, **x})
    assert put(body).status_code == 404                                                     # Studio is OFF
    monkeypatch.setitem(BASE["features"], "studioJobs", True); cache.clear()
    r = put(body); assert r.status_code == 200 and r.json()["title"] == "Trip", r.text
    assert put({**body, "title": "Trip 2"}, baseVersion=1).json()["version"] == 2 and put(body, baseVersion=1).status_code == 409     # changed on another phone
    got = client.get("/me/drafts?kind=studio", headers=riya).json()["items"]; assert got[0]["body"]["clips"][0]["end"] == 3 and got[0]["title"] == "Trip 2"
    assert not [d for d in client.get("/me/drafts", headers=riya).json()["items"] if d["kind"] == "studio"]
    assert put({"clips": [{"url": "/media/aaaaprojclip2.mp4"}]}, i="proj_2").status_code == 404 and put({"clips": [{"url": "file:///x.mp4"}]}, i="proj_2").status_code == 400
    assert put({"text": "x"}, k="post").status_code == 409                                    # a post never overwrites a project
    assert put(body, h=login(client, "u1@demo.vibeloop.app")).status_code == 404
    gone = client.delete("/me/drafts/proj_1", headers=riya); assert gone.status_code == 200 and not client.get("/me/drafts?kind=studio", headers=riya).json()["items"]


def test_a_draft_can_be_named_and_copied(client, riya, admin, monkeypatch):
    from app import config
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    assert BASE["features"]["draftsManage"] is False
    v = client.put("/me/drafts/dr_name1", headers=riya, json={"kind": "post", "body": {"text": "hello there"}}).json()["version"]
    assert client.patch("/me/drafts/dr_name1", headers=riya, json={"name": "Trip"}).status_code == 404      # off
    monkeypatch.setitem(BASE["features"], "draftsManage", True)
    d = client.patch("/me/drafts/dr_name1", headers=riya, json={"name": "  Trip  post "}).json(); assert d["title"] == "Trip post" and d["version"] == v
    d = client.put("/me/drafts/dr_name1", headers=riya, json={"kind": "post", "body": {"text": "changed"}, "baseVersion": v}).json()
    assert d["title"] == "Trip post" and d["body"]["text"] == "changed"      # writing on keeps the name
    c = client.post("/me/drafts/dr_name1/copy", headers=riya, json={}); assert c.status_code == 200, c.text
    c = c.json(); assert c["id"] != "dr_name1" and c["title"] == "Trip post (copy)" and c["body"]["text"] == "changed" and c["version"] == 1
    assert client.patch("/me/drafts/dr_name1", headers=riya, json={"name": ""}).json()["title"] == "changed"
    assert client.patch("/me/drafts/dr_name1", headers=admin, json={"name": "x"}).status_code == 404 and client.post("/me/drafts/dr_name1/copy", headers=admin).status_code == 404
    for i in ("dr_name1", c["id"]): client.delete(f"/me/drafts/{i}", headers=riya)


def test_one_draft_is_opened_by_itself_and_only_by_its_owner(client, riya, admin):
    client.put("/me/drafts/dr_solo", headers=riya, json={"body": {"text": "mine"}})
    one = client.get("/me/drafts/dr_solo", headers=riya); assert one.status_code == 200 and one.json()["body"]["text"] == "mine" and one.json()["version"] == 1
    assert client.get("/me/drafts/dr_none", headers=riya).status_code == 404 and client.get("/me/drafts/dr_solo", headers=login(client, "u1@demo.vibeloop.app")).status_code == 404
    set_features(client, admin, drafts=False)
    assert client.get("/me/drafts/dr_solo", headers=riya).status_code == 403
