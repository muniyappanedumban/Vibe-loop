"""#347 lead billing: pay per valid lead from the wallet (off by default), no overspend, dispute refund, Glow+Hush notices,
xlsx/pdf export, consented join with admin cap, form/response caps, retention counted from close."""
import io, zipfile
from app import models as M, models_ads as A
from app.db import SessionLocal
from app.routes_leadforms import LeadResponse
from tests.test_lead_forms import FORM, person, setup
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # who buys and sells here is an adult; the seed's people have no date

WHY = {"reason": "owner approved lead pricing test"}
RIYA = "usr_riya"


from tests.test_lead_forms import person
def advertiser(balance: int, status="verified") -> str:
    with SessionLocal() as db:
        a = A.Advertiser(owner_id=RIYA, business_name="Riya's Chai", email="b@t.example", category="food", status=status); db.add(a); db.flush()
        if balance: db.add(A.AdWalletEntry(advertiser_id=a.id, kind="topup", amount=balance, idem=f"t:{a.id}"))
        db.commit(); return a.id

def wallet(aid: str) -> int:
    from app.routes_advertisers import wallet as w
    with SessionLocal() as db: return w(db, aid)

def billing(client, admin, on=True, price=500, **kw):
    r = client.put("/admin/leads/settings", headers=admin, json={"billing": {"enabled": on, "pricePaise": price, "leadsFree": False, **kw}, **WHY}); assert r.status_code == 200, r.text
    return r.json()

def answer(client, code, i, **kw):
    return client.post(f"/f/{code}", json={"values": {"name": f"N{i}", "phone": f"98765{i:05d}", "guests": "4"}, "consent": True, **kw}, headers=person(f"resp_b{i}"))


def test_billing_off_by_default_no_charge(client, admin, riya):
    aid = advertiser(1000); f, code = setup(client, admin, riya)
    s = client.get("/admin/leads/settings", headers=admin).json(); assert s["billing"]["enabled"] is False and s["billingLive"] is False
    assert answer(client, code["web"], 1).json()["submitted"] and wallet(aid) == 1000


def test_pay_per_valid_lead_once_and_no_overspend(client, admin, riya):
    aid = advertiser(1000); f, code = setup(client, admin, riya); billing(client, admin)
    assert answer(client, code["web"], 1).json()["submitted"] and wallet(aid) == 500
    assert answer(client, code["qr"], 1).json()["duplicate"] is True and wallet(aid) == 500      # duplicate: never billed
    assert answer(client, code["web"], 2).json()["submitted"] and wallet(aid) == 0
    r = answer(client, code["web"], 3); assert r.status_code == 409                                 # empty wallet: form pauses
    with SessionLocal() as db: assert db.query(LeadResponse).filter(LeadResponse.form_id == f["id"]).count() == 2


def test_price_must_be_in_approved_range_and_set(client, admin):
    for bad in (50, 1000, "5", True):
        assert client.put("/admin/leads/settings", headers=admin, json={"billing": {"pricePaise": bad}, **WHY}).status_code == 422
    assert client.put("/admin/leads/settings", headers=admin, json={"billing": {"enabled": True}, **WHY}).status_code == 409   # no price yet
    assert client.put("/admin/leads/settings", headers=admin, json={"billing": {"enabled": True}}).status_code == 422         # reason


def test_unverified_or_missing_advertiser_pauses_form(client, admin, riya):
    f, code = setup(client, admin, riya); billing(client, admin)
    assert answer(client, code["web"], 1).status_code == 409                                       # no advertiser account
    advertiser(5000, status="pending")
    assert answer(client, code["web"], 2).status_code == 409


