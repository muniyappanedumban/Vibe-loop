"""R67: the admin reads one person's layer, edits it as a draft, publishes with a reason; the person then gets the OFF."""
from app import config
import pytest


@pytest.fixture(autouse=True)
def _no_cache(monkeypatch): monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)


def test_read_draft_publish_for_one_person(client, admin, riya):
    assert client.get("/admin/config-person/usr_riya", headers=riya).status_code in (401, 403)
    assert client.get("/admin/config-person/nobody", headers=admin).status_code == 404
    r = client.get("/admin/config-person/usr_riya", headers=admin).json()
    assert r["exists"] is False and r["layer"] == {} and r["tag"] == "none"
    k = "user:usr_riya"
    assert client.put(f"/admin/config/{k}/draft", headers=admin, json={"features": {"echoes": True}}).status_code == 200     # a draft is only checked for shape
    assert client.put(f"/admin/config/{k}/draft", headers=admin, json={"theme": {}}).status_code == 400                       # a person's layer cannot restyle the app
    assert client.put(f"/admin/config/{k}/draft", headers=admin, json={"features": {"echoes": False}}).status_code == 200
    assert client.get("/admin/config-person/usr_riya", headers=admin).json()["exists"] is False                               # a draft is not live
    assert client.post(f"/admin/config/{k}/publish", headers=admin, json={"reason": "x"}).status_code == 422
    assert client.post(f"/admin/config/{k}/publish?was=none", headers=admin, json={"reason": "asked by the person"}).status_code == 200
    r = client.get("/admin/config-person/usr_riya", headers=admin).json()
    assert r["exists"] and r["layer"] == {"features": {"echoes": False}} and r["tag"] != "none"
    e = client.get("/admin/config/effective?userId=usr_riya&path=features.echoes", headers=admin).json()
    assert e["value"] is False and e["decidedBy"] == k
    assert client.post(f"/admin/config/{k}/publish?was=none", headers=admin, json={"reason": "again please"}).status_code == 404   # the draft was cleared
