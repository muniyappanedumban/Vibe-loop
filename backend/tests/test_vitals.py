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
