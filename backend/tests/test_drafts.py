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
    assert client.delete("/me/drafts/dr_test1", headers=other).status_code == 404
    assert client.delete("/me/drafts/dr_test1", headers=riya).json()["ok"]

def test_draft_limits_and_switch(client, riya, admin):
    assert client.put("/me/drafts/x", headers=riya, json={"body": {}}).status_code == 400            # bad id
    assert client.put("/me/drafts/dr_big", headers=riya, json={"body": {"text": "x" * 70000}}).status_code == 413
    r = client.put("/admin/config/base", headers=admin, json={"limits": {"maxDrafts": 1}}); assert r.status_code == 200, r.text
    assert client.put("/me/drafts/dr_one", headers=riya, json={"body": {"text": "1"}}).status_code == 200
    assert client.put("/me/drafts/dr_two", headers=riya, json={"body": {"text": "2"}}).status_code == 409
    set_features(client, admin, drafts=False)
    assert client.get("/me/drafts", headers=riya).status_code == 403
