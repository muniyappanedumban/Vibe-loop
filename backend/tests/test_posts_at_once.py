"""Posts and lives: two people (or two phones) at the same moment, lost connections, and what was deleted stays deleted."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.test_live import on, person
pytestmark = pytest.mark.usefixtures("dated")


def _post(pid, **kw):
    with SessionLocal() as db: db.add(M.Post(**{"id": pid, "author_id": "usr_riya", "kind": "thought", "text": "hello", "audience": "public", **kw})); db.commit()
    return pid


def test_two_votes_at_once_both_count(client):
    from app import routes_micro as R
    pid = _post("pa_vote", poll={"q": "?", "options": [{"text": "a", "votes": 0}, {"text": "b", "votes": 0}], "voters": {}})
    with SessionLocal() as a, SessionLocal() as b:
        b.get(M.Post, pid)                                    # the second one read the poll before the first vote
        R.vote(pid, R.VoteIn(option=0), a.get(M.User, "u1"), a); R.vote(pid, R.VoteIn(option=1), b.get(M.User, "u2"), b)
    with SessionLocal() as db: p = db.get(M.Post, pid).poll; assert [o["votes"] for o in p["options"]] == [1, 1] and p["voters"] == {"u1": 0, "u2": 1}


def test_a_like_says_what_it_means_and_shares_add_up(client, riya):
    from app import main
    pid = _post("pa_like", author_id="u1")
    def likes():
        with SessionLocal() as db: return db.query(M.PostReaction).filter_by(post_id=pid).count()
    for _ in range(2): assert client.post(f"/posts/{pid}/react", headers=riya, json={"key": "heart", "on": True}).status_code == 200      # two phones, or sent again
    assert likes() == 1
    for _ in range(2): assert client.post(f"/posts/{pid}/react", headers=riya, json={"key": "heart", "on": False}).status_code == 200
    assert likes() == 0
    client.post(f"/posts/{pid}/react", headers=riya, json={"key": "heart"}); assert likes() == 1                                          # older apps: a tap is the opposite
    client.post(f"/posts/{pid}/react", headers=riya, json={"key": "heart"}); assert likes() == 0
    with SessionLocal() as a, SessionLocal() as b:
        b.get(M.Post, pid); main.share(pid, None, a.get(M.User, "usr_riya"), a); main.share(pid, None, b.get(M.User, "u2"), b)
    with SessionLocal() as db: assert db.get(M.Post, pid).shares == 2


def test_an_appeal_does_not_bring_back_what_the_author_deleted(client, riya):
    from app.routes_archive import bring_back
    for pid, deleted in (("pa_gone", True), ("pa_back", False)):
        _post(pid, hidden=True)
        if deleted: assert client.delete(f"/posts/{pid}", headers=riya).status_code == 200
        with SessionLocal() as db: bring_back(db, db.get(M.Post, pid)); db.commit(); assert db.get(M.Post, pid).hidden is deleted


def test_a_broken_planned_post_does_not_hold_up_the_others(client, monkeypatch):
    from app import routes_schedule as S
    _post("pa_bad", publish_at=1); _post("pa_ok", publish_at=1, text="hi @u1x"); told = []
    real = S.publish_files
    def files(db, p):
        if p.id == "pa_bad": raise RuntimeError("broken")
        real(db, p)
    monkeypatch.setattr(S, "publish_files", files); monkeypatch.setattr("app.social_notify.mentions", lambda db, text, u, p, where, skip=None: told.append((p.id, u.id)))
    with SessionLocal() as db: assert S.publish_due(db) == 1
    with SessionLocal() as db: assert db.get(M.Post, "pa_ok").publish_at is None and db.get(M.Post, "pa_bad").publish_at > M.now_ms()
    assert told == [("pa_ok", "usr_riya")]      # the people it names are told when it opens
    with SessionLocal() as db: db.get(M.Post, "pa_bad").hidden = True; db.commit()


def test_a_live_without_its_host_ends_and_a_stop_stays_a_stop(client, admin, riya, monkeypatch):
    from app import routes_live as L
    on(client, admin); monkeypatch.setattr(L, "close_room", lambda cfg, room: True)
    lid = client.post("/live", json={"title": "Lost host"}, headers=riya).json()["id"]
    with SessionLocal() as db: db.get(M.LiveEvent, lid).started_at -= L.HOST_GONE_MS * 2; db.commit()
    with SessionLocal() as db: assert L.sweep(db) == 0                    # an older app that never says it is there: not after 3 minutes
    assert client.post(f"/live/{lid}/viewers", json={}, headers=riya).json()["status"] == "live"
    with SessionLocal() as db: assert L.sweep(db) == 0                    # the host is there
    with SessionLocal() as db: db.get(M.KV, ("live_beat", lid)).value = {"at": 1}; db.commit()
    with SessionLocal() as db: assert L.sweep(db) == 1 and db.get(M.LiveEvent, lid).status == "ended" and db.get(M.KV, ("live_beat", lid)) is None
    two = client.post("/live", json={"title": "Next one"}, headers=riya).json()["id"]      # not "already live" for ever
    with SessionLocal() as db:
        db.get(M.LiveEvent, two)                                          # the host's request read it as live
        assert client.post(f"/admin/live/{two}/stop", json={"reason": "unsafe content"}, headers=admin).status_code == 200
        assert L.end(two, db.get(M.User, "usr_riya"), db)["status"] == "stopped"


def test_two_people_start_a_group_call_at_once(client):
    import threading
    from app import group_calls as G
    from app.models_group_calls import GroupCall
    with SessionLocal() as db: c = M.Conv(title="g", group=True, members=["usr_riya", "u1"]); db.add(c); db.commit(); cid = c.id
    import app.calls as K
    real, K.may_start = K.may_start, lambda *a, **k: True; out = []
    def go(uid):
        with SessionLocal() as db: out.append(G.handle(db, db.get(M.User, uid), "call.group.start", {"convId": cid, "media": "audio"})["type"])
    try:
        ts = [threading.Thread(target=go, args=(x,)) for x in ("usr_riya", "u1")]; [t.start() for t in ts]; [t.join(20) for t in ts]
    finally: K.may_start = real
    assert sorted(out) == ["call.group.exists", "call.group.state"]
    with SessionLocal() as db: assert db.query(GroupCall).filter_by(conv_id=cid).count() == 1
