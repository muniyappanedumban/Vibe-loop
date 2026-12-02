"""R111a: the registered business name comes from one admin setting (default "VibeLoop"), readable by the public website.
Changing it needs finance.write AND a second finance person's approval (maker-checker, always; vibeloop1 decision); audited.
GET /public/legal is per-IP limited and cached (vibeloop2 LOW)."""
from app import models as M
from app.db import SessionLocal
from tests.conftest import login


def test_default_and_public(client):
    r = client.get("/public/legal"); assert r.status_code == 200 and r.json() == {"businessName": "VibeLoop"}


def test_change_needs_finance_and_a_second_person(client, admin, riya):
    assert client.put("/admin/legal", headers=riya, json={"businessName": "X Pvt Ltd"}).status_code in (401, 403)
    for bad in ("x", "<b>x</b>", "a" * 121): assert client.put("/admin/legal", headers=admin, json={"businessName": bad}).status_code in (400, 422), bad
    r = client.put("/admin/legal", headers=admin, json={"businessName": "  Example   Tech Pvt Ltd "})
    assert r.status_code == 202 and r.json()["approvalRequired"], r.text   # even with maker-checker off: always a second person
    assert client.get("/public/legal").json()["businessName"] == "VibeLoop"   # nothing changes before approval
    rid = r.json()["request"]["id"]
    assert client.post(f"/admin/approvals/requests/{rid}/approve", json={"note": "x"}, headers=admin).status_code == 403   # not your own
    db = SessionLocal(); u = db.get(M.User, "u3"); u.role = "finance_admin"; db.commit(); email = u.email; db.close()
    other = login(client, email)
    assert client.post(f"/admin/approvals/requests/{rid}/approve", json={"note": "ok"}, headers=other).json()["status"] == "executed"
    assert client.get("/public/legal").json()["businessName"] == "Example Tech Pvt Ltd"   # the cache is cleared on change
    assert client.get("/admin/legal", headers=admin).json()["businessName"] == "Example Tech Pvt Ltd"


def test_public_read_is_rate_limited(client):
    codes = [client.get("/public/legal").status_code for _ in range(65)]
    assert codes[0] == 200 and 429 in codes
