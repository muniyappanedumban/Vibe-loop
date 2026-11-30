"""Owner, 30 Nov: a switch for every section. The new ones are ON by default (as today); OFF refuses the section's own routes, and what undoes or clears stays open."""
import pytest
from tests.test_user_app import put

def off(client, admin, name): assert put(client, admin, "base", {"features": {name: False}}).status_code == 200

@pytest.mark.parametrize("name,method,path,body", [
    ("groupInvites", "get", "/me/group-invites", None), ("collabRequests", "get", "/me/collab-requests", None),
    ("discover", "get", "/trends/regional", None), ("recall", "get", "/me/recently-viewed", None)])
def test_on_by_default_and_off_refuses(client, riya, admin, name, method, path, body):
    assert getattr(client, method)(path, headers=riya).status_code == 200
    off(client, admin, name); r = getattr(client, method)(path, headers=riya); assert r.status_code == 404 and "switched off" in r.text
def test_what_undoes_stays_open(client, riya, admin):
    for n in ("recall", "postArchive", "groupInvites", "collabRequests"): off(client, admin, n)
    assert client.delete("/me/recently-viewed", headers=riya).status_code == 200
    assert client.get("/me/archive", headers=riya).status_code == 200
    assert client.post("/me/group-invites/nothing/decline", headers=riya).status_code == 404      # "no open invitation", not "switched off"
    assert "switched off" not in client.post("/me/group-invites/nothing/decline", headers=riya).text
    assert "switched off" not in client.post("/collab-requests/nothing", headers=riya, json={"accept": False}).text
    assert "switched off" in client.post("/collab-requests/nothing", headers=riya, json={"accept": True}).text
def test_archiving_new_posts_is_refused_when_off(client, riya, admin):
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "x"}).json()["id"]; off(client, admin, "postArchive")
    assert client.post(f"/posts/{pid}/archive", headers=riya).status_code == 404
def test_search_stays_when_discover_is_off(client, riya, admin):
    off(client, admin, "discover"); assert client.get("/search", params={"q": "chai"}, headers=riya).status_code == 200
def test_the_registry_knows_them():
    from app.feature_registry import META
    from app.config_resolver import BASE
    for n in ("groupInvites", "collabRequests", "discover", "recall", "postArchive"): assert n in META and BASE["features"][n] is True

def test_every_name_the_app_reads_is_there():
    from app.config_resolver import BASE
    names = "groupInvites collabRequests createHub feedPrefs library live loops nearby postArchive recall studioFx addonsHub brandEnquiry catalog earn insights keepers levelUp memeMaker posterMaker socOriginals discover".split()
    assert all(n in BASE["features"] for n in names) and BASE["features"]["nearby"] is False and all(BASE["features"][n] for n in names if n not in ("nearby", "live"))
