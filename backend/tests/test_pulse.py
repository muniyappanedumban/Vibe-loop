"""EM-22 Vibe Pulse: overview sections, aggregate telemetry (no ids stored), RBAC."""
from app.db import SessionLocal
from app import models as M


def test_overview_and_telemetry(client, admin, riya):
    assert client.post("/telemetry/session", headers=riya, json={"appVersion": "2.4.1", "platform": "android", "previousSessionCrashed": True}).json()["ok"]
    client.post("/telemetry/session", headers=riya, json={"appVersion": "2.4.1", "platform": "android", "module": "hush"})
    client.post("/telemetry/event", headers=riya, json={"kind": "module_switch", "to": "hush"})
    client.post("/telemetry/event", headers=riya, json={"kind": "playback", "startupMs": 800, "rebuffers": 1})
    assert client.post("/telemetry/session", headers=riya, json={"appVersion": "x", "platform": "android"}).status_code == 422
    assert client.post("/telemetry/session", json={"appVersion": "1.0", "platform": "web"}).status_code == 401
    assert client.get("/admin/pulse/overview", headers=riya).status_code == 403
    r = client.get("/admin/pulse/overview?days=7", headers=admin).json()
    assert set(r) >= {"people", "modules", "content", "messaging", "calls", "support", "push", "money", "storage", "database", "app"}
    assert r["money"]["serviceOrders"] == 0 and r["money"]["serviceRevenueByDay"] == {}
    assert r["app"]["sessions"] == 2 and r["app"]["crashFreeShare"] == 0.5 and r["app"]["versions"][0] == {"platform": "android", "version": "2.4.1", "sessions": 2}
    assert r["modules"]["switchesToHush"] == 1 and r["app"]["playbackStartMsAvg"] == 800 and r["database"]["probeMs"] is not None
    with SessionLocal() as db:
        assert all("usr_riya" not in str(k.value) for k in db.query(M.KV).filter(M.KV.ns == "pulse"))  # no ids stored
