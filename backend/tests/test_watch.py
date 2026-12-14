"""Would the owner notice? Disks, Redis, waiting work, SMS and email, certificates, backups, the database itself, and who is told."""
import shutil
import pytest
from app import alert_sink as AS, models as M, observability as O, watch as W
from app.db import SessionLocal


@pytest.fixture
def db(client, monkeypatch):
    """h.example has no address, so R162 (safe_links.outbound_problem) would refuse every webhook call: the alerts are what's tested here.
    The check's answer is kept 10 minutes per address (alert_sink), so an earlier refusal is cleared too."""
    from app import safe_links
    from app.cache import cache
    monkeypatch.setattr(safe_links, "outbound_problem", lambda url, private_ok=False: None)
    cache.clear()
    with SessionLocal() as s: yield s


def rule(db, key): return next(a for a in AS.current_alerts(db) if a["key"] == key)


def test_a_full_disk_and_stuck_work(db, monkeypatch):
    U = type(shutil.disk_usage("."))
    monkeypatch.setattr(W.shutil, "disk_usage", lambda d: U(100, 50, 50)); assert not W._disks(db)["firing"]
    monkeypatch.setattr(W.shutil, "disk_usage", lambda d: U(100, 95, 5)); assert W._disks(db)["firing"]
    assert not rule(db, "work_stuck")["firing"]
    db.add(M.KV(ns="render", key="p_old", value={"status": "queued", "at": M.now_ms() - 2 * W.HOUR})); db.commit()
    a = rule(db, "work_stuck"); assert a["firing"] and "1 videos" in a["detail"]


def test_codes_that_do_not_go_out(db, monkeypatch):
    from app import connect, routes_integrations as RI
    monkeypatch.setattr(RI, "get_config", lambda db, p, *a, **k: {"enabled": True} if p == "msg91" else None)
    monkeypatch.setattr(connect, "usage", lambda p: {"calls": 20, "failures": 12, "failureRate": 0.6})
    a = rule(db, "codes_failing"); assert a["firing"] and "sms" in a["detail"]
    monkeypatch.setattr(connect, "usage", lambda p: {"calls": 3, "failures": 3, "failureRate": 1.0}); assert not rule(db, "codes_failing")["firing"]


def test_a_certificate_that_ends_soon_and_a_host_nobody_reaches(db, monkeypatch):
    monkeypatch.setattr(W, "hosts", lambda: ["a.example:443", "b.example:443"])
    def left(h):
        if h[0] == "b": raise OSError
        return 5
    monkeypatch.setattr(W, "_days_left", left); W.check_certs(db)
    a = rule(db, "certificate"); assert a["firing"] and "a.example:443 5 days left" == a["detail"]
    monkeypatch.setattr(W, "_days_left", lambda h: 1 / 0); W.check_certs(db)      # not asked again within six hours


def test_a_backup_in_s3_is_known_by_its_note(db, monkeypatch, tmp_path):
    import time
    from app import config, routes_vitals as V
    monkeypatch.setattr(V, "BACKUP_DIR", str(tmp_path / "none")); monkeypatch.setattr(config, "ENV", "prod")
    assert V._backups(db)["ok"] is False
    db.add(M.KV(ns="ops", key="backup", value={"at": int(time.time()) - 3600, "name": "x.dump", "bytes": 9})); db.commit()
    assert V._backups(db)["ok"] is True
    db.get(M.KV, ("ops", "backup")).value = {"at": int(time.time()) - 30 * 3600}; db.commit(); assert V._backups(db)["ok"] is False


def test_one_broken_check_does_not_silence_the_others_and_is_resolved(db, monkeypatch):
    db.merge(M.KV(ns="ops", key="alertsink", value={"enabled": True, "webhookUrl": "https://h.example/x", "minSeverity": "medium"})); db.commit()
    with monkeypatch.context() as m:
        def _disks(db): raise ValueError
        m.setattr(W, "_disks", _disks)
        out = AS.evaluate_and_send(db, post=lambda *a, **k: None); assert any(b["key"] == "check_disks" and b["status"] == "firing" for b in out)
        assert {"redis_down", "jobs_stale"} <= {a["key"] for a in AS.current_alerts(db)}
    assert any(b["key"] == "check_disks" and b["status"] == "resolved" for b in AS.evaluate_and_send(db, post=lambda *a, **k: None))


