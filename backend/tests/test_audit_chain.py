"""R169 6.5: a tamper-evident audit log (features.auditChain, OFF). Anchors over the rows; a changed row is found; nothing is changed by it."""
import pytest
from sqlalchemy import text
from app import models as M, audit_chain as AC
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setitem(BASE["features"], "auditChain", True); cache.clear(); yield; cache.clear()


def test_off_by_default_anchors_nothing(client, admin):
    with SessionLocal() as db: AC.anchor_if_on(db)
    r = client.get("/admin/audit/chain", headers=admin).json()
    assert r["on"] is False and r["anchors"] == 0 and r["broken"] is None
    assert client.post("/admin/audit/chain/anchor", headers=admin).status_code == 409


def test_a_changed_row_is_found(client, admin, on):
    from app.security import audit
    with SessionLocal() as db:
        for i in range(3): audit(db, "tester", "chain.test", f"row {i}")
        db.commit(); AC.anchor_if_on(db)
    r = client.get("/admin/audit/chain", headers=admin).json()
    assert r["anchors"] >= 1 and r["broken"] is None and r["notYetAnchored"] == 0
    with SessionLocal() as db:      # somebody with database access: the trigger off, one row changed, the trigger back
        rid = db.scalar(text("SELECT max(id) FROM audit_log WHERE action = 'chain.test'"))
        db.execute(text("ALTER TABLE audit_log DISABLE TRIGGER USER")); db.execute(text("UPDATE audit_log SET detail = 'changed' WHERE id = :i"), {"i": rid})
        db.execute(text("ALTER TABLE audit_log ENABLE TRIGGER USER")); db.commit()
    broken = client.get("/admin/audit/chain", headers=admin).json()["broken"]
    assert broken and broken["fromId"] <= rid <= broken["toId"]


def test_only_audit_readers(client, riya):
    assert client.get("/admin/audit/chain", headers=riya).status_code in (401, 403)
