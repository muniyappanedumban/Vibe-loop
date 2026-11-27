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


def test_availability_rollup(client, admin, riya, monkeypatch):
    """EM-25-029: finished minutes roll up per IST day; 5xx count against 99.9 %; each minute counted once."""
    from app import observability as O
    from app.db import SessionLocal
    now = O._minute()
    rows = [{"minute": (now - 3) * 60_000, "n": 5000, "e5": 2}, {"minute": (now - 2) * 60_000, "n": 5000, "e5": 3}, {"minute": now * 60_000, "n": 7, "e5": 7}]
    monkeypatch.setattr(O, "_series", lambda minutes=60: rows)
    with SessionLocal() as db:
        assert O.rollup_availability(db) == 2          # the current, unfinished minute is not counted
        assert O.rollup_availability(db) == 0          # nothing counted twice
    r = client.get("/admin/quality/availability?days=3", headers=admin).json()
    assert r["requests"] == 10000 and r["errors5xx"] == 5 and r["availabilityPct"] == 99.95 and r["meetsTarget"] is True
    assert client.get("/admin/quality/availability", headers=riya).status_code == 403
