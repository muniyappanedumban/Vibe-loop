"""Comment a word, get the link (commentLink, commentLinkAds), 16 Dec: OFF; once for each person; nobody who blocked, stopped or keeps strangers away; a checked link only."""
import pytest
from sqlalchemy import delete, select
from app import models as M, word_link as W
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login

SET = {"word": "apps", "answer": "Sent! Check your messages.", "message": "Here is the list", "url": "https://example.org/list"}

@pytest.fixture
def on(monkeypatch, dated):
    assert BASE["features"]["commentLink"] is False and BASE["features"]["commentLinkAds"] is False; monkeypatch.setitem(BASE["features"], "commentLink", True)
    with SessionLocal() as db: db.execute(delete(M.KV).where(M.KV.ns.in_([W.NS, W.SENT, W.STOP]))); db.commit()

@pytest.fixture
def kabir(client): return login(client, "u4@demo.vibeloop.app")

def ids(client, h): return client.get("/me", headers=h).json()["id"]
def post(uid):
    with SessionLocal() as db: p = M.Post(author_id=uid, kind="thought", text="Ten free tools"); db.add(p); db.commit(); return p.id
def got(a, b):
    with SessionLocal() as db: return [m for m in db.scalars(select(M.ChatMsg).where(M.ChatMsg.sender == a)) if (m.meta or {}).get("auto") == "word" and b in db.get(M.Conv, m.conv_id).members]

def test_word_is_a_word():
    assert W.says("Apps!", "apps") and W.says("send me APPS please", "Apps") and not W.says("wrapps", "apps") and not W.says("appstore", "apps")
    assert W.says("எனக்கு லட்டு வேண்டும்", "லட்டு") and not W.says("லட்டுகள்", "லட்டு")

def test_off_and_only_mine(client, riya, monkeypatch):
    p = post("u1"); assert client.put(f"/posts/{p}/word-link", headers=riya, json=SET).status_code == 404
    monkeypatch.setitem(BASE["features"], "commentLink", True); assert client.put(f"/posts/{p}/word-link", headers=riya, json=SET).status_code == 404

def test_links_are_checked(client, riya, on):
    p = post(ids(client, riya)); put = lambda **k: client.put(f"/posts/{p}/word-link", headers=riya, json={**SET, **k}).status_code  # noqa: E731
    assert put() == 200 and [put(url=x) for x in ("http://example.org", "https://1.2.3.4/a", "https://user@example.org/", "loopvib://open/DeleteAccount")] == [400] * 4 and put(word="two words") == 400

def test_once_for_each_person(client, riya, kabir, on):
    a, b = ids(client, riya), ids(client, kabir); p = post(a); assert client.put(f"/posts/{p}/word-link", headers=riya, json=SET).status_code == 200; n = len(got(a, b))
    say = lambda t: client.post(f"/posts/{p}/comments", headers=kabir, json={"text": t, "confirmed": True}).status_code  # noqa: E731
    assert say("nice") == 200 and len(got(a, b)) == n; assert say("Apps please") == 200; m = got(a, b); assert len(m) == n + 1 and m[-1].text.endswith(SET["url"])
    assert say("apps again") == 200 and len(got(a, b)) == n + 1
    with SessionLocal() as db: assert db.query(M.Comment).filter_by(post_id=p, by=a, text=SET["answer"]).count() == 1
    x = next(i for i in client.get("/me/word-links", headers=riya).json()["items"] if i["post"]["id"] == p); assert x["counts"] == {"words": 1, "sent": 1, "opened": 0}
    assert client.post(f"/word-links/{p}/opened", headers=kabir).status_code == 200 and client.post(f"/word-links/{p}/opened", headers=riya).status_code == 404
    with SessionLocal() as db: assert W.counts(db, p)["opened"] == 1; W.forget(db, b); db.commit(); assert W.counts(db, p)["words"] == 0

def test_stopped_follow_and_day_limit(client, riya, kabir, on, monkeypatch):
    a, b = ids(client, riya), ids(client, kabir); n = len(got(a, b)); say = lambda p: client.post(f"/posts/{p}/comments", headers=kabir, json={"text": "apps", "confirmed": True}).status_code  # noqa: E731
    put = lambda **k: (p := post(a), client.put(f"/posts/{p}/word-link", headers=riya, json={**SET, **k}))[0]  # noqa: E731
    assert client.put("/me/word-messages", headers=kabir, json={"from": a, "stop": True}).json()["people"][0]["id"] == a
    p = put(); assert say(p) == 200 and len(got(a, b)) == n
    with SessionLocal() as db: assert not db.query(M.Comment).filter_by(post_id=p, by=a).count()      # no "Sent!" when nothing was sent
    assert client.put("/me/word-messages", headers=kabir, json={"from": a, "stop": False}).json() == {"all": False, "people": []}
    with SessionLocal() as db: db.execute(delete(M.Edge).where(M.Edge.user_id == b, M.Edge.kind == "follow", M.Edge.target == a)); db.commit()
    p = put(follow=True); say(p); say(p); assert len(got(a, b)) == n
    with SessionLocal() as db:
        assert db.query(M.Notice).filter(M.Notice.user_id == b, M.Notice.title.like("Follow % to get the link")).count() == 1; db.add(M.Edge(user_id=b, kind="follow", target=a)); db.commit()
    say(p); assert len(got(a, b)) == n + 1
    monkeypatch.setattr(W, "per_day", lambda db, u: 1); say(put()); assert len(got(a, b)) == n + 1
    with SessionLocal() as db: db.execute(delete(M.Edge).where(M.Edge.user_id == b, M.Edge.kind == "follow", M.Edge.target == a)); db.commit()

def test_blocked_gets_nothing(client, riya, kabir, on):
    a, b = ids(client, riya), ids(client, kabir)
    with SessionLocal() as db:
        assert W._may(db, db.get(M.User, a), db.get(M.User, b)); db.add(M.Edge(user_id=b, kind="block", target=a)); db.flush(); assert not W._may(db, db.get(M.User, a), db.get(M.User, b)); db.rollback()

def test_the_goal_has_its_own_switch(client, on, monkeypatch):
    from app.routes_advertisers import _goals_off
    with SessionLocal() as db:
        assert "word_link" in _goals_off(db); [monkeypatch.setitem(BASE["features"], k, True) for k in ("commentLinkAds", "adsManager")]; db.info.clear(); assert "word_link" in _goals_off(db)      # the switch alone offers nothing
        from app import routes_advertisers as RA; was = RA.policy(db); monkeypatch.setattr(RA, "policy", lambda d: {**was, "goalsOn": ["word_link"]}); assert "word_link" not in _goals_off(db)
        with pytest.raises(Exception, match="First set the word"): W.need_set(db, "none", "u1")
        assert W.ad_counts(db, "none", "none") == {"words": 0, "sent": 0, "opened": 0}
