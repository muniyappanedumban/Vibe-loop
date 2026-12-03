"""Publishing or rolling back base prices always needs a second person, the owner included."""
import threading
import pytest
from app import models as M, price_book as PB, makerchecker as MC
from app.db import SessionLocal
from tests.conftest import login
from tests.test_admin_roles import as_role
from tests.test_price_book import second


@pytest.fixture(autouse=True)
def _book_seeded(client):      # after `client`: it creates the tables
    """The book is seeded on its first read (PB.ensure); these tests also read price rows straight from the database, so it is seeded before each one (a fresh Postgres has none)."""
    with SessionLocal() as db: PB.ensure(db); db.commit()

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


def rename(uid, handle):
    with SessionLocal() as db: db.get(M.User, uid).handle = handle; db.commit()

def test_writing_the_price_and_letting_someone_else_touch_the_draft_is_still_writing_it(client, admin):
    h = as_role(client, "finance_approver"); before = live()[0]; draft(client, h)
    assert client.put(f"/admin/prices/{A}", headers=admin, json={"name": "New name"}).status_code == 200   # draft_by is now the owner
    x = approve(client, ask(client, admin), h).json(); assert x["status"] == "failed" and "Someone else" in x["result"]["error"] and live()[0] == before

def test_changing_your_handle_does_not_make_you_someone_else(client, admin):
    h = as_role(client, "finance_approver"); before = live()[0]; draft(client, h); rename("u5", "@someone.new")
    x = approve(client, ask(client, admin), h).json(); assert x["status"] == "failed" and live()[0] == before

def test_dropping_a_draft_forgets_who_wrote_it(client, admin):
    with SessionLocal() as db:      # start from a book with no drafts: an earlier case may have left one written by this approver on another line
        for i in db.query(PB.PriceItem).filter(PB.PriceItem.draft.is_not(None)): i.draft, i.draft_by = None, ""; PB._clear_authors(db, i.code)
        db.commit()
    h = as_role(client, "finance_approver"); draft(client, h)
    # dropping a draft is pricing.delete, which an approver doesn't hold (403): the owner drops it
    assert client.delete(f"/admin/prices/{A}/draft", headers=h).status_code == 403 and client.delete(f"/admin/prices/{A}/draft", headers=admin).status_code == 200
    draft(client, admin)
    r = approve(client, ask(client, admin), h).json()
    assert r["status"] == "executed" and live()[0] == 700, r.get("result")      # the request's result says why if it failed

def test_a_draft_from_before_ids_were_kept_is_matched_by_handle(client, admin):
    h = as_role(client, "finance_approver"); draft(client, h)
    with SessionLocal() as db: db.delete(db.get(M.KV, ("priceDraftBy", A))); db.commit()
    assert approve(client, ask(client, admin), h).json()["status"] == "failed"

def back(c, h, v=1): return c.post("/admin/prices/rollback", json={"version": v}, headers=h)

def test_a_rollback_shows_every_line_that_changes_and_why(client, admin):
    old = live()[0]; draft(client, admin); second(client, ask(client, admin))
    with SessionLocal() as db:
        db.add(PB.PriceItem(code="jobs.brand_new", section="jobs", audience="pro", name="Brand new", price=500, active=True)); v = db.get(PB.PriceBookVersion, 1)
        v.snapshot = {**v.snapshot, B: {**v.snapshot[B], "price": 9_900_000, "active": True}}; db.commit()
    r = back(client, admin); p = r.json()["request"]["payload"]["plan"]
    assert p[A]["live"]["price"] == 700 and p[A]["to"]["price"] == old and "why" not in p[A]
    assert p["jobs.brand_new"]["why"] == "newer than that version" and p[B]["why"] == "no longer allowed" and p[B]["to"]["active"] is False
    with SessionLocal() as db: want = {c: x["to"] for c, x in p.items()}
    second(client, r)
    with SessionLocal() as db: assert {c: {k: PB._book(db)[c][k] for k in ("price", "active", "name", "slab")} for c in want} == want

@pytest.mark.parametrize("what", ["price", "rule", "slab"])
def test_a_rollback_fails_if_anything_live_changed_without_a_version(client, admin, what):
    draft(client, admin); second(client, ask(client, admin)); r = back(client, admin)
    with SessionLocal() as db:
        if what == "price": db.get(PB.PriceItem, B).price += 100
        elif what == "rule": db.merge(M.KV(ns="priceRules", key=B, value=[{"id": "r1", "price": 100, "states": ["TN"], "zones": []}]))
        else: db.merge(M.KV(ns="priceSlabs", key=B, value={"type": "x"}))
        db.commit(); now = PB._book(db)
    x = approve(client, r, as_role(client, "finance_approver")).json(); assert x["status"] == "failed" and x["result"]["status"] == 409
    with SessionLocal() as db: assert PB._book(db) == now

def test_the_page_knows_if_nobody_else_can_approve(client, admin):
    with SessionLocal() as db: db.query(M.User).filter(M.User.id != "usr_admin", M.User.role.not_in(("creator", "fan"))).update({"role": "creator"}); db.commit()
    see = lambda: client.get("/admin/prices", headers=admin).json()["canAnyoneElseApprove"]  # noqa: E731
    assert see() is False; as_role(client, "pricing_editor"); assert see() is False; as_role(client, "finance_approver"); assert see() is True
    with SessionLocal() as db: db.get(M.User, "u5").suspended = True; db.commit()
    assert see() is False


def test_reading_a_page_can_never_raise_a_price_or_switch_one_on(client, admin):
    """ensure() runs on reads: it may only lower or switch off what isn't allowed, and says so in the history."""
    with SessionLocal() as db:
        PB.ensure(db); db.commit(); items = db.query(PB.PriceItem).all(); was = {}
        for n, i in enumerate(items):
            if PB.status_of(i.section, i.code) != "approved" and n % 2: i.active = True               # live but not allowed
            elif n % 3 == 0: i.price = 1                                                              # under every minimum and every fixed amount
            elif n % 3 == 1: i.price = 9_999_999                                                      # over every maximum
        for i in items: was[i.code] = (i.price, i.active)
        db.commit(); v = PB._book_version(db)
    for url, h in (("/pricing", {}), ("/admin/prices", admin), ("/admin/prices", admin)): assert client.get(url, headers=h).status_code == 200
    with SessionLocal() as db:
        now = {i.code: (i.price, i.active) for i in db.query(PB.PriceItem)}
        assert not [c for c in was if now[c][0] > was[c][0]] and not [c for c in was if now[c][1] and not was[c][1]]
        for i in db.query(PB.PriceItem).filter_by(active=True): assert PB._in_range(i.section, i.code, i.price), i.code
        x = db.get(PB.PriceBookVersion, v + 1); assert PB._book_version(db) == v + 1 and x.by == "system" and "System:" in x.note
        assert db.query(M.Audit).filter_by(action="price.reconcile").count() == 1

def test_the_history_of_one_line(client, admin, riya):
    before = live()[0]; draft(client, admin); second(client, ask(client, admin)); draft(client, admin, B, 900); second(client, ask(client, admin))      # the second change is another line's
    h = client.get(f"/admin/prices/{A}/history", headers=admin).json()
    assert [x["to"]["price"] for x in h] == [700, before] and h[0]["from"]["price"] == before and h[0]["why"] == "why" and h[1]["from"] is None
    assert h[0]["askedBy"] and h[0]["approvedBy"] and h[0]["askedBy"] != h[0]["approvedBy"]
    assert client.get("/admin/prices/no.such/history", headers=admin).status_code == 404 and client.get(f"/admin/prices/{A}/history", headers=riya).status_code == 403
