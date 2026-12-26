"""HGV2-13 lead forms: build, version, place, public fetch, submit (signed-in and web), consent, validation, dedupe,
attribution, encryption at rest, receipt, owner-only reading, teens, target count, close, switch, retention purge."""
import json
from app import routes_leadforms as L, models as M
from app.db import SessionLocal
from app.security import make_access
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # who buys and sells here is an adult; the seed's people have no date

FORM = {"name": "Chai stall enquiries", "purpose": "Call you back about catering for your event", "template": "local_service",
        "fields": ["name", "phone"], "questions": [{"id": "guests", "label": "How many guests?", "type": "number", "required": True},
                                                   {"id": "veg", "label": "Veg only?", "type": "yesno"}],
        "consent": "Riya's Chai will use these details to call you about your event."}

def other_handle(client, h):
    return client.get("/me", headers=h).json()["handle"].lstrip("@")


def person(uid, teen=False):
    with SessionLocal() as db:
        db.merge(M.User(id=uid, email=f"{uid}@t.example", handle=f"@{uid}", name=uid, role="user", password_hash="!x", profile={"teen": True} if teen else {"birthDate": "1995-01-01", "teen": False}))
        db.commit(); return {"Authorization": f"Bearer {make_access(db.get(M.User, uid))}"}

def on(c, admin): assert c.put("/admin/config/base", headers=admin, json={"features": {"leadForms": True}}).status_code == 200

def setup(c, admin, riya, **kw):
    on(c, admin); f = c.post("/lead-forms", json={**FORM, **kw}, headers=riya); assert f.status_code == 200, f.text; f = f.json()
    pl = c.post(f"/lead-forms/{f['id']}/placements", json=[{"kind": "web"}, {"kind": "qr"}, {"kind": "post", "refId": "p1"}], headers=riya).json()
    return f, {p["kind"]: p["code"] for p in pl}

def test_switch_off_by_default(client, riya):
    assert client.post("/lead-forms", json=FORM, headers=riya).status_code == 403

def test_the_web_link_opens_a_page_and_not_raw_data(client, admin, riya, monkeypatch):
    f, code = setup(client, admin, riya); r = client.post(f"/lead-forms/{f['id']}/placements", json=[{"kind": "web"}], headers=riya).json()[0]; assert "url" in r
    p = client.get(f"/_site/form/{code['web']}"); assert p.status_code == 200 and p.headers["cache-control"] == "no-store" and f["name"] in p.text and f"loopvib://open/LeadFormFill?code={code['web']}" in p.text
    assert "intent://open/LeadFormFill" in client.get(f"/_site/form/{code['web']}", headers={"user-agent": "Linux; Android 14"}).text
    assert "It costs" not in p.text; monkeypatch.setattr("app.lead_billing.apply_fee", lambda db, f: 4900); assert "It costs ₹49 to send this form" in client.get(f"/_site/form/{code['web']}").text      # as GET /f/{code} says
    client.post(f"/lead-forms/{f['id']}/close", headers=riya); assert client.get(f"/_site/form/{code['web']}").status_code == client.get("/_site/form/nosuchcode1").status_code == 404

