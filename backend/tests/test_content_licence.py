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


@pytest.fixture()
def paid(monkeypatch, on):
    on(); monkeypatch.setitem(BASE["features"], "contentLicencePaid", True); monkeypatch.setattr("app.adult.is_known_adult", lambda u, *a: True)


W = {"pricePaise": 50_000, "note": "One year, one website, with my name", "days": 365}


def test_a_permission_with_a_price_needs_two_yeses_and_moves_no_money(client, riya, u1, admin, paid):
    from app import content_licence as C, models as M
    from app.db import SessionLocal
    url = f"/posts/{P}/licence-price"
    assert client.put(url, headers=riya, json=W).status_code == 422 and client.put(url, headers=riya, json={**W, "pricePaise": 0}).status_code == 200      # no most set: only free ones
    assert client.put("/admin/licence-price", headers=riya, json={"leastPaise": 0, "mostPaise": 1, "reason": "not staff"}).status_code in (401, 403)
    assert client.put("/admin/licence-price", headers=admin, json={"leastPaise": 10_000, "mostPaise": 100_000, "reason": "owner's limits"}).json()["mostPaise"] == 100_000
    assert client.put(url, headers=riya, json={**W, "pricePaise": 5}).status_code == 422 and client.put(url, headers=u1, json=W).status_code == 403
    assert client.put(url, headers=riya, json=W).json()["offer"]["pricePaise"] == 50_000
    seen = client.get(url, headers=u1).json()["offer"]; asks = f"/posts/{P}/licence-asks"
    assert client.post(asks, headers=u1, json={**seen, "pricePaise": 1, "use": "On my bakery website"}).status_code == 409      # only to the words on the screen
    assert client.post(asks, headers=riya, json={**seen, "use": "On my bakery website"}).status_code == 400
    a = client.post(asks, headers=u1, json={**seen, "use": "On my bakery website"}).json(); one = f"/licence-asks/{a['id']}"
    assert a["state"] == "asked" and client.post(asks, headers=u1, json={**seen, "use": "Pressed twice"}).json()["id"] == a["id"]
    assert client.post(f"{one}/yes", headers=u1).status_code == 409 and client.get(one, headers=admin).status_code == 404      # nobody says yes for the other, nobody else reads it
    y = client.post(f"{one}/yes", headers=riya).json(); assert y["state"] == "agreed" and y["until"] is None and "no money" in y["money"]
    client.put(url, headers=riya, json={**W, "pricePaise": 90_000}); assert client.get(one, headers=u1).json()["pricePaise"] == 50_000      # an agreement keeps its words
    assert client.post(f"{one}/paid", headers=u1).status_code == 409
    z = client.post(f"{one}/paid", headers=riya).json(); assert z["state"] == "active" and z["until"] and client.post(f"{one}/cancel", headers=riya).status_code == 409
    assert client.get("/admin/licence-price", headers=admin).json()["count"]["active"] >= 1
    with SessionLocal() as db:
        C.forget_person(db, "usr_riya"); db.commit(); v = db.get(M.KV, (C.DEAL, a["id"])).value; assert v["author"] is None and v["note"] == W["note"]
        assert C._view(db, db.get(M.KV, (C.DEAL, a["id"])), db.get(M.User, "u1"))["author"]["name"] == "Somebody who left"
        C.forget_person(db, "u1"); db.commit(); assert db.get(M.KV, (C.DEAL, a["id"])) is None


def test_permission_with_a_price_is_gone_while_off_but_the_record_stays_readable(client, riya, u1, monkeypatch, on):
    on(); assert BASE["features"]["contentLicencePaid"] is False
    assert client.get(f"/posts/{P}/licence-price", headers=u1).status_code == 404 and client.put(f"/posts/{P}/licence-price", headers=riya, json=W).status_code == 404
    assert client.get("/me/licence-asks", headers=riya).json() == {"on": False, "items": []}
