"""ENT-12 scheduled retention + DSAR due dates; ENT-13 breach register."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login


def test_dsar_due_and_scheduled_run(client, admin, monkeypatch):
    db = SessionLocal(); db.add(M.PrivacyRequest(user_id="u4", kind="access", at=M.now_ms() - 40 * 86_400_000)); db.add(M.PrivacyRequest(user_id="u4", kind="deletion")); db.commit(); db.close()
    q = client.get("/admin/privacy/queue", headers=admin).json(); assert q[0]["overdue"] and not q[-1]["overdue"]
    assert client.put("/admin/retention/policy", json={"dsarDueDays": 0}, headers=admin).status_code == 400
    assert client.put("/admin/retention/policy", json={"scheduled": True, "readNoticesDays": 365}, headers=admin).json()["scheduled"]
    import datetime as dt
    from app import routes_retention as RT
    class FakeDT(dt.datetime):
        @classmethod
        def now(cls, tz=None): return dt.datetime(2026, 11, 27, 3, 0, tzinfo=dt.timezone.utc)
    monkeypatch.setattr(dt, "datetime", FakeDT)
    n = {"i": 0}
    class S:
        def wait(self, t): n["i"] += 1; return n["i"] > 2
    RT.retention_loop(S(), 0)
    db = SessionLocal(); runs = db.query(M.Audit).filter_by(action="retention.run", actor="system:retention").count(); db.close()
    assert runs == 1  # ran once that day, not twice

def test_breach_register(client, admin, riya):
    b = client.post("/admin/privacy/breaches", json={"title": "Leaked export bucket", "dataTypes": ["email", "phone"], "userIds": ["usr_riya"],
                                                      "discoveredAt": M.now_ms() - 80 * 3_600_000}, headers=admin).json()
    assert b["boardOverdue"] and b["usersPending"] and b["usersAffected"] == 1 == b["usersListed"] and b["userIds"] is None      # who is affected isn't repeated
    from app import alert_sink as AS
    db = SessionLocal(); assert any(a["key"] == "breach_board_notice" and a["firing"] for a in AS.current_alerts(db)); db.close()
    assert client.patch(f"/admin/privacy/breaches/{b['id']}", json={"status": "resolved"}, headers=admin).status_code == 400
    assert client.patch(f"/admin/incidents/{b['id']}", json={"status": "resolved"}, headers=admin).status_code == 409      # nor by the general page
    client.post(f"/admin/privacy/breaches/{b['id']}/notify-users", json={"message": "We found an exposed file that included your email and phone. Change your password."}, headers=admin)
    db = SessionLocal(); assert db.query(M.Notice).filter(M.Notice.user_id == "usr_riya", M.Notice.title.like("%security incident%")).count() == 1; db.close()
    url = f"/admin/privacy/breaches/{b['id']}"; say = {"message": "Please change your password today, and read the notice."}
    assert client.post(url + "/notify-users", json=say, headers=admin).status_code == 409      # a second press sends nothing
    r = client.patch(url, json={"addUserIds": ["u5", "usr_riya", "gone"]}, headers=admin).json(); assert r["usersPending"] and r["usersListed"] == 3
    assert client.patch(url, json={"boardNotifiedAt": M.now_ms(), "status": "resolved"}, headers=admin).status_code == 400      # somebody hasn't been told
    assert client.post(url + "/notify-users", json=say, headers=admin).json()["usersNotified"] == 2      # only the new person
    client.patch(url, json={"addUserIds": ["gone2"]}, headers=admin); r = client.post(url + "/notify-users", json=say, headers=admin).json()
    assert r["sentNow"] == 0 and not r["usersPending"]      # no such account: the list still ends
    db = SessionLocal(); assert [db.query(M.Notice).filter(M.Notice.user_id == x, M.Notice.title.like("%security incident%")).count() for x in ("usr_riya", "u5")] == [1, 1]; db.close()
    r = client.patch(f"/admin/privacy/breaches/{b['id']}", json={"boardNotifiedAt": M.now_ms(), "boardReference": "DPB-123", "status": "resolved"}, headers=admin).json()
    assert r["status"] == "resolved" and not r["boardOverdue"] and r["usersNotified"] == 2
    db = SessionLocal(); acts = {a.action for a in db.query(M.Audit).filter(M.Audit.action.like("breach.%"))}; db.close()
    assert acts == {"breach.open", "breach.notify_users", "breach.update"}

def test_a_breach_notice_that_stops_half_way_goes_on_from_there(client, admin, monkeypatch):
    import pytest
    from app import breaches as B
    who = ["u5", "usr_riya", "u4"]; monkeypatch.setattr(B, "AT_ONCE", 1)
    b = client.post("/admin/privacy/breaches", json={"title": "Two groups", "userIds": who}, headers=admin).json()
    url = f"/admin/privacy/breaches/{b['id']}/notify-users"; say = {"message": "Half-way notice: please change your password today."}; real = B.audit; n = []
    def stops(*a):
        n.append(1)
        if len(n) == 2: raise RuntimeError("stopped")
        return real(*a)
    monkeypatch.setattr(B, "audit", stops)
    with pytest.raises(RuntimeError): client.post(url, json=say, headers=admin)
    def told():
        with SessionLocal() as db: return [db.query(M.Notice).filter_by(user_id=x, body=say["message"]).count() for x in who]
    assert told() == [1, 0, 0]
    r = client.post(url, json=say, headers=admin).json(); assert r["sentNow"] == 2 and r["usersNotified"] == 3 and not r["usersPending"] and told() == [1, 1, 1]
    assert [x["note"] for x in r["timeline"]].count("notified 1 users") == 3      # the stopped press is in the timeline too
    assert client.post(url, json=say, headers=admin).status_code == 409

def test_rbac(client, riya):
    db = SessionLocal(); u = db.get(M.User, "u5"); u.role = "moderator"; db.commit(); email = u.email; db.close()
    h = login(client, email)
    for hd in (h, riya):
        assert client.get("/admin/privacy/breaches", headers=hd).status_code == 403
        assert client.get("/admin/privacy/queue", headers=hd).status_code == 403
