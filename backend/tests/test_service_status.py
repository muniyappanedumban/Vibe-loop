# EM-17-128 public service status: works signed out and in maintenance, staff notices raise a part, internal text never leaks.
from app import service_status

def test_status_public_and_notices(client, riya, admin):
    service_status._cache.update(at=0.0, v=None)
    r = client.get("/status/public").json()
    assert r["overall"] == "operational" and r["parts"]["database"] == "operational" and r["notices"] == []
    assert {"api", "database"} <= set(r["checked"]) and not {"payments", "notifications", "calls", "media"} & set(r["checked"])      # what nobody measured is never called checked
    assert client.put("/admin/status/notices", headers=riya, json=[]).status_code == 403
    ok = client.put("/admin/status/notices", headers=admin, json=[{"title": "Calls are slow", "body": "We're on it.", "level": "degraded", "part": "calls"}])
    assert ok.status_code == 200, ok.text
    r = client.get("/status/public").json()
    assert r["overall"] == "degraded" and r["parts"]["calls"] == "degraded" and r["notices"][0]["title"] == "Calls are slow"
    client.put("/admin/status/notices", headers=admin, json=[])

def test_status_public_during_maintenance(client, admin):
    from tests.test_user_app import put
    put(client, admin, "base", {"access": {"maintenance": True, "maintenanceMessage": "Brb"}})
    try:
        service_status._cache.update(at=0.0, v=None)
        r = client.get("/status/public"); assert r.status_code == 200 and r.json()["overall"] == "maintenance"
        assert client.get("/conv", headers=admin).status_code != 503   # staff unaffected (sanity)
    finally: put(client, admin, "base", {"access": {"maintenance": False}})
