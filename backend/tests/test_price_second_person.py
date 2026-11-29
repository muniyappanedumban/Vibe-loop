"""Publishing or rolling back base prices always needs a second person, the owner included."""
import threading
import pytest
from app import models as M, price_book as PB, makerchecker as MC
from app.db import SessionLocal
from tests.conftest import login
from tests.test_admin_roles import as_role
from tests.test_price_book import second

A, B = "jobs.individual_job_posting", "leads.lead_report_export"
def draft(c, h, code=A, price=700): assert c.put(f"/admin/prices/{code}", headers=h, json={"price": price}).status_code == 200
def ask(c, h): return c.post("/admin/prices/publish", headers=h, json={"note": "why"})
def live(code=A):
    with SessionLocal() as db: i = db.get(PB.PriceItem, code); return i.price, i.draft
def approve(c, r, h): return c.post(f"/admin/prices/rule-requests/{r.json()['request']['id']}/approve", headers=h)
def version():
    with SessionLocal() as db: return PB._book_version(db)


@pytest.mark.parametrize("mc", [False, True])
def test_owner_alone_changes_nothing(client, admin, mc):
    if mc: assert client.put("/admin/approvals/settings", json={"enabled": True}, headers=admin).status_code == 200
    before = live()[0]; v = version(); draft(client, admin); r = ask(client, admin)
    assert r.status_code == 202 and live() == (before, {"price": 700}) and version() == v          # draft kept
    assert approve(client, r, admin).status_code == 403
    assert client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", headers=admin).status_code == 403   # nor by the general page
    assert live()[0] == before

def test_a_second_person_publishes_exactly_what_was_asked(client, admin):
    draft(client, admin); second(client, ask(client, admin)); assert live() == (700, None)

def test_rejecting_keeps_the_drafts(client, admin):
    before = live()[0]; draft(client, admin); r = ask(client, admin); h = as_role(client, "finance_approver")
    assert client.post(f"/admin/prices/rule-requests/{r.json()['request']['id']}/reject", json={"note": "not now"}, headers=h).json()["status"] == "rejected"
    assert live() == (before, {"price": 700})

@pytest.mark.parametrize("change", ["edit", "add", "drop"])
def test_drafts_changed_after_asking_are_not_published(client, admin, change):
    before = live()[0]; draft(client, admin); r = ask(client, admin)
    if change == "edit": draft(client, admin, price=800)
    elif change == "add": draft(client, admin, B, 900)
    else: client.delete(f"/admin/prices/{A}/draft", headers=admin); draft(client, admin, B, 900)
    x = approve(client, r, as_role(client, "finance_approver")).json()
    assert x["status"] == "failed" and x["result"]["status"] == 409 and live()[0] == before

def test_the_approver_may_not_have_written_a_draft(client, admin):
    h = as_role(client, "finance_approver"); before = live()[0]; draft(client, h); r = ask(client, admin)
    x = approve(client, r, h).json(); assert x["status"] == "failed" and live() == (before, {"price": 700})

@pytest.mark.parametrize("role", ["pricing_editor", "support_agent", "creator"])
def test_only_price_approvers_approve(client, admin, role):
    before = live()[0]; draft(client, admin); r = ask(client, admin)
    assert approve(client, r, as_role(client, role)).status_code == 403 and live()[0] == before

def test_signed_out_and_members_cannot_ask(client, riya):
    assert client.post("/admin/prices/publish", json={}).status_code == 401 and ask(client, riya).status_code == 403
    assert client.post("/admin/prices/rollback", json={"version": 1}, headers=riya).status_code == 403

def test_rollback_is_not_a_way_round(client, admin):
    draft(client, admin); second(client, ask(client, admin)); r = client.post("/admin/prices/rollback", json={"version": 1}, headers=admin)
    assert r.status_code == 202 and live()[0] == 700 and approve(client, r, admin).status_code == 403 and live()[0] == 700
    second(client, r); assert live()[0] != 700

def test_rollback_fails_if_drafts_changed(client, admin):
    draft(client, admin); second(client, ask(client, admin)); r = client.post("/admin/prices/rollback", json={"version": 1}, headers=admin); draft(client, admin, B, 900)
    assert approve(client, r, as_role(client, "finance_approver")).json()["status"] == "failed" and live(B)[1] == {"price": 900}

def test_one_request_at_a_time_and_old_requests_do_not_execute(client, admin):
    draft(client, admin); r = ask(client, admin); assert ask(client, admin).status_code == 409
    with SessionLocal() as db: q = db.get(MC.ApprovalRequest, r.json()["request"]["id"]); q.payload = {"note": "made before this rule"}; db.commit()
    assert approve(client, r, as_role(client, "finance_approver")).json()["status"] == "failed" and live()[1] == {"price": 700}

def test_two_approvers_at_once_publish_once(client, admin):
    draft(client, admin); r = ask(client, admin); v = version(); hs = [as_role(client, "finance_approver")]
    with SessionLocal() as db: u = db.get(M.User, "u4"); u.role = "finance_admin"; db.commit(); email = u.email
    hs.append(login(client, email)); out = []
    ts = [threading.Thread(target=lambda h=h: out.append(approve(client, r, h).status_code)) for h in hs]; [t.start() for t in ts]; [t.join(20) for t in ts]
    assert sorted(out) == [200, 409] and version() == v + 1

def test_live_prices_are_untouched_by_this_change(client, admin):
    with SessionLocal() as db: PB.ensure(db); db.commit(); a = {i.code: (i.price, i.active) for i in db.query(PB.PriceItem)}
    draft(client, admin); ask(client, admin)
    with SessionLocal() as db: assert a == {i.code: (i.price, i.active) for i in db.query(PB.PriceItem)}
