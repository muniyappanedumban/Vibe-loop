"""How many phones use VibeLoop (GET /admin/installs): numbers only."""
from app import models as M
from app.cache import cache
from app.db import SessionLocal

DAY = 86_400_000

def test_counts(client, admin, riya):
    assert client.get("/admin/installs", headers=riya).status_code == 403
    cache.clear(); now = M.now_ms(); a = client.get("/admin/installs", headers=admin).json()
    with SessionLocal() as db:
        s = lambda dev, age, **k: db.add(M.AuthSession(user_id="usr_riya", device_id=dev, created_at=now - age, last_seen=now - k.pop("seen", 0), **k))  # noqa: E731
        s("phone-new", 0); s("phone-new", 0)                              # one phone, two sign-ins
        s("phone-old", 60 * DAY); s("phone-old", 0)                       # an older phone signing in again isn't new
        s("phone-out", 0, revoked_at=now); s("phone-quiet", 20 * DAY, seen=20 * DAY); s("", 0)
        db.add(M.PushToken(token="t-ios", user_id="usr_riya", platform="ios", provider="expo")); db.commit()
    assert client.get("/admin/installs", headers=admin).json() == a      # kept for 10 minutes
    cache.clear(); r = client.get("/admin/installs", headers=admin); b = r.json()
    grew = {k: b["activeDevices"][k] - a["activeDevices"][k] for k in ("day", "week", "month")}
    assert grew == {"day": 2, "week": 2, "month": 3} and b["pushDevices"]["ios"] == a["pushDevices"]["ios"] + 1
    assert len(b["newDevicesByDay"]) == 14 and b["newDevicesByDay"][-1]["count"] == a["newDevicesByDay"][-1]["count"] + 2      # phone-new, phone-out
    assert "phone-" not in r.text and "riya" not in r.text
