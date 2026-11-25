# Mood lifetime follows the admin setting limits.statusHours, and old Moods are purged.
from app import models as M
from app.db import SessionLocal
from app.routes_chat import purge_moods

def test_mood_duration_follows_admin_setting(client, riya, admin):
    s = client.post("/status", headers=riya, json={"kind": "text", "text": "hi", "audience": "public"}).json()
    assert s["expiresAt"] - s["at"] == 24 * 3600_000
    db = SessionLocal(); row = db.get(M.Status, s["id"]); row.at = M.now_ms() - 3 * 3600_000; db.commit(); db.close()
    r = client.put("/admin/config/base", headers=admin, json={"limits": {"statusHours": 2}}); assert r.status_code == 200, r.text
    assert s["id"] not in [x["id"] for x in client.get("/status", headers=riya).json()]
    r = client.put("/admin/config/base", headers=admin, json={"limits": {"statusHours": 6}}); assert r.status_code == 200, r.text
    assert s["id"] in [x["id"] for x in client.get("/status", headers=riya).json()]

def test_purge_removes_moods_past_max_lifetime(client, riya):
    s = client.post("/status", headers=riya, json={"kind": "text", "text": "old"}).json()
    db = SessionLocal(); db.get(M.Status, s["id"]).at = M.now_ms() - 73 * 3600_000; db.commit()
    assert purge_moods(db) >= 1 and db.get(M.Status, s["id"]) is None; db.close()
