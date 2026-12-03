"""A Blink's photo that each person can open only so often: counted, never shown another way, and moderators can see a reported one."""
import pytest
from app import blink_limits as B, models as M
from app.db import SessionLocal

def test_a_blink_without_limits_is_posted_as_before(client, riya):
    r = client.post("/sparks", headers=riya, json={"text": "hello"}); assert r.status_code == 200 and "limit" not in r.json()

@pytest.fixture
def blink(client, riya, monkeypatch):
    """(id, plain address of the photo, headers of somebody else): Riya's Blink that can be opened three times for 5 seconds"""
    from app import config
    from app.cache import cache
    from tests.conftest import login
    from tests.test_v4 import upload
    from tests.test_chat_v7 import PNG
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(B.BASE["features"], "blinkLimits", True); cache.clear()
    url = upload(client, riya, "a.png", PNG)["url"]; r = client.post("/sparks", headers=riya, json={"mediaUrl": url, "views": 3, "showSec": 5}); assert r.status_code == 200, r.text
    assert r.json()["limit"] == {"views": 3, "sec": 5, "left": 3} and client.get(r.json()["mediaUrl"]).status_code == 200      # the author's own
    return r.json()["id"], url, login(client, "u4@demo.vibeloop.app")

def test_opens_as_often_as_allowed(client, riya, blink):
    sid, url, other = blink; got = [client.post(f"/sparks/{sid}/open", headers=other) for _ in range(4)]
    assert [g.status_code for g in got] == [200, 200, 200, 410] and [g.json()["left"] for g in got[:3]] == [2, 1, 0] and client.get(got[0].json()["mediaUrl"]).status_code == 200
    assert all(client.post(f"/sparks/{sid}/open", headers=riya).status_code == 200 for _ in range(5))      # the author isn't counted

def test_no_other_way_to_the_photo(client, riya, blink):
    sid, url, other = blink; assert client.get(url).status_code == 404 and client.get(url, headers=other).status_code == 404
    assert client.post("/me/highlights", headers=riya, json={"title": "keep", "sparkIds": [sid]}).status_code == 400
    with SessionLocal() as db: db.add(M.Edge(user_id="usr_riya", kind="block", target="u4")); db.commit()
    assert client.post(f"/sparks/{sid}/open", headers=other).status_code == 404

def test_refused_never_dropped(client, riya, blink, monkeypatch):
    new = lambda **k: client.post("/sparks", headers=riya, json={"text": "x", "views": 1, **k}).status_code   # noqa: E731
    assert new() == 422 and new(views=2) == 422 and new(mediaUrl=blink[1]) == 400      # no photo; not a limit; not a fresh upload
    monkeypatch.setitem(B.BASE["features"], "blinkLimits", False); __import__("app.cache", fromlist=["cache"]).cache.clear(); assert new(mediaUrl=blink[1]) == 403
    assert client.post(f"/sparks/{blink[0]}/open", headers=blink[2]).status_code == 200      # what is out can still be opened

def test_moderators_see_a_reported_one_only(client, riya, admin, blink):
    sid, url, other = blink; at = f"/admin/blink-limits/{sid}/file"; assert client.get(at, headers=admin).status_code == 404 and client.get(at, headers=other).status_code == 403
    with SessionLocal() as db: db.add(M.Ticket(code="BLIM1", reporter_id="u4", category="abuse", target_type="spark", target_id=sid)); db.commit()
    assert client.get(at, headers=admin).status_code == 200
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "media.case_view", M.Audit.detail.like(f"blink:{sid}%")).count() == 1
