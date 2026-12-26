"""GET /pulse: each message once, and only from chats the person has not silenced, archived or not yet accepted."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.conftest import login

ME, HER, DM, GROUP = "usr_riya", "u1", "cv_u1", "cv_weekend"


@pytest.fixture
def me(client, riya):
    from app.routes_chat import set_state
    with SessionLocal() as db:
        db.query(M.Notice).filter_by(user_id=ME).delete(); db.query(M.FriendRequest).filter_by(to_id=ME).delete()
        for c in db.query(M.Conv).all():
            if ME in (c.members or []): set_state(c, ME, lastRead=M.now_ms(), muted=False, archived=False, request=False)
        db.commit()
    return riya


def say(client, conv=DM, text="hi"): assert client.post(f"/conv/{conv}/messages", headers=login(client, "u1@demo.vibeloop.app"), json={"text": text}).status_code == 200
def pulse(client, h): r = client.get("/pulse", headers=h); assert r.status_code == 200; return r.json()
def state(conv, **kw):
    from app.routes_chat import set_state
    with SessionLocal() as db: c = db.get(M.Conv, conv); set_state(c, ME, **kw); db.commit()


def test_nothing_new(client, me): assert pulse(client, me) == {"social": 0, "chat": 0, "detail": {"messages": 0, "glow": 0, "requests": 0, "notices": 0}}


def test_a_one_to_one_message_is_counted_once(client, me):
    say(client); say(client)
    with SessionLocal() as db: assert db.query(M.Notice).filter_by(user_id=ME, kind="message", read=False).count() >= 1      # the notice is there
    p = pulse(client, me); assert p["chat"] == 2 and p["detail"] == {"messages": 2, "glow": 0, "requests": 0, "notices": 0}


def test_a_group_message_and_a_mention_are_counted_once(client, me):
    handle = client.get("/me", headers=me).json()["handle"].lstrip("@"); say(client, GROUP, f"hey @{handle}"); say(client, GROUP)
    assert pulse(client, me)["chat"] == 2


@pytest.mark.parametrize("flag", ["muted", "archived", "request"])
def test_not_counted(client, me, flag):
    say(client, GROUP); state(GROUP, **{flag: True}); assert pulse(client, me)["detail"]["messages"] == 0
    state(GROUP, **{flag: False}); assert pulse(client, me)["detail"]["messages"] == 1


def test_other_chat_notices_and_requests_still_count(client, me):
    with SessionLocal() as db:
        db.add(M.Notice(user_id=ME, kind="town", title="x", module="chat")); db.add(M.FriendRequest(from_id="u9" if db.get(M.User, "u9") else "u2", to_id=ME)); db.commit()
    assert pulse(client, me)["detail"] == {"messages": 0, "glow": 0, "requests": 1, "notices": 1}


def test_glow_messages_are_named_apart(client, me):
    """Glow has its own inbox: the app takes these off the Hush number until the chats are loaded."""
    with SessionLocal() as db: db.get(M.Conv, DM).module = "glow"; db.commit()
    try:
        say(client); say(client, GROUP); say(client, GROUP); d = pulse(client, me)["detail"]
        assert d["messages"] == 3 and d["glow"] == 1
    finally:
        with SessionLocal() as db: db.get(M.Conv, DM).module = "hush"; db.commit()


def test_reading_clears_it(client, me):
    say(client); client.get(f"/conv/{DM}/messages", headers=me); assert pulse(client, me)["chat"] == 0


def test_a_fixed_number_of_queries(client, me):
    from sqlalchemy import event
    from app.db import engine
    n = []; f = lambda *a: n.append(1)   # noqa: E731
    def count():
        n.clear(); event.listen(engine, "before_cursor_execute", f)
        try: pulse(client, me)
        finally: event.remove(engine, "before_cursor_execute", f)
        return len(n)
    best = lambda: min(count() for _ in range(3))      # noqa: E731  a settings cache of a few seconds may run out in between and ask once more
    pulse(client, me); a = best()
    with SessionLocal() as db:
        for i in range(15): db.add(M.Conv(id=f"cv_count{i}", group=True, members=[ME, HER], state={}, title="x"))
        db.commit()
    assert best() <= a + 1
