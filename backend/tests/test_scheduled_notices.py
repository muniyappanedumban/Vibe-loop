"""Scheduled chat messages notify once, on release (app/scheduled_notices.py)."""
import threading
import pytest
from app import models as M, scheduled_notices as S
from app.db import SessionLocal

ME, HER = "usr_riya", "u1"


@pytest.fixture
def due(client):
    """Start marker in the past, and a helper adding a message that is due now."""
    with SessionLocal() as db:
        db.merge(M.KV(ns=S.NS, key=S.START, value={"at": M.now_ms() - 3_600_000})); db.commit()
    def add(conv="cv_u1", text="see you at 6", ago=1000, **kw):
        with SessionLocal() as db:
            t = M.now_ms() - ago
            m = M.ChatMsg(conv_id=conv, sender=ME, kind=kw.pop("kind", "text"), text=text, at=t, send_at=t, **kw)
            db.add(m); db.commit(); return m.id
    return add


def notices(uid, kind="message"):
    with SessionLocal() as db: return db.query(M.Notice).filter_by(user_id=uid, kind=kind, module="chat").count()


def run():
    with SessionLocal() as db: return S.release_due(db)


def test_notifies_once_and_never_again(due):
    before = notices(HER); due()
    assert run() == 1 and notices(HER) == before + 1
    assert run() == 0 and notices(HER) == before + 1 and notices(ME) == notices(ME)


def test_not_before_its_time(due):
    before = notices(HER); due(ago=-60_000)
    assert run() == 0 and notices(HER) == before


def test_first_deploy_does_not_announce_old_messages(client):
    with SessionLocal() as db:
        t = M.now_ms() - 5000
        db.add(M.ChatMsg(conv_id="cv_u1", sender=ME, kind="text", text="old", at=t, send_at=t)); db.commit()
    before = notices(HER)
    assert run() == 0 and run() == 0 and notices(HER) == before


def test_crash_before_commit_keeps_neither_then_exactly_one(due, monkeypatch):
    before = notices(HER); mid = due(); real = S._notify
    def boom(db, m, c, u):
        real(db, m, c, u); db.flush(); raise RuntimeError("worker died")
    monkeypatch.setattr(S, "_notify", boom)
    assert run() == 0 and notices(HER) == before
    with SessionLocal() as db: assert db.get(M.KV, (S.NS, mid)) is None        # the claim rolled back with the notice
    monkeypatch.setattr(S, "_notify", real)
    assert run() == 1 and notices(HER) == before + 1


def test_realtime_failure_after_commit_does_not_repeat(due, monkeypatch):
    from app import routes_chat
    def boom(*a, **k): raise RuntimeError("no redis")
    monkeypatch.setattr(routes_chat, "publish_msg", boom)
    before = notices(HER); due()
    assert run() == 1 and run() == 0 and notices(HER) == before + 1


def test_two_workers_race_one_notice(due):
    before = notices(HER); mid = due(); gate = threading.Barrier(2); got = []
    def worker():
        with SessionLocal() as db:
            gate.wait(); got.append(S.release_one(db, mid))
    ts = [threading.Thread(target=worker) for _ in range(2)]
    [t.start() for t in ts]; [t.join(20) for t in ts]
    assert sorted(got) == [False, True] and notices(HER) == before + 1


def _user(uid, **kv):
    with SessionLocal() as db:
        u = db.get(M.User, uid)
        for k, v in kv.items(): setattr(u, k, v)
        db.commit()


def _state(uid, conv="cv_u1", **kv):
    with SessionLocal() as db:
        c = db.get(M.Conv, conv); st = {k: dict(v) for k, v in (c.state or {}).items()}; st[uid] = {**st.get(uid, {}), **kv}; c.state = st; db.commit()


def _edge(a, b):
    with SessionLocal() as db: db.add(M.Edge(user_id=a, kind="block", target=b)); db.commit()


def _leave(uid, conv="cv_u1"):
    with SessionLocal() as db:
        c = db.get(M.Conv, conv); c.members = [i for i in c.members if i != uid]; db.commit()


CHANGES = {"they blocked me": lambda m: _edge(HER, ME), "I blocked them": lambda m: _edge(ME, HER), "muted": lambda m: _state(HER, muted=True),
           "request pending": lambda m: _state(HER, request=True), "they left": lambda m: _leave(HER), "I left": lambda m: _leave(ME),
           "I am suspended": lambda m: _user(ME, suspended=True), "they are suspended": lambda m: _user(HER, suspended=True)}


@pytest.mark.parametrize("why", CHANGES)
def test_rechecked_at_release(due, why):
    before = notices(HER); mid = due(); CHANGES[why](mid)
    assert run() == 1 and notices(HER) == before and run() == 0      # claimed, nobody told, not retried


@pytest.mark.parametrize("kw", [{"deleted": True}, {"expires_at": 1}])
def test_deleted_or_expired_tells_nobody(due, kw):
    before = notices(HER); due(**kw)
    assert run() == 1 and notices(HER) == before


def test_sealed_text_never_in_the_notice(due):
    due(text="[encrypted]", enc={"v": 3, "megolm": {}}); run()
    with SessionLocal() as db:
        n = db.query(M.Notice).filter_by(user_id=HER, kind="message", module="chat").order_by(M.Notice.at.desc()).first()
        assert n.body == "New message"


def test_group_mentions_only(due):
    with SessionLocal() as db: h = db.get(M.User, "u6").handle
    a, b = notices("u6", "mention"), notices("u1", "mention"); m = notices("u1")
    due(conv="cv_weekend", text=f"plan for {h}")
    assert run() == 1 and notices("u6", "mention") == a + 1 and notices("u1", "mention") == b and notices("u1") == m
