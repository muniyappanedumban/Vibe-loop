"""A restored database: erased people are erased again, nothing the clock did is done twice, and no background job starts before that."""
import hashlib, json, os, pathlib, shutil, subprocess, threading, time
import pytest
from sqlalchemy import create_engine, text
from app import after_restore as R, models as M, storage
from app.db import SessionLocal, engine
from app.leaving import LIST
from tests.turns import until


@pytest.fixture
def db(client, tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "_media_dir", lambda: str(tmp_path)); monkeypatch.setitem(R._seen, "at", 0); monkeypatch.delenv("ERASURE_HOLD", raising=False)
    with SessionLocal() as s:
        for k in s.query(M.KV).filter(((M.KV.ns == "ops") & (M.KV.key == "leavers")) | (M.KV.ns == LIST)): s.delete(k)
        s.commit(); yield s


def person(db, uid, **settings): db.add(M.User(id=uid, email=f"{uid}@t.example", handle="@" + uid, name="Name " + uid, role="user", password_hash="!x", settings=settings)); db.commit()
L = "leavers-t.json"
def back(db, at=1): R.kv_put(db, "ops", "leavers", {"list": L, "at": at}); db.commit()      # the database is as it was then


def go(**k): return R.run(accounts=R.run(check=True, **k).get("accountsInAll"), **k)      # as it is done: look, then say the number


def test_the_list_holds_ids_and_is_never_written_from_an_older_copy(db):
    later = M.now_ms() + 5 * R.DAY; person(db, "ar_go", deleteAt=later)
    assert R.older(db) is None and R.save(db) and R.older(db) is None      # a new database starts, whatever lies there
    k = R._known(db); v = R.read(k["list"]); assert v["leaving"]["ar_go"] == later and "Name" not in json.dumps(v)
    assert R.save(db) and R._known(db)["at"] > k["at"]      # its time moves on when nothing changed: that is how an older copy is seen
    R.kv_put(db, "ops", "leavers", k); db.commit(); assert R.older(db) and not R.save(db) and R.alert(db)["firing"]


def test_a_damaged_or_unusual_list_erases_nobody(db, monkeypatch):
    person(db, "ar_x", deleteAt=M.now_ms() + R.DAY, deleteRequestedAt=5); back(db); f = pathlib.Path(R._file(L))
    for bad in ('{"at": 9', '{"at": 9, "erased": {"ar_x": 1}, "leaving": {}, "count": [2, 0]}', '{"at": 9, "erased": {"Name of somebody": 1}, "leaving": {}, "count": [1, 0]}'):
        f.write_text(bad)
        with pytest.raises(ValueError): R.run()
    R._write(L, M.now_ms(), {}, {})      # empty, while somebody is leaving
    out = R.run(); assert not out["done"]; db.expire_all(); assert "deleteAt" in db.get(M.User, "ar_x").settings
    assert not R.run(accounts=out["accountsInAll"] + 1)["done"] and R.run(accounts=out["accountsInAll"])["done"]


def test_what_was_done_after_the_restore_stands(db):
    from app.campaigns import Campaign
    now = M.now_ms(); then = now - R.DAY; person(db, "ar_new", deleteAt=now + R.DAY, deleteRequestedAt=now - 5); person(db, "ar_old")
    db.add(Campaign(id="ar_cmp2", title="t", body="b", status="scheduled", send_at=now - 1000, created_by="x", created_handle="x")); db.commit()
    R._write(L, then, {"ar_old": then - 5}, {}); back(db); out = go(sign_out=True); assert out["done"] and "signInsEnded" in out, out
    db.expire_all(); assert db.get(M.User, "ar_new").settings["deleteAt"] and db.get(Campaign, "ar_cmp2").status == "scheduled"
    k = R._known(db); assert k["list"] != L and R.read(k["list"])["erased"] == {"ar_old": then - 5}      # the copied database keeps its own list


def test_a_backup_from_before_the_list(db):
    person(db, "ar_b"); R._write(L, M.now_ms(), {"ar_b": M.now_ms()}, {}); assert "--list" in R.run()["note"]
    assert not R.run(name=L)["done"] and go(name=L)["done"]; db.expire_all(); assert db.get(M.User, "ar_b").name == "Deleted account"


def test_after_a_restore(db):
    from app.campaigns import Campaign
    from app.chat_due import hold, not_sent
    from app.deadletter import DeadLetter as D
    now = M.now_ms(); later = now + 9 * R.DAY
    for uid in ("ar_erased", "ar_asked", "ar_stays"): person(db, uid, **({"deleteAt": later} if uid == "ar_stays" else {}))
    db.add(M.Conv(id="ar_c", members=["ar_asked", "usr_riya"], group=False))
    db.flush(); db.add(M.ChatMsg(id="ar_m", conv_id="ar_c", sender="usr_riya", text="hi", send_at=hold(now - 1000), at=hold(now - 1000)))
    db.add_all([D(source="push", ref="a", payload={"uid": "x"}), D(source="push", ref="b", payload={"uid": "x", "data": {"route": "SafeArrival"}}),
                Campaign(id="ar_cmp", title="t", body="b", status="scheduled", send_at=now - 1000, created_by="x", created_handle="x")]); db.commit()
    R._write(L, now, {"ar_erased": now - 5}, {"ar_asked": later}); back(db)
    see = R.run(check=True); assert see["accounts"] == {"erased": 1, "erasedLater": 0, "leaving": 1, "kept": 1, "failed": 0} and not see["done"]
    db.expire_all(); assert db.get(M.User, "ar_erased").name == "Name ar_erased"      # only looked
    assert not R.run()["done"]; db.expire_all(); assert db.get(M.User, "ar_erased").name == "Name ar_erased"      # one account is enough to ask
    out = go(); assert out["done"] and out["plannedMessagesNotSent"] == 1 and out["campaignsStopped"] == 1 and out["oldPushesDropped"] == 1, out
    db.expire_all()
    assert db.get(M.User, "ar_erased").name == "Deleted account" and db.get(M.User, "ar_asked").settings["deleteAt"] == later and "deleteAt" not in db.get(M.User, "ar_stays").settings
    assert not_sent(db.get(M.ChatMsg, "ar_m")) and db.get(M.KV, ("money", "livePayouts")).value == {"on": False}
    k = R._known(db); assert R.run()["note"] and R.older(db) is None and R._known(db)["list"] != k["list"]      # a copy gets a list of its own


