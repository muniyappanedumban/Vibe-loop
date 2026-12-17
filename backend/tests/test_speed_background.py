"""Speed, 17 Dec: the media repair costs nothing for posts without files, and the public counts of the ranking are shared for two seconds, reports never."""
import threading
from sqlalchemy import event, func, select
from app import media_scope as MS, models as M, ranking as RK
from app.db import SessionLocal, engine


def _sql(f):
    seen = []; hear = lambda c, cur, st, *a: seen.append(st)
    event.listen(engine, "before_cursor_execute", hear)
    try: return f(), seen
    finally: event.remove(engine, "before_cursor_execute", hear)


def _author(db): return db.scalar(select(M.User.id).where(M.User.role == "creator").limit(1)) or db.scalar(select(M.User.id).limit(1))


def test_repair_asks_nothing_for_posts_without_files(client):
    with SessionLocal() as db:
        a = _author(db); MS.repair(db); db.commit()
        _, before = _sql(lambda: MS.repair(db))
        for i in range(40): db.add(M.Post(id=f"txt{i}", author_id=a, kind="thought", text="words", at=M.now_ms()))
        db.commit(); n, after = _sql(lambda: MS.repair(db))
        assert n >= 40 and len(after) <= len(before) + 2
        db.add(M.MediaUse(media_id="gone", place="post", ref_id="txt3", audience=MS.EVERYONE, owner_id=a)); db.commit()      # a row that shouldn't be there still goes
        MS.repair(db); assert not db.scalar(select(func.count()).select_from(M.MediaUse).where(M.MediaUse.ref_id == "txt3"))


def test_repair_ends_when_the_program_stops(client):
    stop = threading.Event(); stop.set()
    with SessionLocal() as db: assert MS.repair(db, stop=stop) == 0


def test_public_counts_are_shared_and_reports_are_not(client, monkeypatch):
    monkeypatch.setattr(RK, "COUNTS_SEC", 60); RK._COUNTS.clear()
    with SessionLocal() as db:
        a = _author(db); db.add(M.Post(id="cnt1", author_id=a, kind="thought", text="x", at=M.now_ms())); db.commit()
        assert RK.engagement_counts(db, ["cnt1"])["cnt1"]["reactions"] == 0
        db.add(M.PostReaction(post_id="cnt1", user_id=a, key="love", at=M.now_ms()))
        db.add(M.Report(id="rep1", target="cnt1", reason="spam", reporter_id=a, status="open", at=M.now_ms())); db.commit()
        got = RK.engagement_counts(db, ["cnt1"])["cnt1"]; assert got["reactions"] == 0 and got["reports"] == 1
        RK._COUNTS.clear(); assert RK.engagement_counts(db, ["cnt1"])["cnt1"]["reactions"] == 1
    RK._COUNTS.clear()
