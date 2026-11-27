from app.db import SessionLocal
from app import models as M
from tests.conftest import login

OLD = 400 * 86_400_000


def _as(client, role):
    db = SessionLocal(); u = db.get(M.User, "u5"); u.role = role; db.commit(); email = u.email; db.close()
    return login(client, email)

def test_staff_export_is_audited(client, admin):
    r = client.get("/admin/privacy/users/u4/export", headers=admin)
    assert r.status_code == 200 and r.json()["account"]["id"] == "u4"
    db = SessionLocal(); row = db.query(M.Audit).filter_by(action="privacy.export").order_by(M.Audit.id.desc()).first()
    assert "staff DSAR export" in row.detail; db.close()
    assert client.get("/admin/privacy/users/nope/export", headers=admin).status_code == 404

def test_policy_validation_and_run(client, admin):
    assert client.put("/admin/retention/policy", json={"posts": 30}, headers=admin).status_code == 400
    assert client.put("/admin/retention/policy", json={"readNoticesDays": 5}, headers=admin).status_code == 400
    assert client.put("/admin/retention/policy", json={"readNoticesDays": 365}, headers=admin).json()["readNoticesDays"] == 365
    db = SessionLocal(); now = M.now_ms()
    db.add_all([M.Notice(user_id="u4", kind="x", title="old read", body="", read=True, at=now - OLD),
                M.Notice(user_id="u4", kind="x", title="old unread", body="", read=False, at=now - OLD),
                M.Notice(user_id="u4", kind="x", title="new read", body="", read=True, at=now)]); db.commit(); db.close()
    dry = client.post("/admin/retention/run", headers=admin).json()
    assert dry["dryRun"] and dry["wouldDelete"]["readNotices"] >= 1
    real = client.post("/admin/retention/run?dryRun=false", headers=admin).json()
    assert real["deleted"]["readNotices"] == dry["wouldDelete"]["readNotices"]
    db = SessionLocal(); titles = {n.title for n in db.query(M.Notice).filter_by(user_id="u4")}; db.close()
    assert "old read" not in titles and {"old unread", "new read"} <= titles
    db = SessionLocal(); assert db.query(M.Audit).filter_by(action="retention.run").count() == 1; db.close()

def test_rbac(client, admin):
    mod = _as(client, "moderator")
    assert client.get("/admin/retention/policy", headers=mod).status_code == 403
    assert client.post("/admin/retention/run", headers=mod).status_code == 403
    assert client.get("/admin/privacy/users/u4/export", headers=mod).status_code == 403
    assert client.post("/admin/privacy/purge-due/privacy", headers=mod).status_code == 403
    assert client.post("/admin/privacy/purge-due/privacy", headers=admin).status_code == 200
