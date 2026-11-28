"""EM-10 Vibe Connect: policies gate provider calls (off, module/zone scope, quotas, spend caps, emergency), primary →
fallback routing, usage/latency/failure counters, admin API with audit."""
from app import connect as C
from app.db import SessionLocal
from app import models as M


def reset(): C._local.clear()

def test_gate_and_fallback(client, admin):
    reset()
    with SessionLocal() as db:
        calls = []
        ok = lambda name: (lambda: calls.append(name) or {"ok": True, "message": "sent"})
        bad = lambda name: (lambda: calls.append(name) or {"ok": False, "message": "provider down"})
        r = C.run(db, "email", "auth", {"smtp": bad("smtp"), "msg91": ok("msg91")})
        assert r["ok"] and r["plug"] == "msg91" and calls == ["smtp", "smtp", "msg91"]    # 1 retry on primary, then fallback
        u = C.usage("smtp"); assert u["calls"] == 2 and u["failures"] == 2 and u["p95Ms"] is not None
    client.put("/admin/connect/plugs/msg91", headers=admin, json={"enabled": False, "reason": "testing off switch"})
    with SessionLocal() as db:
        r = C.run(db, "email", "auth", {"smtp": bad("smtp"), "msg91": ok("msg91")})
        assert not r["ok"] and r["refused"][0]["plug"] == "msg91" and "switched off" in r["refused"][0]["reason"]

def test_scope_quota_spend_and_emergency(client, admin):
    reset()
    put = lambda body: client.put("/admin/connect/plugs/maps", headers=admin, json={**body, "reason": "limits test"})
    assert put({"modules": ["glow"], "zones": ["TN"]}).status_code == 200
    with SessionLocal() as db:
        assert "not enabled for hush" in C.allow(db, "maps", "hush", "TN") and "not available in KA" in C.allow(db, "maps", "glow", "KA")
        assert C.allow(db, "maps", "glow", "TN") is None
    put({"dailyCallQuota": 2})
    C.record("maps", True, 10); C.record("maps", True, 12)
    with SessionLocal() as db: assert "daily quota" in C.allow(db, "maps", "glow", "TN")
    put({"dailyCallQuota": 0, "dailySpendCapPaise": 1000, "monthlySpendCapPaise": 5000})
    assert put({"dailySpendCapPaise": 9000}).status_code == 400                         # daily above monthly
    C.record("maps", True, 5, 900)
    with SessionLocal() as db: assert "daily spend cap" in C.allow(db, "maps", "glow", "TN", cost_paise=200)
    client.post("/admin/connect/emergency", headers=admin, json={"on": True, "reason": "provider breach drill"})
    with SessionLocal() as db: assert "emergency" in C.allow(db, "expo")
    client.post("/admin/connect/emergency", headers=admin, json={"on": False, "reason": "drill over"})
    with SessionLocal() as db:
        assert C.allow(db, "expo") is None
        assert db.query(M.Audit).filter(M.Audit.action.like("connect.%")).count() >= 5

def test_admin_overview_and_routes(client, admin, riya):
    assert client.get("/admin/connect", headers=riya).status_code == 403
    d = client.get("/admin/connect", headers=admin).json()
    assert d["routes"]["email"] == {"primary": "smtp", "fallback": "msg91"} and "smtp" in d["plugs"]
    assert any(o["capability"] == "translation" and o["status"] == "not connected" for o in d["other"])   # honest, not faked
    assert client.put("/admin/connect/routes", headers=admin, json={"routes": {"email": {"primary": "msg91", "fallback": "msg91"}}, "reason": "x y z"}).status_code == 400
    assert client.put("/admin/connect/routes", headers=admin, json={"routes": {"email": {"primary": "msg91", "fallback": "smtp"}}, "reason": "swap"}).json()["routes"]["email"]["primary"] == "msg91"
    assert client.put("/admin/connect/plugs/nope", headers=admin, json={"enabled": True, "reason": "abc"}).status_code == 404
