"""Search asked the settings table 38 times, Help 104 times, mostly for the same rows. A page that only reads now asks for a row once, and never answers with an
old value after a write, a lock, a commit or a rollback (app/kv_once.py)."""
import time, uuid
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import delete, event, func, insert, select, text, update
from app import kv_once, models as M
from app.db import SessionLocal, engine, get_db
from app.db_held import FreeDb

NS, RIYA = "test_once", "usr_riya"


@pytest.fixture()
def asked():
    """The questions about kv that reached the database."""
    seen: list = []
    def look(conn, cursor, st, params, context, many):
        if "FROM kv" in st: seen.append(st)
    event.listen(engine, "before_cursor_execute", look); yield seen
    event.remove(engine, "before_cursor_execute", look)
    with SessionLocal() as db: db.execute(delete(M.KV).where(M.KV.ns == NS)); db.commit()


def page(work, method="GET"):
    """`work(db)` as one request of the real kind: the same middleware and the same session as every page."""
    app = FastAPI(); out: dict = {}
    def route(db=Depends(get_db)): out["is"] = work(db); return {}
    app.add_api_route("/x", route, methods=[method]); TestClient(FreeDb(app)).request(method, "/x"); return out["is"]


def put(key, value):
    with SessionLocal() as db: db.merge(M.KV(ns=NS, key=key, value=value)); db.commit()


def read(db, key):
    r = db.get(M.KV, (NS, key)); return None if r is None else r.value


def test_a_page_asks_once_and_every_helper_gets_its_own_copy(asked):
    k, no = uuid.uuid4().hex, uuid.uuid4().hex; put(k, {"on": True, "who": ["a"]}); asked.clear()
    def work(db):
        first = read(db, k); first["who"].append("only mine"); first.pop("on")      # a helper that changes its copy
        return [read(db, k) for _ in range(5)] + [read(db, no) for _ in range(5)]
    assert page(work) == [{"on": True, "who": ["a"]}] * 5 + [None] * 5 and len(asked) == 2


def test_requests_that_write_and_workers_ask_as_before(asked):
    k = uuid.uuid4().hex; put(k, {"n": 1}); asked.clear()
    assert page(lambda db: [read(db, k) for _ in range(3)], "POST") == [{"n": 1}] * 3 and len(asked) == 3
    with SessionLocal() as db: assert "kv_once" not in db.info


@pytest.mark.parametrize("write", [
    lambda db, k: db.execute(update(M.KV).where(M.KV.ns == NS, M.KV.key == k).values(value={"n": 2})),
    lambda db, k: db.execute(text("UPDATE kv SET value = '{\"n\": 2}' WHERE ns = :n AND key = :k"), {"n": NS, "k": k}),
    lambda db, k: (setattr(db.get(M.KV, (NS, k)), "value", {"n": 2}), db.flush()),
])
def test_after_a_write_the_new_value_and_after_an_undone_one_the_old(asked, write):
    k = uuid.uuid4().hex; put(k, {"n": 1})
    def work(db):
        a = read(db, k); sp = db.begin_nested(); write(db, k); b = read(db, k); sp.rollback(); return a, b, read(db, k)
    assert page(work) == ({"n": 1}, {"n": 2}, {"n": 1})


def test_a_row_that_was_missing_is_found_once_it_is_written(asked):
    a, b = uuid.uuid4().hex, uuid.uuid4().hex
    def work(db):
        was = [read(db, a), read(db, b)]; db.execute(insert(M.KV).values(ns=NS, key=a, value={"n": 1})); db.add(M.KV(ns=NS, key=b, value={"n": 2})); db.flush()
        return was, read(db, a), read(db, b)
    assert page(work) == ([None, None], {"n": 1}, {"n": 2})


@pytest.mark.parametrize("wait", [
    lambda db: db.execute(select(func.pg_advisory_xact_lock(7_261_226))),
    lambda db: db.commit(),
    lambda db: db.rollback(),
    lambda db: db.scalars(select(M.User.id).limit(1).with_for_update(skip_locked=True)).all(),
    lambda db: time.sleep(.15),
])
def test_what_another_request_saved_meanwhile_is_seen_after_a_lock_a_commit_a_rollback_or_a_while(asked, wait, monkeypatch):
    monkeypatch.setattr(kv_once, "AGE", .1); k = uuid.uuid4().hex; put(k, {"n": 1})
    def work(db):
        a = read(db, k); put(k, {"n": 2}); wait(db); return a, read(db, k)
    assert page(work) == ({"n": 1}, {"n": 2})


def test_a_question_with_options_goes_to_the_database_and_a_changed_row_can_be_saved(asked):
    k = uuid.uuid4().hex; put(k, {"n": 1})
    def work(db):
        read(db, k); put(k, {"n": 2}); a = db.get(M.KV, (NS, k), populate_existing=True).value; put(k, {"n": 3}); b = db.get(M.KV, (NS, k), with_for_update=True, populate_existing=True).value
        read(db, k); r = db.get(M.KV, (NS, k)); r.value = {**r.value, "by": "page"}; db.commit(); return a, b
    assert page(work) == ({"n": 2}, {"n": 3})
    with SessionLocal() as db: assert read(db, k) == {"n": 3, "by": "page"}


