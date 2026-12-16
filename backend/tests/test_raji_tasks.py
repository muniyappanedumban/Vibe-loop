"""One task list (rjiTaskList) and tasks that wait for something (rjiWhen): both OFF."""
import datetime as dt
from sqlalchemy import select
from app import models as M, raji_tasks as RT
from app.config_resolver import BASE
from app.db import SessionLocal
from app.rji_auto import IST, _held, run_due
from tests.conftest import login
from tests.test_rji_auto import _uid, on  # noqa: F401

def _add(client, h, **kw):
    r = client.post("/rji/tasks", headers=h, json={"action": "remind", "when": "in 2 hours", "text": "Post the menu", **kw}); assert r.status_code == 200, r.text; return r.json()
def _all(client, h): return client.get("/rji/tasks", headers=h).json()["items"]
def _one(client, h, tid): return next(x for x in _all(client, h) if x["id"] == tid)
def _touch(uid, tid, **kw):
    with SessionLocal() as db:
        row, items = _held(db, f"tasks:{uid}")
        for x in items:
            if x["id"] == tid: x.update(kw)
        row.value = {"items": items}; db.commit()
def _run(now=None):
    with SessionLocal() as db: return run_due(db, now)
def _watch(now=None):
    with SessionLocal() as db: return RT.run_watches(db, now)
def _told(uid, title):
    with SessionLocal() as db: return list(db.scalars(select(M.Notice.body).where(M.Notice.user_id == uid, M.Notice.title == title)))
def _clean(client, h):
    for x in _all(client, h): client.delete(f"/rji/tasks/{x['id']}", headers=h)


def test_off_is_the_list_of_before(client, riya, on):
    on(); assert BASE["features"]["rjiTaskList"] is False and BASE["features"]["rjiWhen"] is False
    t = _add(client, riya, priority="high"); assert "priority" not in t and "full" not in client.get("/rji/tasks", headers=riya).json()
    assert client.put(f"/rji/tasks/{t['id']}", headers=riya, json={"hold": True}).status_code == 404 and client.get("/rji/watches", headers=riya).status_code == 404 and client.put("/rji/quiet", headers=riya, json={"on": True}).status_code == 404
    _clean(client, riya)

def test_change_hold_and_go_on(client, riya, on):
    on("rjiTaskList"); uid = _uid(client, riya); t = _add(client, riya, priority="high", deadline="tomorrow"); assert t["priority"] == "high" and t["deadline"] > t["dueAt"]
    assert client.post("/rji/tasks", headers=riya, json={"action": "remind", "when": "at 6 pm", "text": "x", "deadline": "some day"}).status_code == 422
    c = client.put(f"/rji/tasks/{t['id']}", headers=riya, json={"text": "Post the new menu", "when": "in 3 hours", "deadline": ""}).json(); assert c["payload"]["text"] == "Post the new menu" and c["dueAt"] > t["dueAt"] and c["deadline"] is None
    assert client.put(f"/rji/tasks/{t['id']}", headers=riya, json={"text": " "}).status_code == 422 and client.put(f"/rji/tasks/{t['id']}", headers=riya, json={"when": "later"}).status_code == 422
    assert client.put(f"/rji/tasks/{t['id']}", headers=riya, json={"hold": True}).json()["status"] == "held"
    _touch(uid, t["id"], dueAt=1); _run(); assert _one(client, riya, t["id"])["status"] == "held"
    client.post("/rji/pause", headers=riya, json={"on": True}); client.post("/rji/pause", headers=riya, json={"on": False}); assert _one(client, riya, t["id"])["status"] == "held"      # the pause of everything does not wake it
    client.put(f"/rji/tasks/{t['id']}", headers=riya, json={"hold": False}); _run(); assert _one(client, riya, t["id"])["status"] == "done"
    assert client.put(f"/rji/tasks/{t['id']}", headers=riya, json={"hold": True}).status_code == 404
    other = login(client, "u3@demo.vibeloop.app"); t2 = _add(client, riya); assert client.put(f"/rji/tasks/{t2['id']}", headers=other, json={"hold": True}).status_code == 404; _clean(client, riya)

def test_quiet_hours_move_it_and_the_daily_time_stays(client, riya, on):
    on("rjiTaskList"); uid = _uid(client, riya); q = {"on": True, "start": "22:00", "end": "07:00"}; assert client.put("/rji/quiet", headers=riya, json=q).status_code == 200
    assert client.put("/rji/quiet", headers=riya, json={**q, "end": "25:00"}).status_code == 422 and client.put("/rji/quiet", headers=riya, json={**q, "end": "22:00"}).status_code == 422
    night = int((dt.datetime.now(IST) + dt.timedelta(days=1)).replace(hour=23, minute=0, second=0, microsecond=0).timestamp() * 1000); seven = night + 8 * 3_600_000
    low, high = _add(client, riya, trigger="daily"), _add(client, riya, priority="high")
    for x in (low, high): _touch(uid, x["id"], dueAt=night)
    _run(night + 60_000); a = _one(client, riya, low["id"]); assert a["status"] == "waiting" and a["dueAt"] == seven and _one(client, riya, high["id"])["status"] == "done"
    _run(seven + 1000); nxt = [x for x in _all(client, riya) if x["status"] == "waiting"]; assert _one(client, riya, low["id"])["status"] == "done" and [x["dueAt"] for x in nxt] == [night + 86_400_000] and "plannedAt" not in nxt[0]
    client.put("/rji/quiet", headers=riya, json={**q, "on": False}); _clean(client, riya)