def test_an_alert_that_did_not_arrive_is_sent_again(db, monkeypatch):
    db.merge(M.KV(ns="ops", key="alertsink", value={"enabled": True, "webhookUrl": "https://h.example/x", "minSeverity": "high"})); db.commit()
    monkeypatch.setattr(AS, "current_alerts", lambda db: [W._a("x", True, "high", "X", "y")])
    bad = type("R", (), {"status_code": 500})
    assert AS.evaluate_and_send(db, post=lambda *a, **k: bad) == [] and len(AS.evaluate_and_send(db, post=lambda *a, **k: None)) == 1


def test_staff_are_told_once_a_day_and_only_when_switched_on(client, admin, db, monkeypatch):
    monkeypatch.setattr(AS, "current_alerts", lambda db: [W._a("x", True, "high", "X is broken", "y")]); sent = []
    monkeypatch.setattr(W, "mail", lambda db, to, alerts: sent.append(to) or True)
    n = lambda: db.query(M.Notice).filter_by(title="X is broken").count()   # noqa: E731
    AS.evaluate_and_send(db); assert n() == 0 and not sent
    assert client.put("/admin/ops/alert-sink", headers=admin, json={"tellStaff": True, "emailOwner": True}).status_code == 200; db.expire_all()
    AS.evaluate_and_send(db); had = n(); assert had >= 1 and len(sent) == 1
    AS.evaluate_and_send(db); assert n() == had and len(sent) == 1


def test_the_database_itself(monkeypatch, client):
    from app import safe_links
    from app.cache import cache
    monkeypatch.setattr(safe_links, "outbound_problem", lambda url, private_ok=False: None); cache.clear()      # as the db fixture: h.example has no address
    sent = []; plan = list("uddd" "dudddu")
    with SessionLocal() as s: s.merge(M.KV(ns="ops", key="alertsink", value={"enabled": True, "webhookUrl": "https://h.example/x"})); s.commit()
    monkeypatch.setattr(O, "_redis", lambda: None)
    class Stop:
        def wait(self, n): return not plan
    def alive():
        if plan.pop(0) == "d": raise OSError("no")
    monkeypatch.setattr(W, "_alive", alive); answers = iter([500, 200, 200, 200, 200])
    def post(url, json, timeout): sent.append(json["status"]); return type("R", (), {"status_code": next(answers)})
    W.database_loop(Stop(), post=post)
    assert sent == ["firing", "firing", "resolved", "firing", "resolved"]      # the first was refused and sent again; the second outage is told too


def test_a_full_disk_is_not_over_because_its_check_fails_and_a_refused_alert_blocks_nobody(db, monkeypatch):
    db.merge(M.KV(ns="ops", key="alertsink", value={"enabled": True, "webhookUrl": "https://h.example/x", "minSeverity": "high"}))
    db.merge(M.KV(ns="ops", key="alertstate", value={"disk_full": True, "backup_age": True})); db.commit()
    monkeypatch.setattr(AS, "current_alerts", lambda db: [W._a("a", True, "high", "A", ""), W._a("b", True, "high", "B", "")])
    out = AS.evaluate_and_send(db, post=lambda url, json, timeout: type("R", (), {"status_code": 400 if json["key"] == "a" else 200}))
    assert [b["key"] for b in out] == ["b"]
    monkeypatch.undo()
    from app import routes_vitals as V
    monkeypatch.setattr(V, "_backups", lambda db=None: 1 / 0); assert "backup_age" not in {a["key"] for a in AS.current_alerts(db)}


def test_errors_keep_no_private_data():
    e = O.capture("api", 'IntegrityError: Failing row contains (u1, Riya Sen, riya@x.in).', "input_value='my secret words', input_type=str\ninvalid input syntax for type integer: \"Riya\"")
    assert "Riya" not in str(e) and "secret words" not in str(e)
    assert O._plain({"path": "/invites/abc123/join", "path_params": {"code": "abc123"}}) == "/invites/{code}/join"


def test_names_in_an_alert_are_for_the_owner_and_security_staff():
    a = {**W._a("trust_id_views", True, "high", "X", "@some.staff"), "plain": "1 staff"}
    assert W.shown(a, True)["detail"] == "@some.staff" and W.shown(a, False)["detail"] == "1 staff" and "plain" not in W.shown(a, True)