def test_with_erasing_on_hold_they_are_hidden_at_once(db, monkeypatch):
    monkeypatch.setenv("ERASURE_HOLD", "1"); person(db, "ar_h"); R._write(L, M.now_ms(), {"ar_h": 5}, {}); back(db)
    assert go()["accounts"]["erasedLater"] == 1
    from app.leaving import leaving
    db.expire_all(); assert leaving(db.get(M.User, "ar_h"))


def test_no_background_job_before_that(db, monkeypatch):
    from app import jobs
    monkeypatch.setattr(jobs, "MODE", "all"); stop, began = threading.Event(), []
    real = stop.wait; monkeypatch.setattr(stop, "wait", lambda n=None: real(0.05))
    R._write(L, M.now_ms(), {}, {}); back(db)
    R.when_ready(stop, began.append); time.sleep(0.5); assert not began
    R.run(); until(lambda: began); time.sleep(0.3); stop.set(); assert len(began) == 1


@pytest.mark.skipif(engine.dialect.name != "postgresql" or not shutil.which("pg_dump"), reason="needs Postgres and its tools")
def test_a_real_backup_comes_back_with_the_script(db, tmp_path):
    u = engine.url.set(drivername="postgresql"); s = lambda x: x.render_as_string(hide_password=False)   # noqa: E731
    root = pathlib.Path(__file__).resolve().parents[2]; person(db, "ar_real"); rows = db.query(M.User).count()
    db.execute(text("CREATE TABLE IF NOT EXISTS alembic_version (version_num varchar(32))")); db.execute(text("INSERT INTO alembic_version VALUES ('x')")); db.commit()
    dump = tmp_path / "vibeloop-1.dump"; subprocess.run(["pg_dump", "-Fc", "-f", str(dump), s(u)], check=True)
    (tmp_path / "vibeloop-1.dump.sha256").write_text(hashlib.sha256(dump.read_bytes()).hexdigest())
    db.execute(text("DROP TABLE alembic_version")); db.commit()
    r = subprocess.run([str(root / "scripts/ops/restore-test.sh"), str(dump)], capture_output=True, text=True, env={**os.environ, "ADMIN_URL": s(u.set(database="postgres")), "KEEP": "1"})
    assert r.returncode == 0, r.stdout + r.stderr
    name = r.stdout.split("kept: ")[1].strip(); assert name.startswith("vibeloop_restored_")
    e = create_engine(u.set(drivername=engine.url.drivername, database=name))
    with e.connect() as c: got = c.execute(text("select count(*), max(name) filter (where id = 'ar_real') from users")).one()
    e.dispose()
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as c:      # cleanup only: a busy machine can take longer than the app's statement limit to drop a database
        c.execute(text("SET statement_timeout = 0")); c.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    assert tuple(got) == (rows, "Name ar_real")


def test_taken_back_after_the_restore(db):
    person(db, "ar_back"); R._write(L, M.now_ms(), {}, {"ar_back": M.now_ms() - 5}); back(db); assert go()["done"]
    db.expire_all(); assert db.get(M.User, "ar_back").settings["deleteAt"] > M.now_ms() + 6 * R.DAY      # time to take it back again


def test_signing_everybody_out_also_when_nothing_else_is_to_do(db, riya):
    live = lambda: db.query(M.AuthSession).filter(M.AuthSession.revoked_at.is_(None)).count()      # noqa: E731
    R.save(db); assert live() and "signInsEnded" not in R.run(check=True, sign_out=True) and live()
    db.rollback(); assert R.run(sign_out=True)["signInsEnded"] and not live()


def test_a_look_with_sign_out_signs_nobody_out(db, riya):
    from app.campaigns import Campaign
    now = M.now_ms(); live = lambda: db.query(M.AuthSession).filter(M.AuthSession.revoked_at.is_(None)).count()      # noqa: E731
    db.add(Campaign(id="ar_look", title="t", body="b", status="scheduled", send_at=now - 1000, created_by="x", created_handle="x")); db.commit()
    R._write(L, now, {}, {}); back(db); had = live(); out = R.run(check=True, sign_out=True)
    db.rollback(); db.expire_all(); assert had and live() == had and out["signInsToEnd"] == had and "signInsEnded" not in out and not out["done"], out
    assert db.get(Campaign, "ar_look").status == "scheduled" and R.older(db)      # nothing at all was kept, and the jobs still wait
    db.rollback(); assert R.run(sign_out=True, accounts=0)["signInsEnded"] == had and not live()