def test_the_last_day(client, riya, on):
    on("rjiTaskList"); uid = _uid(client, riya); t = _add(client, riya, trigger="daily", untilDays=1); _touch(uid, t["id"], dueAt=1, until=M.now_ms() - 5); _run(); assert _one(client, riya, t["id"])["status"] == "expired"
    t = _add(client, riya, trigger="daily", untilDays=1); _touch(uid, t["id"], dueAt=M.now_ms() - 5, until=M.now_ms() + 60_000); _run(); assert [x for x in _all(client, riya) if x["status"] == "waiting"] == [] and _one(client, riya, t["id"])["status"] == "done"; _clean(client, riya)

def test_it_tells_once_when_the_stock_falls_and_again_only_after_it_rose(client, riya, on):
    on("rjiWhen"); uid = _uid(client, riya); title = "RAJI: it happened"
    with SessionLocal() as db:
        p, q, z = M.Product(creator_id=uid, title="Filter coffee", price=100, stock=9), M.Product(creator_id="u3", title="Not mine", price=100, stock=1), M.Product(creator_id=uid, title="No count", price=100); db.add_all([p, q, z]); db.commit(); pid, qid, zid = p.id, q.id, z.id
    def stock(n):
        with SessionLocal() as db: db.get(M.Product, pid).stock = n; db.commit()
    w = {"what": "stock", "target": pid, "n": 5}
    assert client.put("/rji/watches", headers=riya, json={**w, "target": qid}).status_code == 404 and client.put("/rji/watches", headers=riya, json={**w, "target": zid}).status_code == 409 and client.put("/rji/watches", headers=riya, json={**w, "n": 0}).status_code == 422
    it = client.put("/rji/watches", headers=riya, json=w).json(); assert it["state"] == "watching" and it["now"] == 9
    n0 = len(_told(uid, title)); _watch(); assert len(_told(uid, title)) == n0
    stock(4); _watch(); _watch(); assert len(_told(uid, title)) == n0 + 1 and "Filter coffee" in _told(uid, title)[-1]
    for on_ in (False, True): client.put("/rji/watches", headers=riya, json={**w, "id": it["id"], "on": on_})
    _watch(); assert len(_told(uid, title)) == n0 + 1      # switching it off and on does not tell twice
    stock(8); _watch(); stock(2); client.post("/rji/pause", headers=riya, json={"on": True}); _watch(); assert len(_told(uid, title)) == n0 + 1
    client.post("/rji/pause", headers=riya, json={"on": False}); _watch(); assert len(_told(uid, title)) == n0 + 2
    stock(8); _watch(); stock(1); _watch(M.now_ms() + 40 * RT.DAY); assert len(_told(uid, title)) == n0 + 2      # past its last day
    with SessionLocal() as db: db.get(M.Product, pid).active = False; db.commit()
    assert next(x for x in client.get("/rji/watches", headers=riya).json()["items"] if x["id"] == it["id"])["state"] == "gone" and _watch() == 0
    other = login(client, "u3@demo.vibeloop.app"); client.delete(f"/rji/watches/{it['id']}", headers=other); assert client.get("/rji/watches", headers=riya).json()["items"]
    client.delete(f"/rji/watches/{it['id']}", headers=riya); assert client.get("/rji/watches", headers=riya).json()["items"] == []

def test_hearts_comments_and_followers_are_the_persons_own(client, riya, on):
    on("rjiWhen"); uid = _uid(client, riya)
    with SessionLocal() as db:
        mine = M.Post(author_id=uid, kind="text", text="Coffee"); theirs = M.Post(author_id="u3", kind="text", text="Theirs"); db.add_all([mine, theirs]); db.flush(); db.add(M.Comment(post_id=mine.id, by="u3", text="Nice")); db.add(M.PostReaction(user_id="u3", post_id=mine.id, key="love")); db.commit(); a, b = mine.id, theirs.id
    assert client.put("/rji/watches", headers=riya, json={"what": "likes", "target": b, "n": 1}).status_code == 404
    for what in ("likes", "comments"):
        r = client.put("/rji/watches", headers=riya, json={"what": what, "target": a, "n": 1}).json(); assert r["now"] == 1 and r["state"] == "reached"; client.delete(f"/rji/watches/{r['id']}", headers=riya)
    r = client.put("/rji/watches", headers=riya, json={"what": "followers", "n": 1_000_000}).json(); assert r["state"] == "watching" and r["target"] is None; client.delete(f"/rji/watches/{r['id']}", headers=riya)
