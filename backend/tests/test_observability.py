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


def test_the_same_fault_is_one_line():
    e = lambda m, at, **k: {"source": "api", "message": m, "at": at, "stack": "", **k}      # noqa: E731
    g = O.grouped([e("KeyError: 'usr_1a'", 3, path="/a"), e("ValueError: no", 2), e("KeyError: 'usr_2b'", 1)])
    assert [(x["count"], x["message"], x["first"], x["last"]) for x in g] == [(2, "KeyError: 'usr_1a'", 1, 3), (1, "ValueError: no", 2, 2)]
    a, b = ('File "/app/x.py", line 5, in f', 'File "/app/y.py", line 5, in f'); assert len(O.grouped([e("Boom", 1, stack=a), e("Boom", 2, stack=b)])) == 2
    assert len(O.grouped([e("Boom", 1, stack=a), e("Boom", 2, stack=a.replace("5", "9"))])) == 1


def test_hiding_addresses_stays_fast_on_a_long_text_without_one():
    """A long run of letters used to be read again from every letter: 16,000 of them took seconds of the server's time."""
    import time
    from app.push import _scrub
    t = time.perf_counter(); long = "a" * 60_000
    assert long.startswith(_scrub(long)) and O.scrub(long, 60_000) == long and time.perf_counter() - t < 2
    for said in ("write to first.last+tag@mail.example.co.in now", "a" * 64 + "@example.com"):
        assert "@" not in _scrub(said) and "example" not in _scrub(said) and "@" not in O.scrub(said, 500)
    assert _scrub("meet @riya at 5") == "meet @riya at 5"


def test_error_reports_are_counted_per_phone_not_only_per_address(client):
    """Many phones share one address on mobile networks (27 Dec): each phone has its own count of 30; the address alone keeps the old one."""
    say = lambda dev: client.post("/client-errors", headers={"x-device-id": dev} if dev else {}, json={"source": "mobile", "message": "x", "platform": "android"}).status_code
    assert [say("a") for _ in range(30)] == [200] * 30 and say("a") == 429 and say("b") == 200
    assert [say("") for _ in range(30)] == [200] * 30 and say("") == 429