def test_dispute_invalid_refunds_valid_restores(client, admin, riya):
    aid = advertiser(1000); f, code = setup(client, admin, riya); billing(client, admin)
    r1 = answer(client, code["web"], 1).json()["id"]; r2 = answer(client, code["web"], 2).json()["id"]; assert wallet(aid) == 0
    for rid in (r1, r2): client.post(f"/lead-forms/{f['id']}/responses/{rid}/dispute", json={"reason": "fake number"}, headers=riya)
    with SessionLocal() as db: r = db.get(LeadResponse, r1); r.note = "my own note\n" + r.note + "\nprivate line"; x = db.get(LeadResponse, r2); x.dispute = None; x.note += "\nprivate line"; db.commit()   # r2: disputed before the reason had its own place
    rows = {x["id"]: x for x in client.get("/admin/leads/disputes", headers=admin).json()["items"]}
    assert set(rows) >= {r1, r2} and rows[r1]["why"] == rows[r2]["why"] == "fake number" and rows[r1]["amount"] == 500 and "98765" not in str(rows) and "private" not in str(rows)   # never the answers or the business's own notes
    assert client.get("/admin/leads/disputes", headers=riya).status_code == 403
    x = client.post(f"/admin/leads/responses/{r1}/resolve", headers=admin, json={"decision": "invalid", **WHY}).json()
    assert x["status"] == "invalid" and x["refundedPaise"] == 500 and wallet(aid) == 500
    assert client.post(f"/admin/leads/responses/{r1}/resolve", headers=admin, json={"decision": "invalid", **WHY}).status_code == 404  # not twice
    assert client.post(f"/admin/leads/responses/{r2}/resolve", headers=admin, json={"decision": "valid", **WHY}).json() == {"id": r2, "status": "new", "refundedPaise": 0}
    assert wallet(aid) == 500


def test_owner_notified_in_glow_and_hush_without_answers(client, admin, riya):
    f, code = setup(client, admin, riya); answer(client, code["web"], 7)
    with SessionLocal() as db:
        ns = db.query(M.Notice).filter(M.Notice.user_id == RIYA, M.Notice.title == "New lead").all()
    assert {n.module for n in ns} == {"social", "chat"} and all("98765" not in (n.body or "") for n in ns)


def test_xlsx_and_pdf_exports(client, admin, riya):
    f, code = setup(client, admin, riya); answer(client, code["web"], 1); client.post(f"/f/{code['web']}", json={"values": {"name": "=HYPERLINK(1)", "phone": "9000000001", "guests": "2"}, "consent": True}, headers=person("resp2"))
    x = client.get(f"/lead-forms/{f['id']}/export.xlsx", headers=riya); assert x.status_code == 200
    z = zipfile.ZipFile(io.BytesIO(x.content)); sheet = z.read("xl/worksheets/sheet1.xml").decode()
    assert "received_ist" in sheet and "N1" in sheet and "'=HYPERLINK(1)" in sheet             # formula guard kept
    p = client.get(f"/lead-forms/{f['id']}/export.pdf", headers=riya); assert p.status_code == 200 and p.content[:5] == b"%PDF-"
    assert client.get(f"/lead-forms/{f['id']}/export.xlsx", headers=person("usr_lf_x")).status_code == 404


def test_consented_join_hush_group_with_cap(client, admin, riya):
    with SessionLocal() as db:
        c = M.Conv(title="Chai lovers", group=True, members=[RIYA], created_by=RIYA, state={RIYA: {}}); db.add(c); db.commit(); gid = c.id
    assert client.post("/lead-forms", json={**FORM, "name": "Other group", "join": {"kind": "group", "refId": "nope"}}, headers=riya).status_code in (403, 404)
    f, code = setup(client, admin, riya, join={"kind": "group", "refId": gid})
    a, b, c3 = person("usr_lj_a"), person("usr_lj_b"), person("usr_lj_c")
    assert "joined" not in answer(client, code["web"], 1, join=False).json()["receipt"]             # box not ticked
    assert client.post(f"/f/{code['web']}", json={"values": {"name": "A", "phone": "9111111111", "guests": "1"}, "consent": True, "join": True}, headers=a).json()["receipt"]["joined"] == "joined"
    client.put("/admin/leads/settings", headers=admin, json={"joinCaps": {"group": 2}, **WHY})
    assert client.post(f"/f/{code['web']}", json={"values": {"name": "B", "phone": "9222222222", "guests": "1"}, "consent": True, "join": True}, headers=b).json()["receipt"]["joined"] == "full"
    with SessionLocal() as db: assert db.get(M.Conv, gid).members == [RIYA, "usr_lj_a"]


