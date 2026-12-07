"""The leader locks of a process can end while a round still runs, so another process may start the same round: nobody gets a push twice."""
import pytest
from sqlalchemy import select, text
from app import models as M, notif_rules as N, push
from app.addons import routes_addons_b15 as B15, routes_addons_b8 as B8
from app.db import SessionLocal

PAST = 1000


def _ready(what: str):
    """(the row that is due, the job's round)"""
    if what == "remind": return B8.Reminder(from_id="u1", to_id="usr_riya", note="x", due_at=M.now_ms() - 60_000, status="pending"), B8.deliver_due      # a minute late: over a day late is listed without a push (deliver_due)
    if what == "wake": return B15.B15WakeCall(from_id="u1", to_id="usr_riya", note="x", due_at=PAST, status="pending"), B15.ring_due
    if what == "digest": return M.KV(ns="notif_digest", key="usr_riya", value={"items": ["a"], "since": PAST}), N.digest_due
    return M.KV(ns=N.QUIET_NS, key="usr_riya", value={"items": [{"title": "a"}]}), N.quiet_due


@pytest.mark.parametrize("what", ["remind", "wake", "digest", "quiet"])
def test_what_another_process_is_sending_is_left_alone(client, monkeypatch, what):
    sent = []; note = lambda uid, *a, **k: sent.append(uid)  # noqa: E731
    monkeypatch.setattr(B8, "push", note); monkeypatch.setattr(B15, "push", note); monkeypatch.setattr(push, "queue", note); monkeypatch.setattr(push, "in_quiet_hours", lambda s: False)
    row, round_ = _ready(what); cls = type(row)
    with SessionLocal() as db:
        if what in ("digest", "quiet"): row = db.merge(row)
        else: db.add(row)
        db.commit(); key = [getattr(row, c.name) for c in cls.__table__.primary_key]; same = [c == v for c, v in zip(cls.__table__.primary_key, key)]
    with SessionLocal() as other, SessionLocal() as db:
        other.execute(select(cls).where(*same).with_for_update()).all()
        db.execute(text("SET lock_timeout = '500ms'"))
        try: round_(db)
        except Exception: db.rollback()      # the old code waited for the row here, after the push had gone
        finally: db.execute(text("SET lock_timeout = 0")); db.commit()
        assert "usr_riya" not in sent
        other.rollback(); round_(db); assert sent.count("usr_riya") == 1
        round_(db); assert sent.count("usr_riya") == 1
