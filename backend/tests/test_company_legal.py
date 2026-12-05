"""vl5tab: Company & legal details (one admin section). Stored with the business name in KV ("legal", "settings");
GET /legal/company is public and shows only the public fields; PUT /admin/company needs finance.write and is audited."""
from sqlalchemy import select
from app import models as M
from app.cache import cache
from app.db import SessionLocal

GOOD = {"brandName": "VibeLoop", "registeredAddress": "1 Main Rd, Dharmapuri", "cin": "",
        "grievanceOfficer": {"name": "A Officer", "email": "go@example.com", "phone": "+91 90000 00000", "postalAddress": "1 Main Rd, Dharmapuri 636701", "phonePublic": False},
        "nodalContact": "Nodal person, nodal@example.com", "supportEmail": "help@example.com", "complaintAckHours": 24, "complaintResolveDays": 15,
        "courtCity": "Salem, Tamil Nadu", "refundPolicyText": "Refunds within 7 days of a failed purchase."}


def test_non_staff_403(client, riya):
    assert client.get("/admin/company", headers=riya).status_code in (401, 403)
    assert client.put("/admin/company", headers=riya, json=GOOD).status_code in (401, 403)


def test_put_then_public_shows_only_public_fields(client, admin):
    r = client.put("/admin/company", headers=admin, json=GOOD); assert r.status_code == 200, r.text
    assert r.json()["refundPolicyUpdatedAt"]
    cache.clear(); p = client.get("/legal/company").json()
    assert p["grievanceOfficer"] == {"name": "A Officer", "email": "go@example.com", "postalAddress": "1 Main Rd, Dharmapuri 636701"}
    assert p["supportEmail"] == "help@example.com" and p["courtCity"] == "Salem, Tamil Nadu" and "Refunds within 7 days" in p["refundPolicyText"]
    s = str(p); assert "90000" not in s and "nodal" not in s.lower() and "registeredAddress" not in s and "cin" not in p
    client.put("/admin/company", headers=admin, json={**GOOD, "grievanceOfficer": {**GOOD["grievanceOfficer"], "phonePublic": True}})
    assert client.get("/legal/company").json()["grievanceOfficer"]["phone"] == "+91 90000 00000"   # only when marked public


def test_bad_email_422(client, admin):
    for bad in ({**GOOD, "supportEmail": "nope"}, {**GOOD, "grievanceOfficer": {**GOOD["grievanceOfficer"], "email": "a@b"}}, {**GOOD, "refundPolicyText": "x" * 20001}):
        assert client.put("/admin/company", headers=admin, json=bad).status_code == 422


def test_audit_row_written(client, admin):
    client.put("/admin/company", headers=admin, json=GOOD)
    with SessionLocal() as db:
        row = db.scalars(select(M.Audit).where(M.Audit.action == "legal.company")).all()[-1]
    assert '"courtCity"' in row.detail and '"before"' in row.detail and '"after"' in row.detail


def test_empty_fields_keep_placeholders_and_refund_draft(client, admin):
    d = client.get("/admin/legal/drafts/terms", headers=admin).json()["body"]
    assert "[registered business name]" in d and "[Name, email, postal address.]" in d and "Dharmapuri, Tamil Nadu" in d
    assert "[DRAFT" in client.get("/admin/legal/drafts/refund-policy", headers=admin).json()["body"]
    client.put("/admin/company", headers=admin, json={**GOOD, "grievanceOfficer": {**GOOD["grievanceOfficer"], "postalAddress": ""}})
    d = client.get("/admin/legal/drafts/terms", headers=admin).json()["body"]
    assert "[Name, email, postal address.]" in d and "Salem, Tamil Nadu" in d and "within 15 days" in d   # incomplete officer: placeholder stays
    client.put("/admin/company", headers=admin, json=GOOD)
    d = client.get("/admin/legal/drafts/terms", headers=admin).json()["body"]
    assert "A Officer, go@example.com, 1 Main Rd, Dharmapuri 636701." in d and "[Name, email" not in d
    assert "Refunds within 7 days" in client.get("/admin/legal/drafts/refund-policy", headers=admin).json()["body"]
