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


def _tray_ids(c, h):
    r = c.get("/bootstrap", headers=h); assert r.status_code == 200, r.text
    return {s["id"] for s in r.json()["social"]["sparks"]}


def test_a_repost_never_stays_without_its_original(client, riya, on):
    """vibeloop8 LOW (a): when the author stops reposts, or the original goes, the repost Blink itself leaves the tray, not just its credit."""
    on("blinkReposts")
    sid = _blink(client, riya); zoya = login(client, U4)
    rid = client.post(f"/sparks/{sid}/repost", headers=zoya, json={}).json()["id"]
    assert rid in _tray_ids(client, zoya)
    client.put("/me/blink-reposts", headers=riya, json={"allow": False})
    try: assert rid not in _tray_ids(client, zoya)
    finally: client.put("/me/blink-reposts", headers=riya, json={"allow": True})
    assert rid in _tray_ids(client, zoya)
    with SessionLocal() as db: db.get(M.Spark, sid).expires_at = M.now_ms() - 1000; db.commit()
    assert rid not in _tray_ids(client, zoya)                      # the original expired: its reposts go with it


def test_blocked_either_way_no_repost_and_no_credit(client, riya, on):
    """vibeloop8 LOW (b): blocked_between."""
    on("blinkReposts")
    sid = _blink(client, riya); zoya = login(client, U4)
    rid = client.post(f"/sparks/{sid}/repost", headers=zoya, json={}).json()["id"]
    with SessionLocal() as db: db.add(M.Edge(user_id="usr_riya", kind="block", target="u4")); db.commit()
    try:
        assert client.get(f"/sparks/{sid}/repost-info", headers=zoya).json()["canRepost"] is False
        assert client.post(f"/sparks/{sid}/repost", headers=zoya, json={}).status_code == 404
        assert client.get(f"/sparks/{rid}/repost-of", headers=zoya).status_code == 404
        assert rid not in _tray_ids(client, zoya)
    finally:
        with SessionLocal() as db: db.query(M.Edge).filter(M.Edge.user_id == "usr_riya", M.Edge.kind == "block").delete(); db.commit()


def test_a_leaving_author_is_not_reposted_or_credited(client, riya, on):
    """vibeloop8 LOW (b): gone_for (an account waiting to be erased)."""
    on("blinkReposts")
    sid = _blink(client, riya); zoya = login(client, U4)
    rid = client.post(f"/sparks/{sid}/repost", headers=zoya, json={}).json()["id"]
    def leave(on_):
        with SessionLocal() as db:
            u = db.get(M.User, "usr_riya"); st = dict(u.settings or {})
            if on_: st["deleteAt"] = M.now_ms() + 86_400_000
            else: st.pop("deleteAt", None)
            u.settings = st; db.flush()
            from app.leaving import LIST
            if on_ and not db.get(M.KV, (LIST, "usr_riya")): db.add(M.KV(ns=LIST, key="usr_riya", value={"at": 1}))
            if not on_: db.query(M.KV).filter(M.KV.ns == LIST, M.KV.key == "usr_riya").delete()
            db.commit()
    leave(True)
    try:
        assert client.post(f"/sparks/{sid}/repost", headers=zoya, json={}).status_code == 404
        assert client.get(f"/sparks/{rid}/repost-of", headers=zoya).status_code == 404
        assert rid not in _tray_ids(client, zoya)
    finally: leave(False)


def test_a_repost_opened_by_id_is_404_without_its_original(client, riya, on, monkeypatch):
    """vibeloop1 follow-up: opening the repost Blink directly (view, reply, screenshot: live_spark) follows the same drop rule."""
    on("blinkReposts"); on("storyViewers")
    sid = _blink(client, riya); zoya = login(client, U4); me = login(client, "u5@demo.vibeloop.app")
    rid = client.post(f"/sparks/{sid}/repost", headers=zoya, json={}).json()["id"]
    assert client.post(f"/sparks/{rid}/view", headers=me).status_code == 200
    client.put("/me/blink-reposts", headers=riya, json={"allow": False})
    try: assert client.post(f"/sparks/{rid}/view", headers=me).status_code == 404
    finally: client.put("/me/blink-reposts", headers=riya, json={"allow": True})
    on("blinkReposts", False)
    assert client.post(f"/sparks/{rid}/view", headers=me).status_code == 404       # switch off: no repost is shown at all
    assert client.post(f"/sparks/{sid}/view", headers=me).status_code == 200       # an ordinary Blink is not affected


def test_bootstrap_carries_the_original_card_only_when_on(client, riya, on):
    """The agreed draw hook: a repost in the tray carries its ORIGINAL to draw; nothing while the switch is off."""
    on("blinkReposts")
    sid = _blink(client, riya); zoya = login(client, U4)
    rid = client.post(f"/sparks/{sid}/repost", headers=zoya, json={}).json()["id"]
    sp = {s["id"]: s for s in client.get("/bootstrap", headers=zoya).json()["social"]["sparks"]}
    assert sp[rid]["repost"]["id"] == sid and sp[rid]["repost"]["author"]["id"] == "usr_riya"
    assert "repost" not in sp.get(sid, {})
