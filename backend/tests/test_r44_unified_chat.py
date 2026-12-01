"""R44 item 5 unified chat: one list across Hush and Glow, a badge (module) per chat, ONE 1:1 chat per pair whichever mode starts it
(unique pair_key; two at once end in one). The migration dedupes before the unique index and deletes nothing."""
import importlib.util, pathlib
import sqlalchemy as sa
from app.db import SessionLocal
from app import models as M
from tests.conftest import login


def test_one_chat_per_pair_from_either_mode_with_its_badge(client, riya):
    a = client.post("/conv", headers=riya, json={"members": ["u2"], "module": "glow"}); assert a.status_code == 200, a.text
    u2 = login(client, "u2@demo.vibeloop.app")
    b = client.post("/conv", headers=u2, json={"members": ["usr_riya"], "module": "hush"})
    assert b.json()["id"] == a.json()["id"] and a.json()["module"] == "glow"
    lst = [c for c in client.get("/conv", headers=riya).json() if not c["group"] and {m["id"] for m in c["members"]} >= {"u2"}]
    assert len(lst) == 1 and lst[0]["module"] == "glow"


def test_two_at_once_end_in_one(client, riya):
    from app.routes_chat import open_dm, pair_key
    with SessionLocal() as db:
        db.add(M.Conv(id="cv_race", title="", group=False, members=["usr_riya", "u3"], created_by="u3", state={}, pair_key=pair_key("usr_riya", "u3"))); db.commit()
    with SessionLocal() as db:
        me, t = db.get(M.User, "usr_riya"), db.get(M.User, "u3")
        assert open_dm(db, me, t).id == "cv_race"


def _migration():
    p = next(pathlib.Path(__file__).parents[1].glob("migrations/versions/a44r44c0d1e2_*.py"))
    spec = importlib.util.spec_from_file_location("r44mig", p); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def test_the_migration_dedupes_before_the_unique_index_and_deletes_nothing():
    mig = _migration(); e = sa.create_engine("sqlite://")
    with e.begin() as c:
        c.execute(sa.text('CREATE TABLE convs (id TEXT PRIMARY KEY, members TEXT, "group" BOOLEAN, at INTEGER, pair_key TEXT)'))
        for cid, mem, g, at in (("c1", '["a","b"]', 0, 1), ("c2", '["b","a"]', 0, 2), ("c3", '["a","c"]', 0, 3), ("g1", '["a","b"]', 1, 0), ("c4", '["a","b","c"]', 0, 4)):
            c.execute(sa.text("INSERT INTO convs VALUES (:i, :m, :g, :a, NULL)"), {"i": cid, "m": mem, "g": g, "a": at})
        assert mig.dedupe(c) == 1
        rows = dict(c.execute(sa.text("SELECT id, pair_key FROM convs")).all())
        assert rows == {"c1": "a|b", "c2": None, "c3": "a|c", "g1": None, "c4": None}       # the oldest keeps the key; all 5 rows still there
        c.execute(sa.text("CREATE UNIQUE INDEX uq ON convs (pair_key)"))                     # and the unique index now builds
