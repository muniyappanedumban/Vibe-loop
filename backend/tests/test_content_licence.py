"""L1421 content licensing terms (features.contentLicensing, OFF)."""
import pytest
from app.config_resolver import BASE
from tests.conftest import login

P = "p9"     # seeded, by usr_riya


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    return lambda: monkeypatch.setitem(BASE["features"], "contentLicensing", True)


@pytest.fixture()
def u1(client): return login(client, "u1@demo.vibeloop.app")


def test_off_by_default_and_every_post_starts_all_rights_reserved(client, riya):
    assert BASE["features"]["contentLicensing"] is False
    assert client.put(f"/posts/{P}/licence", headers=riya, json={"term": "credit"}).status_code == 404
    assert client.get("/licence-terms", headers=riya).status_code == 404
    r = client.get(f"/posts/{P}/licence", headers=riya)
    assert r.status_code == 200 and r.json()["term"] == "all-rights"


def test_the_author_picks_and_others_read_it(client, riya, u1, on):
    on()
    assert [t["id"] for t in client.get("/licence-terms", headers=riya).json()] == ["all-rights", "credit", "credit-no-money"]
    assert client.put(f"/posts/{P}/licence", headers=riya, json={"term": "credit"}).json()["term"] == "credit"
    assert client.get(f"/posts/{P}/licence", headers=u1).json()["name"] == "Reuse with credit"
    assert client.put(f"/posts/{P}/licence", headers=u1, json={"term": "all-rights"}).status_code == 403
    assert client.put(f"/posts/{P}/licence", headers=riya, json={"term": "made-up"}).status_code == 422
    assert client.get("/posts/nope/licence", headers=riya).status_code == 404


def test_staff_edit_the_list_and_all_rights_stays(client, riya, admin, on):
    on()
    base = client.get("/admin/licence-terms", headers=admin).json()["terms"]
    off = [{**t, "on": t["id"] != "credit"} for t in base]
    assert client.put("/admin/licence-terms", headers=admin, json={"terms": off, "reason": "pause credit reuse"}).status_code == 200
    assert "credit" not in [t["id"] for t in client.get("/licence-terms", headers=riya).json()]
    assert client.put(f"/posts/{P}/licence", headers=riya, json={"term": "credit"}).status_code == 422
    no_default = [t for t in base if t["id"] != "all-rights"]
    assert client.put("/admin/licence-terms", headers=admin, json={"terms": no_default, "reason": "try removing"}).status_code == 422
    bad = base + [{"id": "Bad Id", "name": "Bad", "text": "bad id here", "on": True}]
    assert client.put("/admin/licence-terms", headers=admin, json={"terms": bad, "reason": "bad id"}).status_code == 422
    assert client.put("/admin/licence-terms", headers=riya, json={"terms": base, "reason": "not staff"}).status_code in (401, 403)


def test_rewording_a_term_later_does_not_change_a_post_that_chose_it(client, riya, admin, on):
    on()
    client.put(f"/posts/{P}/licence", headers=riya, json={"term": "credit"})
    base = client.get("/admin/licence-terms", headers=admin).json()["terms"]
    new = [{**t, "text": "Now you may also sell it."} if t["id"] == "credit" else t for t in base]
    assert client.put("/admin/licence-terms", headers=admin, json={"terms": new, "reason": "reword credit"}).status_code == 200
    assert client.get(f"/posts/{P}/licence", headers=riya).json()["text"] == "You may reuse this if you name me and link to the post."
    assert next(t for t in client.get("/licence-terms", headers=riya).json() if t["id"] == "credit")["text"] == "Now you may also sell it."


def test_the_choice_goes_with_the_post_when_the_account_is_erased():
    from app.erase_extra import BY_POST
    assert "content_licence" in BY_POST
