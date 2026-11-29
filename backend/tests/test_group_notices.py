"""Group message pushes: one per window, text-free, exact after opening, and off by default."""
import pytest
from app import group_notices as G, models as M, push, realtime as R
from app.db import SessionLocal
from tests.conftest import login
from tests.test_v5 import set_features
from tests.test_v6 import expo  # noqa: F401

CV, ME, A, B = "cv_weekend", "usr_riya", "u1", "u4"
push.SYNC = True


@pytest.fixture
def on(client, admin, expo, monkeypatch):  # noqa: F811
    set_features(client, admin, groupMessagePush=True)
    monkeypatch.setattr(R.hub, "online", lambda uid: False)
    with SessionLocal() as db:
        for x in (A, B): db.add(M.PushToken(token=f"ExponentPushToken[{x}]", user_id=x, platform="ios", provider="expo"))
        for x in (A, B): u = db.get(M.User, x); u.settings = {}
        db.commit()
    return expo


def say(client, riya, text="secret words"):
    r = client.post(f"/conv/{CV}/messages", headers=riya, json={"text": text}); assert r.status_code == 200, r.text; return r.json()["id"]


def got(expo, uid): return [m["json"][0] for m in expo if m["json"][0]["to"] == f"ExponentPushToken[{uid}]"]  # noqa: F811


def row(uid):
    with SessionLocal() as db: r = db.get(M.KV, (G.NS, G.key(uid, CV))); return r and {**G.EMPTY, **r.value}


def state(uid, **kv):
    from app.routes_chat import set_state
    with SessionLocal() as db: c = db.get(M.Conv, CV); set_state(c, uid, **kv); db.commit()


def expire(uid):
    with SessionLocal() as db: r = db.get(M.KV, (G.NS, G.key(uid, CV))); r.value = {**r.value, "until": 0}; db.commit()


def hdr(client, uid): return login(client, f"{uid}@demo.vibeloop.app")


def test_off_by_default(client, riya, expo):  # noqa: F811
    with SessionLocal() as db: db.add(M.PushToken(token="ExponentPushToken[u1]", user_id=A, platform="ios", provider="expo")); db.commit()
    say(client, riya); assert not got(expo, A) and row(A) is None


def test_one_push_per_window_then_a_count(client, riya, on):
    for _ in range(4): say(client, riya)
    assert [p["body"] for p in got(on, A)] == ["1 new message"] and row(A)["count"] == 4
    expire(A); say(client, riya); assert [p["body"] for p in got(on, A)][1:] == ["5 new messages"]


def test_no_text_anywhere_in_the_push(client, riya, on):
    say(client, riya); p = got(on, A); assert p and "secret" not in str(p) and p[0]["data"]["params"] == {"id": CV, "group": True}


def test_sender_gets_nothing_and_no_notice_rows(client, riya, on):
    with SessionLocal() as db: n = db.query(M.Notice).count()
    say(client, riya); assert row(ME) is None
    with SessionLocal() as db: assert db.query(M.Notice).count() == n


@pytest.mark.parametrize("why", ["muted", "request", "blocked by me", "blocked by them", "suspended", "hush groups off", "mention only"])
def test_not_told_while_others_are(client, riya, on, why):
    with SessionLocal() as db:
        u = db.get(M.User, A)
        if why == "blocked by me": db.add(M.Edge(user_id=ME, kind="block", target=A))
        if why == "blocked by them": db.add(M.Edge(user_id=A, kind="block", target=ME))
        if why == "suspended": u.suspended = True
        if why == "hush groups off": u.settings = {"hush": {"notif": {"groups": False}}}
        if why == "mention only": u.settings = {"notifRules": {"mentionOnly": [CV]}}
        db.commit()
    if why in ("muted", "request"): state(A, **{why: True})
    say(client, riya); assert not got(on, A) and got(on, B)


def test_mention_replaces_the_summary(client, riya, on):
    h = client.get("/me", headers=hdr(client, A)).json()["handle"].lstrip("@"); on.clear()
    say(client, riya, f"hey @{h}"); say(client, riya)
    assert [p["data"]["kind"] for p in got(on, A)] == ["mention"] and row(A)["count"] == 2