def test_consented_join_town_respects_ban(client, admin, riya):
    ban_h = person("usr_lj_ban"); t_h = person("usr_lj_t")
    with SessionLocal() as db:
        t = M.Town(id=M.nid("t"), name="Chai Town", about="x", hue=1, open=True, owner_id=RIYA); db.add(t); db.flush()
        db.add(M.TownMember(town_id=t.id, user_id=RIYA, role="owner")); db.add(M.TownBan(town_id=t.id, user_id="usr_lj_ban", by=RIYA)); db.commit(); tid = t.id
    f, code = setup(client, admin, riya, join={"kind": "town", "refId": tid})
    ok = client.post(f"/f/{code['web']}", json={"values": {"name": "A", "phone": "9333333333", "guests": "1"}, "consent": True, "join": True}, headers=t_h)
    assert ok.json()["receipt"]["joined"] == "joined"
    bn = client.post(f"/f/{code['web']}", json={"values": {"name": "B", "phone": "9444444444", "guests": "1"}, "consent": True, "join": True}, headers=ban_h)
    assert bn.json()["receipt"]["joined"] == "blocked"


def test_form_and_response_caps(client, admin, riya):
    f, code = setup(client, admin, riya)
    client.put("/admin/leads/settings", headers=admin, json={"maxFormsPerOwner": 1, "maxResponsesPerForm": 1, **WHY})
    assert client.post("/lead-forms", json={**FORM, "name": "Second form"}, headers=riya).status_code == 409
    assert answer(client, code["web"], 1).json()["submitted"] and answer(client, code["web"], 2).status_code == 409


@pytest.mark.parametrize("told,kept", [(7, 7), (365, 90)])
def test_closing_a_form_never_keeps_answers_longer_than_people_were_told(client, admin, riya, told, kept):
    f, code = setup(client, admin, riya, retentionDays=told); rid = answer(client, code["web"], 1).json()["id"]
    for _ in range(2): client.post(f"/lead-forms/{f['id']}/close", headers=riya)
    with SessionLocal() as db: left = (db.get(LeadResponse, rid).purge_at - M.now_ms()) / 86_400_000; assert kept - 1 < left <= kept


@pytest.mark.parametrize("days,lo,hi", [(3, 2, 4), (0, 6, 8)])
def test_close_uses_the_period_staff_saved(client, admin, riya, days, lo, hi):
    with SessionLocal() as db: db.merge(M.KV(ns="privacy", key="retention", value={"leadFormsDays": days})); db.commit()
    f, code = setup(client, admin, riya, retentionDays=7); rid = answer(client, code["web"], 1).json()["id"]
    client.post(f"/lead-forms/{f['id']}/close", headers=riya)
    with SessionLocal() as db: assert lo * 86_400_000 < db.get(LeadResponse, rid).purge_at - M.now_ms() < hi * 86_400_000      # 0: the answer keeps the form's own 7 days


def test_concurrent_leads_never_overspend(client, admin, riya):
    """Review M1: two responses at the same moment against a balance for one lead → exactly one is charged and stored."""
    import threading
    from fastapi.testclient import TestClient
    from app.main import app
    aid = advertiser(500); f, code = setup(client, admin, riya); billing(client, admin)
    out, go = [], threading.Barrier(4); hs = [person(f"resp_c{i}") for i in range(4)]      # made before the threads: each answer is a signed-in adult's
    def fire(i):
        c = TestClient(app); go.wait()
        out.append(c.post(f"/f/{code['web']}", json={"values": {"name": f"R{i}", "phone": f"97000{i:05d}", "guests": "1"}, "consent": True}, headers=hs[i]).status_code)
    ts = [threading.Thread(target=fire, args=(i,)) for i in range(4)]
    for t in ts: t.start()
    for t in ts: t.join()
    assert sorted(out) == [200, 409, 409, 409] and wallet(aid) == 0
    with SessionLocal() as db: assert db.query(LeadResponse).filter(LeadResponse.form_id == f["id"]).count() == 1


def test_group_join_refused_when_blocked(client, admin, riya):
    """Review M2: someone the group owner blocked (or who blocked the owner) can't land in the group via the form."""
    with SessionLocal() as db:
        c = M.Conv(title="Chai lovers", group=True, members=[RIYA], created_by=RIYA, state={RIYA: {}}); db.add(c); db.commit(); gid = c.id
    f, code = setup(client, admin, riya, join={"kind": "group", "refId": gid})
    h = person("usr_lj_blk")
    from app.v2common import blocked_between
    with SessionLocal() as db:
        db.add(M.Edge(kind="block", user_id=RIYA, target="usr_lj_blk")); db.commit(); assert blocked_between(db, RIYA, "usr_lj_blk")
    r = client.post(f"/f/{code['web']}", json={"values": {"name": "B", "phone": "9555555555", "guests": "1"}, "consent": True, "join": True}, headers=h).json()
    assert r["receipt"]["joined"] == "blocked"
    with SessionLocal() as db: assert "usr_lj_blk" not in db.get(M.Conv, gid).members


