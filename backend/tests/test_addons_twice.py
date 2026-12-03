"""Two requests that make the same add-on row at the same moment: neither gets a 500 (Chat Flame, first opening, 3 Dec)."""
from datetime import datetime, timezone
import pytest
from sqlalchemy import event
from app import models as M
from app.addons import routes_addons_b12 as B12, routes_addons_b14 as B14, routes_addons_b17 as B17
from app.db import SessionLocal, engine


@pytest.fixture
def meanwhile():
    """meanwhile(row): right after the first look for such a row, somebody else saves it."""
    undo = []
    def arm(row):
        done = []; table = row.__table__.name
        def other(conn, cur, sql, *_):
            if done or not sql.lstrip().upper().startswith("SELECT") or f"FROM {table}" not in sql: return
            done.append(1)
            with SessionLocal() as db: db.add(row); db.commit()
        event.listen(engine, "after_cursor_execute", other); undo.append(other); return done
    yield arm
    for f in undo: event.remove(engine, "after_cursor_execute", f)


def test_chat_flame_opened_twice(client, riya, meanwhile):
    with SessionLocal() as db: db.query(B14.B14StreakBest).filter_by(conv_id="cv_u1").delete(); db.commit()
    done = meanwhile(B14.B14StreakBest(conv_id="cv_u1", best=4, best_end="2026-01-01", current=0))
    r = client.get("/addons/b14/convs/cv_u1/streak?tz=0", headers=riya); assert done and r.status_code == 200 and r.json()["best"] >= 4


def test_a_milestone_found_twice_is_told_once(client, monkeypatch, meanwhile):
    told = []; monkeypatch.setattr(B12, "push", lambda *a, **k: told.append(a)); monkeypatch.setattr(B12, "THRESHOLDS", (1,))
    with SessionLocal() as db:
        db.query(B12.B12Milestone).filter_by(user_id="u1").delete(); db.merge(M.Edge(user_id="usr_riya", kind="follow", target="u1")); db.commit()
        done = meanwhile(B12.B12Milestone(user_id="u1", threshold=1)); assert B12.detect(db, ["u1"]) == 0 and done and told == []


def test_an_anniversary_is_told_once(client, monkeypatch, meanwhile):
    told = []; monkeypatch.setattr(B17, "push", lambda *a, **k: told.append(a)); monkeypatch.setattr(B17, "anniv_info", lambda db, c: {"isToday": True, "years": 1, "stats": {"messages": 1}})
    with SessionLocal() as db:
        c = db.get(M.Conv, "cv_weekend"); done = meanwhile(B17.B17AnnivReminder(conv_id=c.id, year=datetime.now(timezone.utc).year, sent=0))
        assert B17.remind_one(db, c) == 0 and done and told == []; db.commit()


def test_a_double_tap_is_a_conflict(client, riya, meanwhile):
    """One of the others, all answered in one place (main.py)."""
    with SessionLocal() as db: db.query(B14.B14NightOwl).filter_by(user_id="usr_riya").delete(); db.commit()
    done = meanwhile(B14.B14NightOwl(user_id="usr_riya", start_min=60, end_min=300))
    assert client.put("/addons/b14/night-owl", headers=riya, json={"enabled": True, "startMin": 60, "endMin": 300, "tzOffsetMin": 330}).status_code == 409 and done
