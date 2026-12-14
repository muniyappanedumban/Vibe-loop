import os
from app import routes_vitals as V


def test_vitals_real_probes_staff_only(client, admin, riya, tmp_path, monkeypatch):
    assert client.get("/admin/vitals", headers=riya).status_code == 403
    (tmp_path / "vibeloop-20261125-000000.dump").write_bytes(b"x" * 10)
    monkeypatch.setattr(V, "BACKUP_DIR", str(tmp_path))
    d = client.get("/admin/vitals", headers=admin).json()
    assert d["db"]["ok"] is True and d["db"]["ms"] >= 0 and d["db"]["connections"] >= 1 and d["db"]["sizeBytes"] > 0
    assert d["backups"]["count"] == 1 and d["backups"]["newest"].endswith(".dump") and d["backups"]["ok"] is True
    assert {w["key"] for w in d["work"]} >= {"reports", "appeals", "incidents"}
    assert all(w["byStatus"] is not None for w in d["work"])          # every backlog table answered
    assert d["push"]["ok"] is True and d["media"]["ok"] is True and d["api"]["uptimeSec"] >= 0
    assert "credential" not in str(d) and "sharedSecret" not in str(d)


def test_vitals_missing_backup_volume_is_reported_not_faked(client, admin, monkeypatch):
    monkeypatch.setattr(V, "BACKUP_DIR", "/nonexistent-backups")
    b = client.get("/admin/vitals", headers=admin).json()["backups"]
    assert b["ok"] is None and b["status"] == "no backup has reported yet"


def test_backup_status_reports_the_last_restore_drill(client, admin, riya, tmp_path, monkeypatch):
    """#53: last backup and last restore drill (kv ops/drill, noted by scripts/ops/restore-test.sh)."""
    import time
    from app import models as M
    from app.db import SessionLocal

    def put(v):
        with SessionLocal() as db: db.merge(M.KV(ns="ops", key="drill", value=v)); db.commit()
    assert client.get("/admin/vitals/backups", headers=riya).status_code == 403
    (tmp_path / "vibeloop-20261213-000000.dump").write_bytes(b"x" * 2048)
    monkeypatch.setattr(V, "BACKUP_DIR", str(tmp_path))
    b = client.get("/admin/vitals/backups", headers=admin).json()
    assert b["ok"] is True and b["sizeBytes"] == 2048 and b["drill"] is None          # no drill yet: not invented
    put({"at": int(time.time()) - 3600, "ok": True, "dump": "vibeloop-x.dump", "users": 25, "schema": "abc"})
    b = client.get("/admin/vitals/backups", headers=admin).json()
    assert b["ok"] is True and b["drill"]["ok"] is True and b["drill"]["users"] == 25 and b["drill"]["stale"] is False
    put({"at": int(time.time()), "ok": False, "dump": "bad.dump", "error": "exit 1"})
    b = client.get("/admin/vitals/backups", headers=admin).json()
    assert b["ok"] is False and b["drill"]["error"] == "exit 1" and "drill failed" in b["status"]
    put({"at": int(time.time()) - 40 * 86400, "ok": True})
    b = client.get("/admin/vitals", headers=admin).json()["backups"]
    assert b["ok"] is False and b["drill"]["stale"] is True