def test_control_characters_dont_corrupt_exports(client, admin, riya):
    """Review L3: an answer with XML-illegal control characters still gives a valid xlsx and pdf."""
    import xml.dom.minidom
    f, code = setup(client, admin, riya)
    client.post(f"/f/{code['web']}", json={"values": {"name": "Bad\x01\x08Name", "phone": "9666666666", "guests": "1"}, "consent": True}, headers=person("resp4"))
    x = client.get(f"/lead-forms/{f['id']}/export.xlsx", headers=riya)
    sheet = zipfile.ZipFile(io.BytesIO(x.content)).read("xl/worksheets/sheet1.xml").decode()
    xml.dom.minidom.parseString(sheet); assert "BadName" in sheet
    assert client.get(f"/lead-forms/{f['id']}/export.pdf", headers=riya).content[:5] == b"%PDF-"


def test_each_lead_says_whether_it_was_billed_and_why(client, admin, riya):
    """R67: {billed, amount, reason} per lead, read from the wallet (what was really paid)."""
    aid = advertiser(1000); f, code = setup(client, admin, riya)
    r0 = answer(client, code["web"], 1).json()["id"]                                              # billing off
    billing(client, admin)
    r1 = answer(client, code["web"], 2).json()["id"]; r2 = answer(client, code["web"], 3).json()["id"]
    client.post(f"/lead-forms/{f['id']}/responses/{r2}/dispute", json={"reason": "fake number"}, headers=riya)
    client.post(f"/admin/leads/responses/{r2}/resolve", headers=admin, json={"decision": "invalid", **WHY})
    b = {x["id"]: x["billing"] for x in client.get(f"/lead-forms/{f['id']}/responses", headers=riya).json()}
    assert b[r0] == {"billed": False, "amount": 0, "reason": "not charged"}
    assert b[r1] == {"billed": True, "amount": 500, "reason": "valid lead"}
    assert b[r2] == {"billed": False, "amount": 0, "reason": "refunded: staff found it invalid"}


# ---------------------------------------------------------------- lead pricing (vl6-leadprice)
def test_pricing_defaults_free_after_no_fee(client, admin, riya):
    s = client.get("/admin/leads/settings", headers=admin).json()["billing"]
    assert s["leadsFree"] is True and s["chargeWhen"] == "after" and s["applyFeeOn"] is False and s["applyFeePaise"] == 0
    aid = advertiser(1000); f, code = setup(client, admin, riya)
    assert client.put("/admin/leads/settings", headers=admin, json={"billing": {"enabled": True, "pricePaise": 500}, **WHY}).json()["billingLive"] is False  # still free
    g = client.get(f"/f/{code['web']}", headers=person("resp_b1")).json(); assert g["applyFeePaise"] is None
    assert answer(client, code["web"], 1).json()["submitted"] and wallet(aid) == 1000


def test_before_deposit_drawdown_and_refund_on_close(client, admin, riya):
    aid = advertiser(5000); billing(client, admin, chargeWhen="before")
    f, code = setup(client, admin, riya, targetCount=3); assert wallet(aid) == 3500                    # deposit 3 x 500
    assert answer(client, code["web"], 1).json()["submitted"] and wallet(aid) == 3500                   # drawn from the deposit
    assert answer(client, code["web"], 2).json()["submitted"] and wallet(aid) == 3500
    rows = client.get(f"/lead-forms/{f['id']}/responses", headers=riya).json()
    assert all(r["billing"]["billed"] and r["billing"]["amount"] == 500 for r in rows)
    assert client.post(f"/lead-forms/{f['id']}/close", headers=riya).status_code == 200 and wallet(aid) == 4000   # 1 unused lead back
    client.post(f"/lead-forms/{f['id']}/close", headers=riya); assert wallet(aid) == 4000               # once
    with SessionLocal() as db:
        back = db.query(A.AdWalletEntry).filter(A.AdWalletEntry.idem == f"leaddepback:{f['id']}").one(); assert back.amount == 500 and back.kind == "refund"
        assert db.query(A.AdWalletEntry).filter(A.AdWalletEntry.idem == f"leaddep:{f['id']}").one().amount == -1500   # never edited


