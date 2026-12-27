"""Rights on EVERY admin address, really asked (not read from the code): an ordinary person, a staff person who was given nothing,
and the auditor (reads everything, changes nothing). A new admin route without perm() turns this red."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.conftest import login
from tests.test_staff_2fa_everywhere import addresses
from tests.test_trust_safety import cfg

# Addresses any staff person reaches, because the right is asked inside. SHOWS answer them with something: their own things, or nothing private.
SHOWS = {("get", "/admin/me/permissions"), ("get", "/admin/overview"), ("get", "/admin/academy/lessons"), ("get", "/admin/approvals/content"),      # own rights, plain counts (no money), own lessons, own requests
         ("get", "/admin/reach/stop"), ("get", "/admin/hidden-pages"), ("get", "/admin/break-glass"), ("delete", "/admin/break-glass"), ("get", "/admin/shop"), ("get", "/admin/exact"), ("get", "/admin/governance/waiting"), ("get", "/admin/festivals/today"),      # the festival of the day, its name and colours, as on the public website; is it stopped, which pages are off, own emergency access, only the desks they may open
         ("get", "/admin/exports"),      # the files this person is having made; nobody else's is named (admin_exports._mine)
         ("get", "/admin/export/reports")}      # only the reports this person may take out as a file; nobody's figures in it (report_files._may asks for the right of each)
# INSIDE refuse a real record by the right for it (report_desk.may_decide, makerchecker._may_decide, shop_admin._staff); this test names records that don't exist.
INSIDE = {("post", "/admin/bookings/tell"),      # needs the write right of the kinds of bookings chosen (booking_notices._who), asked after the form is read
          ("get", "/admin/work-meta/queue"), ("put", "/admin/work-meta/queue/item"),      # each queue asks the right of its own desk (work_meta._may)
          ("get", "/admin/rji/helpers"), ("get", "/admin/rji/helpers/key"), ("post", "/admin/rji/helpers/key/prepare"),      # only the helpers whose right this person has; each other one is refused by its right (raji_helpers._mine; test_raji_helpers asks it)
          ("post", "/admin/exports"), ("get", "/admin/exports/jid/file"), ("delete", "/admin/exports/jid"),      # the file is made by asking its own address again as this person; only one's own files
          ("get", "/admin/export/reports/name"), ("get", "/admin/academy/lessons/lid"), ("post", "/admin/academy/lessons/lid/check"), ("post", "/admin/announcements/gated"), ("patch", "/admin/speakup/tid"), ("get", "/admin/brand-desk"),
          ("post", "/admin/approvals/requests/rid/approve"), ("post", "/admin/approvals/requests/rid/reject"), ("post", "/admin/approvals/requests/rid/cancel"), ("post", "/admin/break-glass"), ("put", "/admin/announcements/aid/rules"),
          ("get", "/admin/shop/desks/key"), ("get", "/admin/shop/desks/key/rid"), ("post", "/admin/shop/desks/key/rid"), ("put", "/admin/shop/desks/key"), ("post", "/admin/shop/desk-cards/key"), ("get", "/admin/shop/files/key.csv"), ("get", "/admin/exact"), ("post", "/admin/reach/stop"), ("post", "/admin/reach/resume")}      # reach: promo_settings._kill_perm after the body is read
# The auditor may also try a word, ask the Lift helper, try a fee rule on a sample order, ask where a setting is and fix the audit log's own seal: none of them changes anything about a person.
AUDITOR = {("post", "/admin/shop/agreements/rid/file"),      # opens one agreement's file; needs shop_stores.read, the reason is written down, nothing changes
           ("post", "/admin/safety/words/test"), ("post", "/admin/shop/fee-rules/try"),
           ("post", "/admin/shop/order-try"),      # the trial calculator: a POST only for its long form, needs config.read, saves nothing (order_try.py; test_order_try counts the rules before and after)
           ("post", "/admin/audit/chain/anchor"), ("post", "/admin/lift/raji"), ("post", "/admin/helper/find")}

def staff(client, admin, role):
    cfg(client, admin, {"security": {"granularRoles": True, "staffMfaRequired": False}}); h = login(client, "u1@demo.vibeloop.app")
    with SessionLocal() as db: db.get(M.User, client.get("/me", headers=h).json()["id"]).role = role; db.commit()
    return h

def extra(xs, also=frozenset()):
    """One line for each address that answered and shouldn't have."""
    return [f"{m} {p} {c}" for m, p, c in xs if not ((m, p) in SHOWS | also or (m, p) in INSIDE and c in (400, 404, 409, 422))]

def answered(client, h, todo):
    out = []
    for m, p in todo:
        r = client.request(m.upper(), p, headers=h, **({} if m in ("get", "delete") else {"json": {}}))
        if r.status_code not in (401, 403): out.append((m, p, r.status_code))
    return out

@pytest.mark.timeout(900)
def test_an_ordinary_person_gets_nothing(client, admin, riya):
    assert answered(client, riya, addresses()) == []

@pytest.mark.timeout(900)
def test_staff_without_a_right_gets_nothing(client, admin):
    bad = extra(answered(client, staff(client, admin, "custom"), addresses())); assert not bad, "\n".join(bad)

@pytest.mark.timeout(900)
def test_the_auditor_changes_nothing(client, admin):
    h = staff(client, admin, "auditor"); assert client.get("/admin/audit", headers=h).status_code == 200
    bad = extra(answered(client, h, [x for x in addresses() if x[0] != "get"]), AUDITOR); assert not bad, "\n".join(bad)

def test_sums_of_money_only_for_finance(client, admin):
    assert client.get("/admin/overview", headers=admin).json()["gross"] is not None
    v = client.get("/admin/overview", headers=staff(client, admin, "moderator")).json()
    assert v["users"] and (v["gross"], v["fees"], v["pendingPayouts"]) == (None, None, None)

def test_a_real_report_is_refused_by_the_right(client, admin, riya):
    """INSIDE, with a record that exists: staff without the right get 403, not the record."""
    t = client.post("/speakup", headers=riya, json={"category": "other", "targetType": "none", "details": "A report made for this test only"}); assert t.status_code in (200, 201), t.text
    r = client.patch(f"/admin/speakup/{t.json()['id']}", headers=staff(client, admin, "custom"), json={"status": "closed"}); assert r.status_code == 403
