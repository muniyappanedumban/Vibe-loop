"""R111a: the registered business name comes from one admin setting (default "LoopVib"), readable by the public website.
Changing it needs finance.write AND a second finance person's approval (maker-checker, always; vibeloop1 decision); audited.
GET /public/legal is per-IP limited and cached (vibeloop2 LOW)."""
from app import models as M
from app.db import SessionLocal
from tests.conftest import login


def test_default_and_public(client):
    r = client.get("/public/legal"); assert r.status_code == 200 and r.json() == {"businessName": "LoopVib"}


def test_change_needs_finance_and_a_second_person(client, admin, riya):
    assert client.put("/admin/legal", headers=riya, json={"businessName": "X Pvt Ltd"}).status_code in (401, 403)
    for bad in ("x", "<b>x</b>", "a" * 121): assert client.put("/admin/legal", headers=admin, json={"businessName": bad}).status_code in (400, 422), bad
    r = client.put("/admin/legal", headers=admin, json={"businessName": "  Example   Tech Pvt Ltd "})
    assert r.status_code == 202 and r.json()["approvalRequired"], r.text   # even with maker-checker off: always a second person
    assert client.get("/public/legal").json()["businessName"] == "LoopVib"   # nothing changes before approval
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


def test_the_company_account_needs_the_companys_name_and_two_people(client, admin, riya):
    from app import legal_settings as L, shop_opening as SO
    from sqlalchemy import select
    body = {"holder": "Example Tech Private Limited", "bank": "Sample Bank", "number": "1234 5678 9012", "again": "123456789012", "ifsc": "abcd0123456", "reason": "Checked for the test"}; put = lambda **k: client.put("/admin/company/account", headers=admin, json={**body, **k})      # noqa: E731
    with SessionLocal() as db: L._apply(db, db.get(M.User, "usr_admin"), "LoopVib")
    assert client.put("/admin/company/account", headers=riya, json=body).status_code == 403 and put().status_code == 409      # no registered name yet
    with SessionLocal() as db: L._apply(db, db.get(M.User, "usr_admin"), "Example Tech Pvt Ltd")
    for bad in ({"holder": "Some Person"}, {"number": "12345"}, {"again": "123456789013"}, {"ifsc": "ABCD1123456"}): assert put(**bad).status_code == 422, bad
    r = put(); assert r.status_code == 202 and "123456789012" not in r.text and client.get("/admin/company/account", headers=admin).json()["account"] is None; rid = r.json()["request"]["id"]
    assert client.post(f"/admin/approvals/requests/{rid}/approve", json={"note": "x"}, headers=admin).status_code == 403
    with SessionLocal() as db: u = db.get(M.User, "u3"); u.role = "finance_admin"; email = u.email; assert not SO.line(db, "account")[0]; db.commit()
    assert client.post(f"/admin/approvals/requests/{rid}/approve", json={"note": "ok"}, headers=login(client, email)).json()["status"] == "executed"
    g = client.get("/admin/company/account", headers=admin); assert g.json()["account"]["last4"] == "9012" and "12345678" not in g.text and "account" not in client.get("/legal/company").text.lower()
    with SessionLocal() as db:
        assert L.account_number(db) == "123456789012" and SO.line(db, "account")[0] and "123456789012" not in str(db.get(M.KV, L.ACCOUNT).value)
        assert len([n for n in db.scalars(select(M.Notice).where(M.Notice.user_id == "usr_admin")) if n.title.startswith("Company account")]) == 2
        L._apply(db, db.get(M.User, "usr_admin"), "Another Name Pvt Ltd"); assert L.account_number(db) is None and not SO.line(db, "account")[0]
        db.delete(db.get(M.KV, L.ACCOUNT)); L._apply(db, db.get(M.User, "usr_admin"), "LoopVib")
