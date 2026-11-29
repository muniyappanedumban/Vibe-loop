"""An erasure step that failed is remembered (names and times only), tried again with a growing pause, shown to staff, and marked complete. It never
stops another account. The functions take a session maker, so they run on any database."""
import pytest
from sqlalchemy import select
from app import erase_extra as E, models as M, routes_trust as RT

A, B = "usr_riya", "u1"; HOUR = E.HOUR


class Break:
    """Makes one step fail while on."""
    def __init__(self, mp, what="posts"): self.on, self.n = True, 0; real = E.posts; mp.setattr(E, "posts", lambda db, uid: self._fail() if self.on else real(db, uid))
    def _fail(self): self.n += 1; raise RuntimeError("secret words")


def quiet(mp): from app import storage; mp.setattr(storage, "erase", lambda *a: None)
def clock(mp, t=1_800_000_000_000): c = [t]; mp.setattr(M, "now_ms", lambda: c[0]); return c
def seed(S, *ids):
    with S() as db:
        for i in ids:
            if not db.get(M.User, i): db.add(M.User(id=i, email=f"{i}@x.in", handle=f"@{i}", name=i, password_hash="x", hue=1, settings={}))
            db.flush(); db.add(M.Post(id=f"p_{i}", author_id=i, kind="photo", text="private words", canvas={"caption": {"text": "c"}}))
        db.commit()
def due(S, *ids, at=5):
    with S() as db:
        for i in ids: u = db.get(M.User, i); u.settings = {**(u.settings or {}), "deleteAt": at}
        db.commit()
def left(S):
    with S() as db: return {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == E.LEFT_NS))}
def post(S, i):
    with S() as db: p = db.get(M.Post, f"p_{i}"); return p.text, p.canvas
def gone(S, i):
    with S() as db: return bool((db.get(M.User, i).settings or {}).get("deletedAt"))
def audits(S, what):
    with S() as db: return [x.detail for x in db.scalars(select(M.Audit).where(M.Audit.action == what))]
def go(S):
    with S() as db: return RT.purge_due(db)


def fails_once_then_works(S, mp):
    quiet(mp); c = clock(mp); seed(S, A); due(S, A); b = Break(mp); assert go(S) == 1
    v = left(S)[A]; assert gone(S, A) and v["left"] == ["posts"] and (v["tries"], v["since"], v["at"]) == (1, c[0], c[0]) and post(S, A)[0] == "private words"
    b.on = False; go(S); assert A in left(S)                                   # the pause isn't over
    c[0] += HOUR - 1; go(S); assert A in left(S)
    c[0] += 1; go(S); assert left(S) == {} and post(S, A) == ("", None)
    assert len(audits(S, "privacy.purge_incomplete")) == 1 and len(audits(S, "privacy.purge_complete")) == 1 and "2 tries" in audits(S, "privacy.purge_complete")[0]
    with S() as db: assert not RT.st(db.get(M.User, A)).get("deleteAt")

