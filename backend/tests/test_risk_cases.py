"""Fraud case desk (riskCases, OFF): OFF = 404; take, notes, release; a decided flag cannot be taken."""
from app import models as M
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from app.routes_risk import RiskFlag


def test_case_desk(client, admin, monkeypatch):
    with SessionLocal() as db:
        db.add(RiskFlag(id="rf_c1", kind="x", severity="high", subject_type="user", subject_id="u1", dedupe="c1"))
        db.add(RiskFlag(id="rf_c2", kind="x", severity="low", subject_type="user", subject_id="u1", dedupe="c2", status="dismissed")); db.commit()
    assert client.get("/admin/risk/cases", headers=admin).status_code == 404                       # OFF
    assert client.post("/admin/risk/flags/rf_c1/take", headers=admin).status_code == 404
    monkeypatch.setitem(BASE["features"], "riskCases", True); cache.clear()
    r = client.post("/admin/risk/flags/rf_c1/take", headers=admin); assert r.status_code == 200 and r.json()["by"]
    assert client.post("/admin/risk/flags/rf_c1/notes", json={"text": "Checked the bank details"}, headers=admin).json()["notes"][0]["text"] == "Checked the bank details"
    mine = client.get("/admin/risk/cases?mine=true", headers=admin).json(); assert [c["id"] for c in mine] == ["rf_c1"] and mine[0]["notes"] == 1
    assert client.post("/admin/risk/flags/rf_c2/take", headers=admin).status_code == 409             # already decided
    assert client.post("/admin/risk/flags/nope/take", headers=admin).status_code == 404
    assert client.post("/admin/risk/flags/rf_c1/release", headers=admin).json()["by"] is None
    assert client.get("/admin/risk/cases?mine=true", headers=admin).json() == []