def test_before_exhausted_deposit_refuses_and_short_wallet_cant_go_live(client, admin, riya):
    aid = advertiser(1000); billing(client, admin, chargeWhen="before")
    from tests.test_lead_forms import on, FORM
    on(client, admin)
    assert client.post("/lead-forms", json={**FORM, "targetCount": 3}, headers=riya).status_code == 409 and wallet(aid) == 1000   # needs 1500
    with SessionLocal() as db: assert db.query(A.AdWalletEntry).filter(A.AdWalletEntry.idem.like("leaddep:%")).count() == 0
    f, code = setup(client, admin, riya, targetCount=2); assert wallet(aid) == 0
    with SessionLocal() as db: db.add(A.AdWalletEntry(advertiser_id=aid, kind="topup", amount=5000, idem="t2")); db.commit()
    assert answer(client, code["web"], 1).status_code == 200; billing(client, admin, price=900, chargeWhen="before")   # 500 left < 900
    assert answer(client, code["web"], 2).status_code == 409 and wallet(aid) == 5000                    # before: never past the deposit


def test_both_deposit_then_per_lead(client, admin, riya):
    aid = advertiser(5000); billing(client, admin, chargeWhen="both")
    f, code = setup(client, admin, riya, targetCount=2); assert wallet(aid) == 4000
    assert answer(client, code["web"], 1).status_code == 200 and wallet(aid) == 4000; billing(client, admin, price=900, chargeWhen="both")
    assert answer(client, code["web"], 2).status_code == 200 and wallet(aid) == 3100                    # deposit short: wallet pays
    client.post(f"/lead-forms/{f['id']}/close", headers=riya); assert wallet(aid) == 3600                # unused 500 back


def test_applicant_fee_shown_and_refused_402(client, admin, riya):
    f, code = setup(client, admin, riya)
    assert client.put("/admin/leads/settings", headers=admin, json={"billing": {"applyFeeOn": True, "applyFeePaise": 4900}, **WHY}).status_code == 200
    assert client.get(f"/f/{code['web']}", headers=person("resp_b1")).json()["applyFeePaise"] == 4900
    r = answer(client, code["web"], 1); assert r.status_code == 402 and "fee" in r.json()["detail"]
    with SessionLocal() as db: assert db.query(LeadResponse).filter(LeadResponse.form_id == f["id"]).count() == 0


def test_job_applications_never_pay_rule_303(client, admin, riya):
    import pathlib
    client.put("/admin/leads/settings", headers=admin, json={"billing": {"applyFeeOn": True, "applyFeePaise": 4900}, **WHY})
    f, code = setup(client, admin, riya, template="hiring")
    assert client.get(f"/f/{code['web']}", headers=person("resp_b1")).json()["applyFeePaise"] is None
    assert answer(client, code["web"], 1).status_code == 200
    app = pathlib.Path(__file__).resolve().parents[1] / "app"
    for name in ("routes_hiring.py", "models_hiring.py", "job_board.py", "job_expire.py", "internships.py"):
        src = (app / name).read_text() if (app / name).exists() else ""
        assert "lead_billing" not in src and "apply_fee" not in src and "require_fee_paid" not in src, name


def test_pricing_settings_validation(client, admin):
    for bad in ({"chargeWhen": "never"}, {"applyFeePaise": -1}, {"applyFeePaise": 1.5}, {"applyFeePaise": "10"}, {"leadsFree": "no"},
                {"applyFeeOn": 1}, {"pricePaise": -100}, {"surprise": 1}):
        assert client.put("/admin/leads/settings", headers=admin, json={"billing": bad, **WHY}).status_code == 422, bad
    assert client.put("/admin/leads/settings", headers=admin, json={"billing": {"chargeWhen": "both"}}).status_code == 422   # reason
    r = client.put("/admin/leads/settings", headers=admin, json={"billing": {"chargeWhen": "both", "applyFeePaise": 0}, **WHY}); assert r.status_code == 200
    assert r.json()["billing"]["chargeWhen"] == "both"