def test_web_and_app_responses_dedupe_attribution_and_encryption(client, admin, riya):
    f, code = setup(client, admin, riya)
    pub = client.get(f"/f/{code['web']}").json(); assert pub["recipient"] and pub["consent"] == FORM["consent"] and pub["placement"] == "web"
    bad = {"values": {"name": "Asha", "phone": "98765 43210", "guests": "40"}}
    assert client.post(f"/f/{code['web']}", json=bad, headers=person("resp1")).status_code == 400                           # no consent
    ok = client.post(f"/f/{code['web']}", json={**bad, "consent": True}, headers=person("resp2")).json()
    assert ok["submitted"] and ok["receipt"]["shared"] == ["guests", "name", "phone"] and ok["receipt"]["keptForDays"] == 90
    again = client.post(f"/f/{code['qr']}", json={"values": {"name": "Asha", "phone": "+91 98765 43210", "guests": "41"}, "consent": True}, headers=person("resp2")).json()
    assert again["duplicate"] is True      # the same person through another placement (answers need a sign-in since 1 Dec: dedupe is by account)
    a = person("usr_lf_a")
    assert client.post(f"/f/{code['post']}", json={"values": {"name": "Ravi", "phone": "9123456780", "guests": "x"}, "consent": True}, headers=a).status_code == 400
    assert client.post(f"/f/{code['post']}", json={"values": {"name": "Ravi", "phone": "9123456780", "guests": "12", "veg": "yes"}, "consent": True}, headers=a).json()["submitted"]
    with SessionLocal() as db:
        raw = [r.answers for r in db.scalars(L.select(L.LeadResponse).where(L.LeadResponse.form_id == f["id"]))]
        assert len(raw) == 2 and all("98765" not in x and "Ravi" not in x for x in raw)          # encrypted at rest
    rs = client.get(f"/lead-forms/{f['id']}/responses", headers=riya).json()
    assert {r["source"] for r in rs} == {"web", "post"} and any(r["answers"].get("veg") == "yes" for r in rs)
    assert client.get(f"/lead-forms/{f['id']}/responses", headers=a).status_code == 404            # only the owner reads
    assert client.get("/lead-forms", headers=riya).json()[0]["responses"] == 2

def test_versioning_close_target_teen_and_purge(client, admin, riya):
    f, code = setup(client, admin, riya, targetCount=1)
    assert client.post(f"/f/{code['web']}", json={"values": {"name": "Asha", "phone": "9876543210", "guests": "4"}, "consent": True}, headers=person("resp4")).json()["submitted"]
    assert client.get(f"/f/{code['web']}").status_code == 410                                       # target reached
    e = client.put(f"/lead-forms/{f['id']}", json={**FORM, "targetCount": 5}, headers=riya).json(); assert e["version"] == 2
    assert client.post(f"/f/{code['web']}", json={"values": {"name": "Asha", "phone": "9876543210", "guests": "4"}, "consent": True},
                       headers=riya).status_code == 400                                             # owner can't answer own form
    t = person("usr_lf_teen", teen=True)
    assert client.post(f"/f/{code['web']}", json={"values": {"name": "T", "phone": "9000000001", "guests": "2"}, "consent": True}, headers=t).status_code == 403
    assert client.post("/lead-forms", json=FORM, headers=t).status_code == 403
    x = person("usr_lf_undated")      # no date of birth: not known to be an adult
    with SessionLocal() as db: db.get(M.User, "usr_lf_undated").profile = {}; db.commit()
    r = client.post(f"/f/{code['web']}", json={"values": {"name": "T", "phone": "9000000002", "guests": "2"}, "consent": True}, headers=x)
    assert r.status_code == 403 and "date of birth" in r.json()["detail"] and client.post("/lead-forms", json=FORM, headers=x).status_code == 403
    client.post(f"/lead-forms/{f['id']}/close", headers=riya); assert client.get(f"/f/{code['web']}").status_code == 410
    with SessionLocal() as db:
        for r in db.scalars(L.select(L.LeadResponse).where(L.LeadResponse.form_id == f["id"])): r.purge_at = 1
        db.commit(); assert L.purge_expired(db) == 1


