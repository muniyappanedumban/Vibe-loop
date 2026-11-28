import time
from app import theme_schedule as TS

def _e(**k):
    now = int(time.time() * 1000)
    return {"id": "diwali", "name": "Diwali", "module": "social", "accent": "#FF9933", "startAt": now - 1000, "endAt": now + 86400_000, **k}

def test_schedule_applies_and_validates(client, admin):
    assert client.put("/admin/theme/schedule", headers=admin, json={"schedule": [_e(endAt=0)]}).status_code == 422
    assert client.put("/admin/theme/schedule", headers=admin, json={"schedule": [_e(accent="red")]}).status_code == 422
    assert client.put("/admin/theme/schedule", headers=admin, json={"schedule": [_e(preset="nope")]}).status_code == 422
    r = client.put("/admin/theme/schedule", headers=admin, json={"schedule": [_e()]}); assert r.status_code == 200, r.text
    cfg = client.get("/app-config").json()
    assert cfg["theme"]["social"]["accent"] == "#FF9933" and cfg["themeEvent"]["id"] == "diwali"
    assert client.get("/admin/theme/schedule", headers=admin).json()["activeNow"] == ["diwali"]
    # zone-limited entry outside the viewer's zone does nothing
    client.put("/admin/theme/schedule", headers=admin, json={"schedule": [_e(zones=["NOPE"])]})
    assert "themeEvent" not in client.get("/app-config").json()
    client.put("/admin/theme/schedule", headers=admin, json={"schedule": []})

def test_future_entry_inactive():
    now = int(time.time() * 1000)
    assert TS.active([_e(startAt=now + 10_000, endAt=now + 20_000)], "IN-SOUTH") == []

def test_contrast_report_and_appearance(client, admin):
    r = client.get("/admin/theme/contrast", headers=admin).json()["report"]
    assert all(p["pass"] for p in r["social"] if p["enforced"])
    assert client.put("/admin/config/base", headers=admin, json={"theme": {"social": {"appearance": "dark"}}}).status_code == 200
    assert client.put("/admin/config/base", headers=admin, json={"theme": {"social": {"appearance": "neon"}}}).status_code == 422
    assert client.put("/admin/config/base", headers=admin, json={"theme": {"chat": {"surface": "#000000", "ink": "#111111", "bg": "#FFFFFF"}}}).status_code == 422
