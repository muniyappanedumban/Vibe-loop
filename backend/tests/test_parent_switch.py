"""The owner's parental consent switch: OFF, and it can be turned on for everyone, for one region or one city. One person: a recorded consent, never a rule of their own."""
from app import config_resolver as R, models as M
from app.db import SessionLocal
from app.user_app import setting


def test_off_and_on_by_place(client, admin):
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.city, u.state, u.country = "New Delhi", "DL", "IN"; db.commit()
    def now():
        with SessionLocal() as db: return setting(db, "safety.parentalConsent", db.get(M.User, "usr_riya"))
    def put(key, v):
        r = client.put(f"/admin/config/{key}", headers=admin, json={"safety": {"parentalConsent": v}}); assert r.status_code == 200, (key, r.text)
    with SessionLocal() as db: zone = next(z for z, x in R.zones(db).items() if "DL" in (x.get("states") or []))
    assert now() is False
    put("city:mumbai", True); assert now() is False
    put(f"zone:{zone}", True); assert now() is True
    put("city:new-delhi", False); assert now() is False
    assert client.put("/admin/config/user:usr_riya", headers=admin, json={"safety": {"parentalConsent": True}}).status_code == 400 and now() is False