def fails_always(S, mp):
    quiet(mp); c = clock(mp); seed(S, A); due(S, A); b = Break(mp); go(S); t0 = c[0]; at = []
    for _ in range(24 * 12): c[0] += HOUR; n = b.n; go(S); at += [(c[0] - t0) // HOUR] if b.n > n else []
    assert at[:6] == [1, 3, 7, 15, 31, 55] and all(y - x == 24 for x, y in zip(at[5:], at[6:]))      # 1, 2, 4, 8, 16 h, then once a day, for ever
    v = left(S)[A]; assert v["since"] == t0 and v["tries"] == 1 + len(at) and len(audits(S, "privacy.purge_incomplete")) == 1 + len(at)

def twice(S, mp):
    quiet(mp); clock(mp); seed(S, A); due(S, A); assert go(S) == 1 and go(S) == 0 and left(S) == {} and post(S, A) == ("", None)
    with S() as db: RT.purge_user(db, db.get(M.User, A), "x"); db.commit()
    assert left(S) == {} and audits(S, "privacy.purge_complete") == []          # it never was incomplete

def stopped_in_between(S, mp):
    """The server stops after the steps and before the commit: nothing is written, not even deletedAt, and the next run does it all."""
    quiet(mp); clock(mp); seed(S, A); due(S, A); Break(mp)
    with S() as db: RT.purge_user(db, db.get(M.User, A), "system"); db.flush(); db.rollback()
    assert not gone(S, A) and left(S) == {} and post(S, A)[0] == "private words"
    mp.undo(); quiet(mp); clock(mp); assert go(S) == 1 and gone(S, A) and post(S, A) == ("", None) and left(S) == {}

def stopped_in_a_retry(S, mp):
    quiet(mp); c = clock(mp); seed(S, A); due(S, A); b = Break(mp); go(S); b.on = False; c[0] += HOUR; before = left(S)
    with S() as db: E.remember(db, A, RT.erase_steps(db, A), "system"); db.flush(); db.rollback()
    assert left(S) == before and post(S, A)[0] == "private words"; go(S); assert left(S) == {} and post(S, A) == ("", None)

def one_account_never_stops_another(S, mp):
    quiet(mp); clock(mp); seed(S, A, B); due(S, A, B); real = RT.purge_user
    def bad(db, u, by):
        if u.id == A: raise RuntimeError("x")
        return real(db, u, by)
    mp.setattr(RT, "purge_user", bad); assert go(S) == 1 and gone(S, B) and not gone(S, A)
    mp.setattr(RT, "purge_user", real); assert go(S) == 1 and gone(S, A)

def a_retry_that_raises_never_stops_the_others(S, mp):
    quiet(mp); c = clock(mp); seed(S, A, B); due(S, A, B); b = Break(mp); go(S); b.on = False; c[0] += HOUR; real = RT.erase_steps
    def bad(db, uid):
        if uid == A: raise RuntimeError("x")
        return real(db, uid)
    mp.setattr(RT, "erase_steps", bad); go(S); assert set(left(S)) == {A} and post(S, B) == ("", None)
    mp.setattr(RT, "erase_steps", real); go(S); assert left(S) == {}

def a_table_step_is_remembered_too(S, mp):
    quiet(mp); c = clock(mp); seed(S, A); due(S, A); mp.setattr(RT, "PURGE_DELETE", [*RT.PURGE_DELETE, ("no_such_table", "user_id")]); go(S)
    v = left(S)[A]; assert v["left"] == ["no_such_table.user_id"] and post(S, A) == ("", None)      # the rest was done
    mp.setattr(RT, "PURGE_DELETE", RT.PURGE_DELETE[:-1]); c[0] += HOUR; go(S); assert left(S) == {}

def cancelled_meanwhile(S, mp):
    """Cancelled after the list was made: what counts is what the locked row says. Done in the same session, so it works on every database."""
    quiet(mp); clock(mp); seed(S, A); due(S, A); seen = []
    with S() as db:
        real_get = db.get
        def get(model, key, **k):
            u = real_get(model, key, **k)
            if model is M.User and k.get("with_for_update"): seen.append(k); u.settings = {}; db.flush()
            return u
        mp.setattr(db, "get", get); assert RT.purge_due(db) == 0
    assert seen and seen[0].get("populate_existing") and not gone(S, A) and post(S, A)[0] == "private words"

def nothing_personal_is_kept(S, mp):
    quiet(mp); clock(mp); seed(S, A); due(S, A); Break(mp); go(S)
    v = left(S)[A]; assert set(v) == {"left", "since", "at", "tries"} and not any(w in str(v) + str(audits(S, "privacy.purge_incomplete")) for w in ("private", "secret", "@x.in", "@usr_riya"))

def the_list(S, mp):
    quiet(mp); c = clock(mp); seed(S, A, B); due(S, A); Break(mp); go(S); c[0] += 3 * HOUR; due(S, B); go(S)
    with S() as db: db.add(M.KV(ns=E.LEFT_NS, key="odd", value=[])); db.commit()
    with S() as db: l = E.left_list(db)
    assert [x["userId"] for x in l] == ["odd", A, B] and l[1]["ageHours"] == 3 and l[1]["steps"] == ["posts"] and l[2]["nextTry"] == c[0] + HOUR and l[0]["ageHours"] is None

def an_odd_row_is_repaired(S, mp):
    quiet(mp); clock(mp); seed(S, A)
    for v in ([], "x", {}, {"tries": None, "at": None}):
        with S() as db: db.merge(M.KV(ns=E.LEFT_NS, key=A, value=v)); db.commit()
        go(S); assert left(S) == {}, v

ALL = [fails_once_then_works, fails_always, twice, stopped_in_between, stopped_in_a_retry, one_account_never_stops_another, a_retry_that_raises_never_stops_the_others, a_table_step_is_remembered_too, cancelled_meanwhile,
       nothing_personal_is_kept, the_list, an_odd_row_is_repaired]


# ---- no database ----
@pytest.mark.parametrize("tries,h", [(0, 1), (1, 1), (2, 2), (3, 4), (5, 16), (6, 24), (7, 24), (10_000, 24), (-3, 1)])
def test_pause(tries, h): assert E.pause(tries) == h * HOUR


# ---- with the app ----
@pytest.mark.parametrize("case", ALL, ids=lambda f: f.__name__)
def test_case(client, monkeypatch, case):
    from app.db import SessionLocal
    case(SessionLocal, monkeypatch)

def test_staff_list(client, riya, admin, monkeypatch):
    from app.db import SessionLocal
    with SessionLocal() as db: db.add(M.KV(ns=E.LEFT_NS, key="u4", value={"left": ["posts"], "since": 1, "at": 1, "tries": 2})); db.commit()
    assert client.get("/admin/privacy/purge-left").status_code == 401 and client.get("/admin/privacy/purge-left", headers=riya).status_code == 403
    r = client.get("/admin/privacy/purge-left", headers=admin); assert r.status_code == 200 and r.json()["items"][0]["userId"] == "u4"
