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

def test_sign_in_records_go_after_their_time(client, admin):
    P = "/admin/retention/policy"; at = M.now_ms() - OLD; db = SessionLocal()
    db.add_all([M.SecurityEvent(user_id="u4", kind="t_old", at=at, ip="1.2.*.*"), M.SecurityEvent(user_id="u4", kind="t_new", ip="1.2.*.*"),
                M.OtpRequest(id="otp_t_no", user_id="u4", identifier="x", ip="1.2.3.4", at=at), M.OtpRequest(id="otp_t_yes", user_id="u4", identifier="x", ip="1.2.3.4", at=at, verified=True),
                M.AuthSession(id="ses_t_old", user_id="u4", device_id="t", ip="1.2.*.*", created_at=at, last_seen=at)]); db.commit(); db.close()
    kinds = lambda d: {e.kind for e in d.query(M.SecurityEvent).filter(M.SecurityEvent.kind.in_(("t_old", "t_new")))}  # noqa: E731
    assert client.put(P, headers=admin, json={"securityLogsDays": 90}).status_code == 400      # the law asks for a year
    client.post("/admin/retention/run?dryRun=false", headers=admin)
    db = SessionLocal(); assert kinds(db) == {"t_old", "t_new"}; db.close()      # 0 keeps everything
    try:
        assert client.put(P, headers=admin, json={"securityLogsDays": 365}).status_code == 200
        assert any(i["days"] == 365 and i["what"].startswith("Sign-in") for i in client.get("/retention/policy").json()["items"])
        client.post("/admin/retention/run?dryRun=false", headers=admin)
    finally: client.put(P, headers=admin, json={"securityLogsDays": 0})
    db = SessionLocal()
    try: assert kinds(db) == {"t_new"} and not db.get(M.OtpRequest, "otp_t_no") and db.get(M.OtpRequest, "otp_t_yes").ip == "" and db.get(M.AuthSession, "ses_t_old").ip == ""
    finally: db.close()


def test_rbac(client, admin):
    mod = _as(client, "moderator")
    assert client.get("/admin/retention/policy", headers=mod).status_code == 403
    assert client.post("/admin/retention/run", headers=mod).status_code == 403
    assert client.get("/admin/privacy/users/u4/export", headers=mod).status_code == 403
    assert client.post("/admin/privacy/purge-due/privacy", headers=mod).status_code == 403
    assert client.post("/admin/privacy/purge-due/privacy", headers=admin).status_code == 200
