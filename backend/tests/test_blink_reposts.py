"""R187 section 21: repost a Blink (features.blinkReposts, OFF). Only a public Blink; never close friends, chosen people,
a private account's, or an expired one; the original is always credited; the author can turn reposts of their Blinks off."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.conftest import login

U4 = "u4@demo.vibeloop.app"


@pytest.fixture
def on(monkeypatch):
    from app import config
    from app.cache import cache
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    def set_(k, v=True): monkeypatch.setitem(BASE["features"], k, v); cache.clear()
    return set_


def _blink(c, h, close=False, text="a blink"):
    r = c.post("/sparks", headers=h, json={"hue": 200, "text": text, "hours": 24, "close": close}); assert r.status_code == 200, r.text
    return r.json()["id"]


def test_off_by_default(client, riya):
    sid = _blink(client, riya); zoya = login(client, U4)
    assert client.post(f"/sparks/{sid}/repost", headers=zoya, json={}).status_code == 403


def test_a_public_blink_is_reposted_and_the_original_is_credited(client, riya, on):
    on("blinkReposts")
    sid = _blink(client, riya); zoya = login(client, U4)
    assert client.get(f"/sparks/{sid}/repost-info", headers=zoya).json()["canRepost"] is True
    r = client.post(f"/sparks/{sid}/repost", headers=zoya, json={"text": "look"}); assert r.status_code == 200, r.text
    assert r.json()["repostOf"] == sid
    of = client.get(f"/sparks/{r.json()['id']}/repost-of", headers=zoya); assert of.status_code == 200, of.text
    assert of.json()["blink"]["id"] == sid and of.json()["author"]["id"] == "usr_riya"     # credited to its author
    # a repost of the repost points at the original
    me = login(client, "u5@demo.vibeloop.app")
    r2 = client.post(f"/sparks/{r.json()['id']}/repost", headers=me, json={}); assert r2.status_code == 200, r2.text
    assert r2.json()["repostOf"] == sid


def test_never_close_friends_own_or_expired(client, riya, on):
    on("blinkReposts")
    zoya = login(client, U4)
    close = _blink(client, riya, close=True)
    assert client.post(f"/sparks/{close}/repost", headers=zoya, json={}).status_code == 404
    own = _blink(client, riya)
    assert client.post(f"/sparks/{own}/repost", headers=riya, json={}).status_code == 400
    old = _blink(client, riya)
    with SessionLocal() as db: db.get(M.Spark, old).expires_at = M.now_ms() - 1000; db.commit()
    assert client.post(f"/sparks/{old}/repost", headers=zoya, json={}).status_code == 404


def test_the_author_can_turn_reposts_off_and_that_hides_existing_reposts(client, riya, on):
    on("blinkReposts")
    sid = _blink(client, riya); zoya = login(client, U4)
    rid = client.post(f"/sparks/{sid}/repost", headers=zoya, json={}).json()["id"]
    assert client.put("/me/blink-reposts", headers=riya, json={"allow": False}).json() == {"allow": False}
    assert client.post(f"/sparks/{sid}/repost", headers=zoya, json={}).status_code == 404
    assert client.get(f"/sparks/{rid}/repost-of", headers=zoya).status_code == 404     # checked every time it is shown
    assert client.put("/me/blink-reposts", headers=riya, json={"allow": True}).json() == {"allow": True}
    assert client.get(f"/sparks/{rid}/repost-of", headers=zoya).status_code == 200


def test_a_private_accounts_blink_is_never_reposted(client, riya, on):
    on("blinkReposts")
    sid = _blink(client, riya); zoya = login(client, U4)
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "social_private": True}; db.commit()
    assert client.post(f"/sparks/{sid}/repost", headers=zoya, json={}).status_code == 404


def test_switch_registered_off():
    from app.config_resolver import BASE
    from app.feature_registry import META
    assert BASE["features"]["blinkReposts"] is False and META["blinkReposts"][1] == "vibeloop7"
