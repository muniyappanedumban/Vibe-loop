"""EM-25-028 crash-free sessions: sessions counted once, a fatal crash marks its session once, percentage vs 99.5 % target."""
from app.ratelimit import limiter

def test_crash_free_rate(client, admin, riya):
    for i in range(200): assert client.post("/client-sessions", json={"sessionId": f"sess{i:05d}", "platform": "android"}).json()["ok"]
    assert client.post("/client-sessions", json={"sessionId": "sess00001"}).json().get("duplicate")       # counted once
    crash = {"source": "mobile", "message": "TypeError: x", "fatal": True, "sessionId": "sess00007"}
    client.post("/client-errors", json=crash); client.post("/client-errors", json=crash)                # same session twice
    client.post("/client-errors", json={**crash, "fatal": False, "sessionId": "sess00008"})            # non-fatal: not a crash
    r = client.get("/admin/quality/crash-free?days=7", headers=admin).json()
    assert r["sessions"] == 200 and r["crashed"] == 1 and r["crashFreePct"] == 99.5 and r["meetsTarget"] is True and r["target"] == 99.5
    client.post("/client-errors", json={**crash, "sessionId": "sess00009"})
    r = client.get("/admin/quality/crash-free?days=7", headers=admin).json(); assert r["crashFreePct"] == 99.0 and r["meetsTarget"] is False
    assert client.get("/admin/quality/crash-free", headers=riya).status_code == 403
    assert client.post("/client-sessions", json={"sessionId": "bad id!"}).status_code == 422