def test_a_list_asks_for_all_its_rows_at_once_and_a_request_that_writes_asks_as_before(asked):
    ks = [uuid.uuid4().hex for _ in range(4)]; put(ks[0], {"n": 0}); put(ks[2], {"n": 2}); asked.clear()
    def work(db): kv_once.ahead(db, NS, ks); return [read(db, k) for k in ks]
    assert page(work) == [{"n": 0}, None, {"n": 2}, None] and len(asked) == 1
    asked.clear(); assert page(work, "POST") == [{"n": 0}, None, {"n": 2}, None] and len(asked) == 4
    with SessionLocal() as db: assert work(db) == [{"n": 0}, None, {"n": 2}, None]


def test_help_needs_few_questions_however_many_articles_it_has(client, asked):
    for page_ in ("/support/help/home", "/support/help/popular"):
        asked.clear(); r = client.get(page_); assert r.status_code == 200 and len(asked) < 30, (page_, len(asked))      # was 104: two for each article; the rest are the switches of the app


@pytest.fixture()
def plan(client):
    """A person with a plan, and how often the plan was asked for."""
    seen: list = []
    def look(conn, cursor, st, params, context, many):
        if "FROM subscriptions" in st: seen.append(st)
    with SessionLocal() as db:
        db.execute(update(M.Subscription).where(M.Subscription.user_id == RIYA).values(status="expired"))
        s = M.Subscription(user_id=RIYA, plan_id="gold", status="active", renews_at=M.now_ms() + 86_400_000 * 20, order_id="ord_once"); db.add(s); db.commit(); sid = s.id
    event.listen(engine, "before_cursor_execute", look); yield RIYA, sid, seen
    event.remove(engine, "before_cursor_execute", look)


def test_a_page_works_out_a_plan_once_and_never_shows_one_that_ended(plan):
    from app.routes_subs import current_sub
    me, sid, seen = plan; ids = lambda db, n=5: [getattr(current_sub(db, me), "id", None) for _ in range(n)]
    assert page(ids) == [sid] * 5 and len(seen) == 1      # was: once for each feature a page asks about
    seen.clear(); assert page(ids, "POST") == [sid] * 5 and len(seen) == 5      # a request that writes asks as before
    with SessionLocal() as db: assert ids(db) == [sid] * 5 and "facts" not in db.info
    def ends(how):
        def work(db): before = ids(db, 1); how(db); return before + ids(db, 2)
        return work
    for how in (lambda db: setattr(current_sub(db, me), "status", "expired"), lambda db: (setattr(current_sub(db, me), "status", "expired"), db.flush())):
        assert page(ends(how)) == page(ends(how), "POST")      # changed on the object, not written yet; and written: the same answer as the plain way
    assert page(ends(lambda db: db.execute(update(M.Subscription).where(M.Subscription.id == sid).values(status="expired")))) == [sid, None, None]
    def elsewhere(db):
        with SessionLocal() as other: other.execute(update(M.Subscription).where(M.Subscription.id == sid).values(status="expired")); other.commit()
        db.scalar(select(M.Subscription.id).where(M.Subscription.id == sid).with_for_update())      # what another request saved is seen after a lock
    assert page(ends(elsewhere)) == [sid, None, None]


def test_who_a_person_is_for_the_rules_is_worked_out_once(client, monkeypatch):
    from app import access
    n = []; who = access._who; monkeypatch.setattr(access, "_who", lambda db, u: n.append(1) or who(db, u))
    def work(db): u = db.get(M.User, RIYA); return [access._subjects(db, u) for _ in range(6)]
    got = page(work); assert len(n) == 1 and got == [got[0]] * 6 and ("user", RIYA) in got[0]
    n.clear(); page(work, "POST"); assert len(n) == 6


def test_what_ends_it():
    for s in ("INSERT INTO kv (ns) VALUES (1)", "UPDATE kv SET value = 1", "DELETE FROM kv WHERE ns = 1", "WITH d AS (DELETE FROM kv RETURNING ns) SELECT * FROM d",
              "SELECT users.id FROM users FOR UPDATE", "SELECT a FROM b FOR NO KEY UPDATE", "SELECT a FROM b FOR KEY SHARE", "SELECT pg_advisory_xact_lock(1)", "SELECT pg_try_advisory_lock(1)"): assert kv_once.spoils(s), s
    for s in ("SELECT kv.ns FROM kv WHERE kv.ns = 1", "INSERT INTO feature_use (day) VALUES (1) ON CONFLICT DO NOTHING", "UPDATE users SET updated_at = 1", "SELECT shares FROM posts"): assert not kv_once.spoils(s), s
