"""A restored database: erased people are erased again, nothing the clock did is done twice, and no background job starts before that."""
import hashlib, json, os, pathlib, shutil, subprocess, threading, time
import pytest
from sqlalchemy import create_engine, text
from app import after_restore as R, models as M, storage
from app.db import SessionLocal, engine


@pytest.fixture
def db(client, tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "_media_dir", lambda: str(tmp_path)); monkeypatch.setitem(R._seen, "at", 0); monkeypatch.delenv("ERASURE_HOLD", raising=False)
    with SessionLocal() as s: yield s


def person(db, uid, **settings): db.add(M.User(id=uid, email=f"{uid}@t.example", handle="@" + uid, name="Name " + uid, role="user", password_hash="!x", settings=settings)); db.commit()
def back(db, at=1): R.kv_put(db, "ops", "leavers", {"at": at}); db.commit()      # the database is as it was then


def test_the_list_holds_ids_and_is_never_written_from_an_older_copy(db):
    later = M.now_ms() + 5 * R.DAY; person(db, "ar_go", deleteAt=later)
    assert R.save(db) and R.older(db) is None and not R.save(db)
    assert R.read()["leaving"] == {"ar_go": later} and "Name" not in json.dumps(R.read())
    back(db); assert R.older(db) and not R.save(db) and R.alert(db)["firing"]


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
    R._write({"at": now, "erased": {"ar_erased": now - 5}, "leaving": {"ar_asked": later}}); back(db)
    see = R.run(check=True); assert see["accounts"] == {"erased": 1, "erasedLater": 0, "leaving": 1, "kept": 1, "failed": 0} and not see["done"]
    db.expire_all(); assert db.get(M.User, "ar_erased").name == "Name ar_erased"      # only looked
    out = R.run(); assert out["done"] and out["plannedMessagesNotSent"] == 1 and out["campaignsStopped"] == 1 and out["oldPushesDropped"] == 1, out
    db.expire_all()
    assert db.get(M.User, "ar_erased").name == "Deleted account" and db.get(M.User, "ar_asked").settings["deleteAt"] == later and "deleteAt" not in db.get(M.User, "ar_stays").settings
    assert not_sent(db.get(M.ChatMsg, "ar_m")) and db.get(M.KV, ("money", "livePayouts")).value == {"on": False}
    assert R.run()["note"] and R.older(db) is None


def test_with_erasing_on_hold_they_are_hidden_at_once(db, monkeypatch):
    monkeypatch.setenv("ERASURE_HOLD", "1"); person(db, "ar_h"); R._write({"at": M.now_ms(), "erased": {"ar_h": 5}, "leaving": {}}); back(db)
    assert R.run()["accounts"]["erasedLater"] == 1
    from app.leaving import leaving
    db.expire_all(); assert leaving(db.get(M.User, "ar_h"))


def test_no_background_job_before_that(db, monkeypatch):
    from app import jobs
    monkeypatch.setattr(jobs, "MODE", "all"); stop, began = threading.Event(), []
    real = stop.wait; monkeypatch.setattr(stop, "wait", lambda n=None: real(0.05))
    R._write({"at": M.now_ms(), "erased": {}, "leaving": {}}); back(db)
    R.when_ready(stop, began.append); time.sleep(0.5); assert not began
    R.run(); time.sleep(0.5); stop.set(); assert len(began) == 1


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
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as c: c.execute(text(f'DROP DATABASE "{name}"'))
    assert tuple(got) == (rows, "Name ar_real")
