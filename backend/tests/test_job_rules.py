"""Jobs: who applies never pays, a job can be reported, old applications go."""
import pytest
from fastapi import HTTPException
from app import job_board as J, models as M, routes_retention as RR
from app.db import SessionLocal
from app.report_target import state

@pytest.mark.parametrize("t,ok", [("Registration fee 500 before joining", False), ("Pay a security deposit", False), ("Training charges apply", False), ("No registration fee", True), ("We never ask for any registration fee or security deposit", True),
    ("No experience needed. Registration fee 200", False), ("Joining bonus", True), ("Cook, training given", True), ("", True)])
def test_who_applies_never_pays(t, ok):
    if ok: return J._no_fee(t, None)
    with pytest.raises(HTTPException) as e: J._no_fee(t)
    assert e.value.status_code == 422

def test_old_applications_go_and_a_job_can_be_reported(client):
    with SessionLocal() as db:
        now = M.now_ms(); jobs = [M.JobPost(owner_id="u1", title="Cook", status=s, closed_at=c) for s, c in (("closed", now - 200 * RR.DAY), ("closed", now - 100 * RR.DAY), ("open", None))]
        db.add_all(jobs); db.flush(); assert state(db, f"job:{jobs[0].id}") == "here" and state(db, "job:nope") == "gone"
        apps = [M.JobApplication(job_id=j.id, applicant_id="u2") for j in jobs]; db.add_all(apps); db.flush(); ids = [a.id for a in apps]
        name, count, gone = next(t for t in RR._targets(db, {**RR.DEFAULTS, "cvAfterJobCloseDays": 180}, now) if t[0] == "jobApplications")
        assert db.scalar(count) == 1 and db.execute(gone).rowcount == 1; db.expire_all()
        assert [db.get(M.JobApplication, i) is None for i in ids] == [True, False, False]
        assert not [t for t in RR._targets(db, {**RR.DEFAULTS, "cvAfterJobCloseDays": 0}, now) if t[0] == "jobApplications"]; db.rollback()
