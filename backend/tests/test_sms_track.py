"""SMS delivery tracking (vibeloop6, 20 Dec, switch smsTrack OFF): status per sign-in SMS, MSG91 delivery reports, masked desk. No real SMS."""
from app.db import SessionLocal
from app import models as M, sms_track as T


def test_off_by_default_and_404(client, admin):
    assert T.BASE["features"]["smsTrack"] is False
    assert client.get("/admin/otp/sms/rates", headers=admin).status_code == 404
    assert client.post("/hooks/msg91/dlr?token=x", json={}).status_code == 404


def test_record_report_desk_and_rates(client, admin, monkeypatch):
    monkeypatch.setattr(T, "on", lambda db: True)
    db = SessionLocal()
    T.record(db, "otp_a", "+919876543210", {"ok": True, "requestId": "r1", "plug": "msg91"})
    T.record(db, "otp_b", "+919812345678", {"ok": True, "requestId": "r2", "plug": "msg91"})
    T.record(db, "otp_c", "+919800000111", {"ok": False, "message": "MSG91 refused"})
    row = db.get(M.KV, ("sms_status", "otp_a")).value
    assert row["to"] == "+91 98•••••210" and "9876543210" not in str(row) and row["status"] == "accepted"
    db.close()
    assert client.post("/hooks/msg91/dlr?token=x", json={}).status_code == 403      # no token set: refused
    assert client.put("/admin/otp/sms/settings", json={"token": "tok123"}, headers=admin).status_code == 200
    assert client.post("/hooks/msg91/dlr?token=bad", json={}).status_code == 403
    r = client.post("/hooks/msg91/dlr?token=tok123", json={"data": [{"requestId": "r1", "report": [{"status": "1"}]}, {"requestId": "r2", "report": [{"status": "16", "desc": "DLT template mismatch"}]}]})
    assert r.json()["matched"] == 2
    rows = {x["id"]: x for x in client.get("/admin/otp/sms", headers=admin).json()}
    assert rows["otp_a"]["status"] == "delivered" and rows["otp_b"]["status"] == "failed" and rows["otp_b"]["reason"] == "DLT template mismatch"
    assert [x["id"] for x in client.get("/admin/otp/sms?q=98765 43210", headers=admin).json()] == ["otp_a"]
    assert [x["id"] for x in client.get("/admin/otp/sms?q=111", headers=admin).json()] == ["otp_c"]
    assert {x["id"] for x in client.get("/admin/otp/sms?status=failed", headers=admin).json()} == {"otp_b", "otp_c"}
    h = client.get("/admin/otp/sms/rates", headers=admin).json()["hour"]
    assert h["sent"] == 3 and h["delivered"] == 1 and h["failed"] == 2 and h["deliveredPct"] == 33


def test_old_accepted_becomes_unknown():
    assert T.status_of({"status": "accepted", "at": 0}, T.HOUR + 1) == "unknown"
    assert T.status_of({"status": "accepted", "at": 0}, 10) == "pending"
