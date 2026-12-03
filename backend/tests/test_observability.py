from app import observability as O


def test_client_errors_are_scrubbed_and_listed(client, admin):
    r = client.post("/client-errors", json={"source": "mobile", "message": "TypeError at https://x?token=abc123 for riya@vibeloop.app",
                                            "stack": "Bearer eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ1c3JfcmVhbCJ9.sig", "route": "Feed", "platform": "android", "fatal": True})
    assert r.status_code == 200
    d = client.get("/admin/observability", headers=admin).json()
    e = next(x for x in d["errors"] if x["source"] == "mobile")
    assert "abc123" not in str(e) and "riya@vibeloop.app" not in str(e) and "eyJ" not in e["stack"]
    assert e["route"] == "Feed" and d["sentry"] is False


def test_metrics_and_alert_rules(client, admin, riya):
    for _ in range(3): client.get("/bootstrap", headers=riya)
    d = client.get("/admin/observability", headers=admin).json()
    assert d["lastHour"]["requests"] >= 3 and d["lastHour"]["p95ms"] is not None
    keys = {a["key"] for a in d["alerts"]}
    assert {"http_5xx", "latency_p95", "client_crashes", "push_failures", "backup_age"} <= keys
    rows = [{"n": 100, "e5": 10, "b100": 90, "binf": 10}]
    fired = {a["key"] for a in O.alerts(rows) if a["firing"]}
    assert "http_5xx" in fired and "latency_p95" in fired


def test_server_exception_is_captured(client, admin, monkeypatch):
    from app import routes_vitals as V
    def boom(*a, **k): raise RuntimeError("probe exploded secret=xyz")
    monkeypatch.setattr(V, "_backups", boom)
    import pytest
    with pytest.raises(RuntimeError): client.get("/admin/vitals", headers=admin)
    e = next(x for x in O.recent(10) if x["source"] == "api")
    assert "probe exploded" in e["message"] and "xyz" not in e["message"] and e["path"] == "/admin/vitals"


def test_staff_only(client, riya):
    assert client.get("/admin/observability", headers=riya).status_code == 403
