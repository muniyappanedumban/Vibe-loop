"""ENT-05 jobs (leader + heartbeat) and ENT-09 /metrics + alert sink."""
import threading
import pytest
from app.db import SessionLocal
from app import models as M, jobs
from tests.conftest import login


def test_leader_runs_once_and_heartbeats():
    stop = threading.Event(); calls = []
    def loop(st):
        calls.append(1)
        while not st.wait(0.05): pass
    t1 = jobs.start("t_lead", loop, stop); t2 = jobs.start("t_lead", loop, stop)
    import time; time.sleep(0.6)
    assert len(calls) == 1  # second thread couldn't take the lock
    b = jobs.beats()["t_lead"]; assert b["ageSec"] < 5 and not b["stale"]
    stop.set(); t1.join(2); t2.join(2)

def test_stale_job_alert_and_webhook(client, admin, monkeypatch):
    from app import alert_sink as AS
    from app import safe_links; from app.cache import cache; cache.clear(); real = safe_links.outbound_problem
    monkeypatch.setattr(safe_links, "outbound_problem", lambda url, private_ok=False: None if "hooks.example" in url else real(url, private_ok))      # R162 still refuses the insecure one below
    assert client.put("/admin/ops/alert-sink", json={"webhookUrl": "http://insecure"}, headers=admin).status_code == 400
    r = client.put("/admin/ops/alert-sink", json={"enabled": True, "webhookUrl": "https://hooks.example/x", "minSeverity": "high"}, headers=admin).json()
    assert r["enabled"] and r["webhookUrl"].endswith("…")
    jobs._beats.clear()      # a beat left by the test above turns stale by itself on a slow machine
    jobs._beats["t_dead"] = {"at": 0, "interval": 60, "pid": 1}
    sent = []
    db = SessionLocal()
    out = AS.evaluate_and_send(db, post=lambda url, json, timeout: sent.append((url, json)))
    assert any(b["key"] == "jobs_stale" and b["status"] == "firing" and "t_dead" in b["detail"] for b in out)
    again = AS.evaluate_and_send(db, post=lambda *a, **k: sent.append(1)); assert again == []  # no change → nothing re-sent
    jobs._beats.pop("t_dead")
    res = AS.evaluate_and_send(db, post=lambda url, json, timeout: sent.append(json))
    assert any(b["key"] == "jobs_stale" and b["status"] == "resolved" for b in res)
    db.close()
    db = SessionLocal(); assert db.query(M.Audit).filter_by(action="ops.alertsink").count() == 1; db.close()

def test_metrics_auth_and_format(client, admin, riya, monkeypatch):
    assert client.get("/metrics").status_code == 401
    assert client.get("/metrics", headers=riya).status_code == 403
    monkeypatch.setenv("METRICS_TOKEN", "scrape-secret")
    m = client.get("/metrics", headers={"Authorization": "Bearer scrape-secret"})
    assert m.status_code == 200 and "vl_requests_last_hour" in m.text and 'vl_alert_firing{key="jobs_stale"' in m.text
    assert client.get("/metrics", headers=admin).status_code == 200
    assert client.get("/admin/ops/alert-sink", headers=riya).status_code == 403


def test_row1488_books_out_of_balance_fire_an_alert(client, admin, monkeypatch):
    """ONE LIST 1488: an unbalanced journal reaches the alert webhook without anybody running a reconcile; balanced again → resolved."""
    from app import safe_links; from app.cache import cache; cache.clear(); monkeypatch.setattr(safe_links, "outbound_problem", lambda url, private_ok=False: None)      # hooks.example has no address: R162 refuses it, the alert logic is what's tested
    from app import alert_sink as AS, journal as J
    client.put("/admin/ops/alert-sink", json={"enabled": True, "webhookUrl": "https://hooks.example/x", "minSeverity": "high"}, headers=admin)
    issues = [{"kind": "journal_unbalanced", "severity": "error", "orderId": None, "detail": "entry je_x off by 5"}]
    monkeypatch.setattr(J, "integrity_issues", lambda db: list(issues)); monkeypatch.setitem(AS._LEDGER, "alert", None)
    db = SessionLocal()
    try:
        out = AS.evaluate_and_send(db, post=lambda url, json, timeout: None)
        assert any(b["key"] == "ledger_unbalanced" and b["status"] == "firing" and "je_x" in b["detail"] for b in out), out
        issues.clear(); AS._LEDGER["alert"] = None                                   # the next check (10 min later) finds the books balanced
        out = AS.evaluate_and_send(db, post=lambda url, json, timeout: None)
        assert any(b["key"] == "ledger_unbalanced" and b["status"] == "resolved" for b in out), out
        issues.append({"kind": "x", "severity": "warn", "detail": "a warning only"}); AS._LEDGER["alert"] = None
        assert not any(b["key"] == "ledger_unbalanced" for b in AS.evaluate_and_send(db, post=lambda *a, **k: None))   # warnings don't page anybody
        AS._LEDGER["alert"] = None
        monkeypatch.setattr(J, "integrity_issues", lambda db: (_ for _ in ()).throw(RuntimeError("db")))
        out = AS.evaluate_and_send(db, post=lambda url, json, timeout: None)
        assert any(b["key"] == "ledger_unbalanced" and b["status"] == "firing" and "check itself failed" in b["detail"] for b in out)   # a check that can't run is not "balanced"
    finally: db.close(); AS._LEDGER["alert"] = None


def test_row1488_a_payment_committing_mid_check_is_not_an_alarm(monkeypatch):
    """vibeloop5 M1: the check reads the journal and the creator sub-ledger in ONE snapshot, so a payout row committed between its reads
    doesn't make books that are fine look out of balance. Postgres only: SQLite has no REPEATABLE READ snapshot to prove."""
    from app import alert_sink as AS, journal as J, ledger as L
    from app.db import engine
    if engine.dialect.name != "postgresql": pytest.skip("needs Postgres snapshots")
    real = J.balances; done = []
    def balances(db, *a, **k):
        out = real(db, *a, **k)
        if k.get("party") and not done:                                         # between the journal read and the sub-ledger read…
            with SessionLocal() as other:                                       # …someone else's credit commits (no journal line yet)
                other.add(L.LedgerEntry(account="creator", creator_id="usr_riya", kind="tip", gross=777, net=777, status="pending", available_at=0, idem=M.nid("mid"))); other.commit()
            done.append(1)
        return out
    AS._LEDGER["alert"] = None
    with SessionLocal() as db:
        try: before = AS._ledger_alert(db); AS._LEDGER["alert"] = None
        finally: AS._LEDGER["alert"] = None
        monkeypatch.setattr(J, "balances", balances)
        try: a = AS._ledger_alert(db)
        finally: AS._LEDGER["alert"] = None
    assert done and (a["firing"], a["detail"]) == (before["firing"], before["detail"]), (before, a)   # the row committed mid-check is in neither read