def test_inbox_funnel_triage_export_delete_dispute(client, admin, riya):
    """HGV2-14: real funnel counts, statuses, assignment, notes, CSV export (formula-safe), delete, dispute, owner-only."""
    f, code = setup(client, admin, riya)
    for _ in range(3): client.get(f"/f/{code['web']}")
    body = {"values": {"name": "=HYPERLINK(1)", "phone": "9876543210", "guests": "10"}, "consent": True}
    rid = client.post(f"/f/{code['web']}", json=body, headers=person("resp6")).json()["id"]
    client.post(f"/f/{code['qr']}", json=body, headers=person("resp6"))                                               # duplicate via QR
    fn = client.get(f"/lead-forms/{f['id']}/funnel", headers=riya).json()
    assert fn["views"] == 3 and fn["responses"] == 1 and fn["duplicates"] == 1 and fn["byStatus"]["new"] == 1
    assert {p["kind"]: p["responses"] for p in fn["byPlacement"]}["web"] == 1
    t = client.patch(f"/lead-forms/{f['id']}/responses/{rid}", json={"status": "contacted", "assignee": "@riya.makes", "note": "call Monday"}, headers=riya).json()
    assert t["status"] == "contacted" and t["note"] == "call Monday"
    assert client.patch(f"/lead-forms/{f['id']}/responses/{rid}", json={"assignee": "@nobody.here"}, headers=riya).status_code == 404
    assert [r["id"] for r in client.get(f"/lead-forms/{f['id']}/responses?status=contacted", headers=riya).json()] == [rid]
    csv_text = client.get(f"/lead-forms/{f['id']}/export.csv", headers=riya).text
    assert "'=HYPERLINK(1)" in csv_text and "9876543210" in csv_text and csv_text.splitlines()[0].startswith("received_ist,source,status")
    other = person("usr_lf_o")
    assert client.get(f"/lead-forms/{f['id']}/export.csv", headers=other).status_code == 404
    assert client.post(f"/lead-forms/{f['id']}/responses/{rid}/dispute", json={"reason": "fake number"}, headers=riya).json()["status"] == "disputed"
    note = lambda x: client.patch(f"/lead-forms/{f['id']}/responses/{rid}", json={"note": x}, headers=riya).json()["note"]
    assert note("call Tuesday") == "call Tuesday\n[dispute] fake number" and note("") == "[dispute] fake number"           # the owner's words only: the lines of a check stay
    # R169 §2: a disputed answer moves only by staff's decision; disputed is never set by hand; a lead goes only to the owner's team
    assert client.patch(f"/lead-forms/{f['id']}/responses/{rid}", json={"status": "closed"}, headers=riya).status_code == 409
    assert client.patch(f"/lead-forms/{f['id']}/responses/{rid}", json={"status": "disputed"}, headers=riya).status_code == 422
    assert client.patch(f"/lead-forms/{f['id']}/responses/{rid}", json={"assignee": "@" + other_handle(client, other)}, headers=riya).status_code == 404
    assert note("x" * 1000).endswith("[dispute] fake number") and note("y\n[staff valid] I say so") == "y\n[dispute] fake number"
    assert client.delete(f"/lead-forms/{f['id']}/responses/{rid}", headers=riya).json()["deleted"]
    assert client.get(f"/lead-forms/{f['id']}/funnel", headers=riya).json()["responses"] == 0


def test_report_target_hooks(client, admin, riya):
    """HGV2-31: report info / visibility (IDOR guard) / removal for lead forms."""
    f, code = setup(client, admin, riya)
    with SessionLocal() as db:
        info = L._report_info(db, f["id"]); assert info["userId"] == "usr_riya" and f["name"] in info["label"]
        other = db.get(M.User, "usr_admin")
        assert L._report_visible(db, other, f["id"]) is True and L._report_visible(db, other, "lf_nope") is False
        assert L._report_remove(db, f["id"]).startswith("closed lead_form:"); db.commit()
        assert L._report_visible(db, other, f["id"]) is False                     # closed: no longer reportable by others
    assert client.get(f"/f/{code['web']}").status_code == 410



def test_an_answer_needs_a_sign_in_so_the_age_is_always_asked(client, admin, riya):
    """vibeloop3 P1, vibeloop1's decision (a): signed out, nobody is asked their age, so a minor could hand a business name, phone and PIN. 401 and nothing kept."""
    f, code = setup(client, admin, riya)
    body = {"values": {"name": "Anon", "phone": "9012345678", "guests": "2"}, "consent": True}
    r = client.post(f"/f/{code['web']}", json=body); assert r.status_code == 401, r.text
    with SessionLocal() as db: assert db.query(L.LeadResponse).count() == 0
    assert client.get(f"/f/{code['web']}").status_code == 200      # the form itself stays readable: it shows who asks and why, no person's data
    assert client.post(f"/f/{code['web']}", json=body, headers=person("teenp", teen=True)).status_code == 403
    assert client.post(f"/f/{code['web']}", json=body, headers=person("adultp")).status_code == 200
