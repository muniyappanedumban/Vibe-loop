"""Owner, 30 Nov: a switch for every section. The new ones are ON by default (as today); OFF refuses the section's own routes, and what undoes or clears stays open."""
import pytest
from tests.test_user_app import put

def off(client, admin, name): assert put(client, admin, "base", {"features": {name: False}}).status_code == 200

@pytest.mark.parametrize("name,method,path,body", [("discover", "get", "/trends/regional", None)])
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
    import app.main  # noqa: F401  (routes_brand_enquiry and routes_soc_originals register their own defaults)
    assert BASE["features"]["brandEnquiries"] is False and "brandEnquiry" not in BASE["features"]   # one name, the server's (owner audit b3)
    names = "groupInvites collabRequests createHub feedPrefs library live loops nearby postArchive recall studioFx addonsHub catalog earn insights keepers levelUp memeMaker posterMaker socOriginals discover".split()
    off = ("nearby", "live", "socOriginals", "library")   # library: V2 F021 ships OFF (R61, config_resolver BASE); socOriginals: its module defaults it OFF (Secret Cheer, First 100, Color Day, Fame); vibeloop1 30 Nov
    assert all(n in BASE["features"] for n in names) and BASE["features"]["nearby"] is False and BASE["features"]["socOriginals"] is False and BASE["features"]["library"] is False and all(BASE["features"][n] for n in names if n not in off)

@pytest.mark.parametrize("name,path", [("groupInvites", "/me/group-invites"), ("collabRequests", "/me/collab-requests"), ("recall", "/me/recently-viewed")])
def test_what_a_person_must_see_to_decline_or_clear_stays_readable(client, riya, admin, name, path):
    off(client, admin, name); assert client.get(path, headers=riya).status_code == 200      # vibeloop5's U1
def test_earn_is_off_with_payments_off(monkeypatch):
    from app import first_release as FR
    monkeypatch.setenv("NO_PAYMENTS", "1"); assert FR.overlay({"features": {"earn": True}})["features"]["earn"] is False
    monkeypatch.setenv("NO_PAYMENTS", "0"); assert FR.overlay({"features": {"earn": True}})["features"]["earn"] is True

@pytest.mark.parametrize("path,body", [("/me/earn/apply", {"features": ["tips"]}), ("/earn/gifts/send", {"to": "nobody", "giftId": "none"}), ("/me/earn/tiers", {"name": "Fans", "price": 4900}), ("/earn/memberships/join", {"tierId": "none"})])
def test_earn_off_refuses_new_earning(client, riya, admin, path, body):     # owner audit 30 Nov: switch honoured by the server too
    assert "switched off" not in client.post(path, headers=riya, json=body).text
    off(client, admin, "earn"); r = client.post(path, headers=riya, json=body)
    assert r.status_code == 404 and "switched off" in r.text
def test_earn_off_keeps_own_history_open(client, riya, admin):
    off(client, admin, "earn")
    for path in ("/me/earn/status", "/me/tips", "/me/gifts", "/me/memberships"): assert "switched off" not in client.get(path, headers=riya).text, path

def test_duet_caption_is_optional():     # owner 30 Nov: the video is the content; words are optional
    from app.routes_duet import DuetIn
    assert DuetIn(mediaUrl="/media/abc.mp4").text == ""
