"""vlq #355: child-safety launch gate, evidence hold, report record, hash import."""
from app.db import SessionLocal
from app import models as M
from app.routes_trust import incident
from app.child_safety import media_on_hold


def _case(uid=None, media="mf_test1"):
    db = SessionLocal()
    try:
        i = incident(db, "Scanner flagged child-safety content", "critical", "csam", f"media={media} labels=csam", uid); db.commit(); return i.id
    finally: db.close()


def test_readiness_blocks_launch_by_default(client, admin):
    r = client.get("/admin/child-safety/readiness", headers=admin); assert r.status_code == 200, r.text
    d = r.json(); assert d["launchReady"] is False and d["missing"]
    assert {c["key"] for c in d["checks"]} >= {"scanner", "hashList", "reportingContact", "agencyAccount", "drill"}


def test_non_staff_cannot_read(client, riya):
    assert client.get("/admin/child-safety/readiness", headers=riya).status_code in (401, 403)


def test_hold_then_report_then_drill(client, admin):
    cid = _case()
    assert client.post(f"/admin/child-safety/cases/{cid}/report", headers=admin, json={"agency": "ncrp", "reference": "ABC123", "reason": "test case"}).status_code == 409
    r = client.post(f"/admin/child-safety/cases/{cid}/hold", headers=admin, json={"reason": "test case"}); assert r.status_code == 200, r.text
    db = SessionLocal()
    try: assert media_on_hold(db, "mf_test1")
    finally: db.close()
    assert client.post(f"/admin/child-safety/cases/{cid}/report", headers=admin, json={"agency": "nope", "reference": "ABC123", "reason": "x x x"}).status_code == 400
    r = client.post(f"/admin/child-safety/cases/{cid}/report", headers=admin, json={"agency": "ncrp", "reference": "ABC123", "reason": "test case"})
    assert r.status_code == 200 and r.json()["reports"][0]["agency"] == "ncrp"
    items = client.get("/admin/child-safety/cases", headers=admin).json()["items"]; assert any(c["id"] == cid for c in items)
    r = client.post("/admin/child-safety/drill", headers=admin, json={"reason": "drill done"}); assert r.status_code == 200
    assert next(c for c in r.json()["checks"] if c["key"] == "drill")["ok"]


def test_hash_import_validates_and_dedupes(client, admin):
    h = "a" * 64
    r = client.post("/admin/child-safety/hashes/import", headers=admin, json={"hashes": [h, h.upper(), "zz", "b" * 64], "source": "test list", "reason": "load list"})
    assert r.status_code == 200, r.text; d = r.json(); assert d["added"] == 2 and d["invalid"] == 1
    r = client.post("/admin/child-safety/hashes/import", headers=admin, json={"hashes": [h], "source": "test list", "reason": "again"})
    assert r.json()["added"] == 0 and r.json()["alreadyPresent"] == 1


def test_policy_contact_counts(client, admin):
    r = client.put("/admin/child-safety/policy", headers=admin, json={"contact": "Safety lead", "agencyRegistered": True, "reason": "set up"})
    assert r.status_code == 200
    chk = {c["key"]: c["ok"] for c in r.json()["checks"]}; assert chk["reportingContact"] and chk["agencyAccount"]