def test_someone_looking_at_the_chat_is_counted_not_pushed(client, riya, on, monkeypatch):
    monkeypatch.setattr(R.hub, "online", lambda uid: uid == A); state(A, lastRead=M.now_ms())
    say(client, riya); assert not got(on, A) and got(on, B) and row(A)["count"] == 1


def test_opening_clears_and_the_next_message_starts_again(client, riya, on):
    say(client, riya); say(client, riya); client.get(f"/conv/{CV}/messages", headers=hdr(client, A)); assert row(A)["count"] == 0
    on.clear(); say(client, riya); assert [p["body"] for p in got(on, A)] == ["1 new message"]


def test_a_message_after_what_was_shown_stays_counted(client, riya, on):
    first = say(client, riya); say(client, riya)
    with SessionLocal() as db: G.opened(db, db.get(M.Conv, CV), db.get(M.User, A), db.get(M.ChatMsg, first)); db.commit()
    assert row(A)["count"] == 1


def test_open_before_the_worker_runs_means_no_push(client, riya, on, monkeypatch):
    late = []; monkeypatch.setattr(G, "queue", late.append)
    mid = say(client, riya); client.get(f"/conv/{CV}/messages", headers=hdr(client, A)); on.clear()
    G._run(late[0], True); assert late == [mid] and not got(on, A) and got(on, B)


def test_paging_back_is_not_opening(client, riya, on):
    say(client, riya); client.get(f"/conv/{CV}/messages?before={M.now_ms() + 1000}", headers=hdr(client, A)); assert row(A)["count"] == 1


def test_same_millisecond_is_ordered_by_id(on):
    with SessionLocal() as db:
        t = M.now_ms()
        for i in ("cm_a", "cm_b"): db.add(M.ChatMsg(id=i, conv_id=CV, sender=ME, text="x", at=t))
        db.commit(); G.opened(db, db.get(M.Conv, CV), db.get(M.User, A), db.get(M.ChatMsg, "cm_a")); db.commit()
    assert row(A)["count"] == 1


def test_locked_chat_does_not_show_its_name(client, riya, on):
    state(A, locked=True); say(client, riya); assert got(on, A)[0]["title"] == "Hush"


def test_past_the_backlog_only_counts(client, riya, on, monkeypatch):
    monkeypatch.setattr(push, "SYNC", False); jobs = []
    class Lane:
        def submit(self, fn, *a): jobs.append((fn, a))
    monkeypatch.setattr(G, "LANE", Lane()); monkeypatch.setattr(G, "_waiting", G.BACKLOG)
    mid = say(client, riya); assert [a for _, a in jobs] == [(mid, False)]
    monkeypatch.setattr(push, "SYNC", True); jobs[0][0](*jobs[0][1]); assert not got(on, A) and row(A)["count"] == 1
    monkeypatch.setattr(push, "SYNC", False); monkeypatch.setattr(G, "_waiting", G.DROP); say(client, riya); assert len(jobs) == 1


def test_no_connection_held_during_the_send(client, riya, on, monkeypatch):
    from app.db import engine
    real, seen = push.httpx.post, []
    monkeypatch.setattr(push.httpx, "post", lambda *a, **k: seen.append(engine.pool.checkedout()) or real(*a, **k))
    mid = say(client, riya); before = engine.pool.checkedout(); seen.clear(); expire(A); G._run(mid, True)
    assert seen and max(seen) <= before
    with SessionLocal() as db: assert db.query(M.PushSend).filter_by(user_id=A, status="sent").count() >= 1


def test_failed_send_is_not_retried_later(client, riya, on):
    with SessionLocal() as db: db.add(M.PushToken(token="ExponentPushToken[dead]", user_id=A, platform="ios", provider="expo")); n = db.query(M.DeadLetter).count(); db.commit()
    say(client, riya)
    with SessionLocal() as db: assert db.query(M.DeadLetter).count() == n and db.get(M.PushToken, "ExponentPushToken[dead]") is None


def test_a_rolled_back_message_tells_nobody(on):
    from app.routes_chat import add_message
    with SessionLocal() as db: add_message(db, db.get(M.Conv, CV), db.get(M.User, ME), "text", "x"); db.rollback(); db.commit()
    assert not got(on, A) and row(A) is None
