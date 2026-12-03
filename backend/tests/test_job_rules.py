"""Jobs: who applies never pays, a job can be reported, old applications go."""
import pytest
from fastapi import HTTPException
from app import config_resolver as R, job_board as J, job_expire as X, models as M
from app.cache import cache
from app.db import SessionLocal
from app.report_target import state

@pytest.mark.parametrize("t,ok", [("Registration fee 500 before joining", False), ("Pay a security deposit", False), ("Training charges apply", False), ("No registration fee", True), ("We never ask for any registration fee or security deposit", True),
    ("No experience needed. Registration fee 200", False), ("Joining bonus", True), ("Cook, training given", True), ("", True)])
def test_who_applies_never_pays(t, ok):
    if ok: return J._no_fee(t, None)
    with pytest.raises(HTTPException) as e: J._no_fee(t)
    assert e.value.status_code == 422

def test_old_applications_go_unless_a_complaint_is_open(client, monkeypatch):
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); now = M.now_ms(); day = 86_400_000
    with SessionLocal() as db:
        db.query(M.Report).filter(M.Report.reporter_id.in_(["u1", "u2", "u3"])).update({"status": "resolved"}, synchronize_session=False); db.query(M.Ticket).filter(M.Ticket.reporter_id.in_(["u1", "u2", "u3"])).update({"status": "closed"}, synchronize_session=False)
        jobs = [M.JobPost(owner_id="u1", title="Cook", status=s, closed_at=c) for s, c in (("closed", now - 200 * day), ("closed", now - 100 * day), ("open", None))]
        db.add_all(jobs); db.flush(); old = jobs[0].id; assert state(db, f"job:{old}") == "here" and state(db, "job:nope") == "gone"
        apps = [M.JobApplication(job_id=j.id, applicant_id="u2") for j in jobs]; db.add_all(apps); db.flush(); ids = [a.id for a in apps]
        count = lambda dry=True, d=180: X.run(db, dry, now, d)   # noqa: E731
        base = count(); assert base >= 1 and count(d=0) == 0 and count(False) == 0 and db.get(M.JobApplication, ids[0], populate_existing=True)      # OFF: counted, not deleted
        for who, target in (("u2", "user:u1"), ("u1", "u2"), ("u3", f"job:{old}"), ("u2", "post:gone")):      # either way, the job, about something that is gone
            r = M.Report(reporter_id=who, target=target, reason="x"); db.add(r); db.flush(); assert count() == base - 1, target
            r.status = "resolved"; db.flush(); assert count() == base
        r = M.Report(reporter_id="u2", target="user:u3", reason="x"); db.add(r); db.flush(); assert count() == base; r.status = "resolved"      # about somebody else
        t = M.Ticket(code="VLJOBX", reporter_id="u1", category="harassment", target_type="user", target_id="u2", status="reviewing"); db.add(t); db.flush(); assert count() == base - 1
        t.status = "closed"; m = M.ChatMsg(conv_id="cv_u1", sender="u1", text="x"); db.add(m); db.flush()
        t = M.Ticket(code="VLJOBY", reporter_id="u2", category="harassment", target_type="message", target_id=m.id, status="open"); db.add(t); db.flush(); assert count() == base - 1      # a message by the one who posted the job
        t.status = "closed"; db.flush(); monkeypatch.setitem(R.BASE["features"], "jobApplicationsExpire", True); cache.clear()
        assert count(False) == base; db.expire_all(); assert [db.get(M.JobApplication, i) is None for i in ids] == [True, False, False]; db.rollback()
    cache.clear()
