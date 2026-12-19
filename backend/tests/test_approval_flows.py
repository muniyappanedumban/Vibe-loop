"""Approval steps (approvalFlows, OFF): OFF = 404 and maker-checker unchanged; ON, an earlier step must come from a different person
with the step's permission before the usual final approval; the same person cannot take two steps."""
import pytest
from app import models as M
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_makerchecker import finance_staff, on
pytestmark = pytest.mark.usefixtures("dated")


def _second(client, uid="u1"):
    db = SessionLocal(); u = db.get(M.User, uid); u.role = "finance_admin"; db.commit(); email = u.email; db.close()
    return login(client, email)


def test_steps(client, admin, monkeypatch):
    assert client.get("/admin/approvals/flows", headers=admin).status_code == 404                     # OFF
    monkeypatch.setitem(BASE["features"], "approvalFlows", True); cache.clear()
    assert client.put("/admin/approvals/flows", json={"steps": {"nope": ["finance.write"]}}, headers=admin).status_code == 400
    assert client.put("/admin/approvals/flows", json={"steps": {"adjustment": ["not.a.perm"]}}, headers=admin).status_code == 400
    assert client.put("/admin/approvals/flows", json={"steps": {"adjustment": ["finance.write"]}}, headers=admin).json()["steps"] == {"adjustment": ["finance.write"]}
    on(client, admin); fin, fin2 = finance_staff(client), _second(client)
    r = client.post("/admin/ledger/adjustments", json={"creatorId": "u4", "amount": 500, "reason": "goodwill", "idempotencyKey": "af-adj-0001"}, headers=admin)
    rid = r.json()["request"]["id"]
    assert client.post(f"/admin/approvals/requests/{rid}/approve", json={"note": "step"}, headers=fin).json()["status"] == "pending"   # step 1 of 1
    assert client.get(f"/admin/approvals/requests/{rid}/steps", headers=fin).json()["done"][0]["perm"] == "finance.write"
    assert client.post(f"/admin/approvals/requests/{rid}/approve", json={"note": "again"}, headers=fin).status_code == 409   # same person
    assert client.post(f"/admin/approvals/requests/{rid}/approve", json={"note": "final"}, headers=fin2).json()["status"] == "executed"
