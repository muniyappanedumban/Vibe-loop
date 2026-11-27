"""ENT-05 jobs (leader + heartbeat) and ENT-09 /metrics + alert sink."""
import threading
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
    assert client.put("/admin/ops/alert-sink", json={"webhookUrl": "http://insecure"}, headers=admin).status_code == 400
    r = client.put("/admin/ops/alert-sink", json={"enabled": True, "webhookUrl": "https://hooks.example/x", "minSeverity": "high"}, headers=admin).json()
    assert r["enabled"] and r["webhookUrl"].endswith("…")
    jobs._beats["t_dead"] = {"at": 0, "interval": 60, "pid": 1}
    sent = []
    db = SessionLocal()
    out = AS.evaluate_and_send(db, post=lambda url, json, timeout: sent.append((url, json)))
    assert any(b["key"] == "jobs_stale" and b["status"] == "firing" and "t_dead" in b["detail"] for b in out)
    assert AS.evaluate_and_send(db, post=lambda *a, **k: sent.append(1)) == []  # no change → nothing re-sent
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
