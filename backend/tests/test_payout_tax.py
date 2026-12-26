"""Tax held back on creators' payouts (payoutTax) and tax that was paid to the government (taxHanded). Both are OFF, and no rate stands in the code: the rates here are made up for the test."""
import datetime as dt, hashlib, hmac, json
import pytest
from app import journal as J, models as M, payout_tax as PT
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_makerchecker import finance_staff
from tests.test_payouts_kyc import KYC, approve, providers, request_payout, setup  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")


def on(monkeypatch, *keys):
    from app.cache import cache
    for k in keys: monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()

def rule(c, admin, code=200, ca="CA letter 12", **x):
    r = c.put("/admin/finance/tax-rules", headers=admin, json={"caReference": ca, "payout": {"bps": 1000, "section": "194-O", **x}, "reason": "the CA's letter"}); assert r.status_code == code, r.text; return r.json()

def ready(c, admin, riya, monkeypatch, **x):
    """₹1,000 to pay out, details checked, and a rule of 10% (made up)."""
    setup(c, admin); assert c.put("/me/kyc", json=KYC, headers=riya).status_code == 200; assert c.post("/admin/kyc/usr_riya", json={"status": "verified"}, headers=admin).status_code == 200
    on(monkeypatch, "taxRules", "payoutTax"); rule(c, admin, **x)

def ask(c, h, rupees): r = c.get(f"/me/payouts/tax?amount={rupees}", headers=h); assert r.status_code == 200, r.text; return r.json()
def books(test=True):
    with SessionLocal() as db: b = J.balances(db, include_test=test); assert sum(b.values()) == 0; return {k: v for k, v in b.items() if v}
def by_hand(c, admin, pid, what="paid", **body): r = c.post(f"/admin/payouts/{pid}/{what}", headers=admin, json=body); assert r.status_code == 200, r.text; return r.json()
def told(title):
    with SessionLocal() as db: return [n.body for n in db.query(M.Notice).filter_by(user_id="usr_riya", title=title)]


def test_switched_off_a_payout_is_as_before(client, admin, riya, monkeypatch):
    setup(client, admin); client.put("/me/kyc", json=KYC, headers=riya); client.post("/admin/kyc/usr_riya", json={"status": "verified"}, headers=admin)
    assert BASE["features"]["payoutTax"] is False and BASE["features"]["taxHanded"] is False
    on(monkeypatch, "taxRules"); assert rule(client, admin)["payoutOn"] is False      # a rule that is ready but switched off
    assert ask(client, riya, 100) == {"on": False} and client.get("/me/earnings", headers=riya).json()["payoutTax"] is False
    p = request_payout(client, riya).json(); assert "tax" not in p and "net" not in p
    row = client.get("/admin/payouts", headers=admin).json()[0]; assert row["amount"] == 100 and "tax" not in row
    approve(client, admin, p["id"]); by_hand(client, admin, p["id"], reference="UTR1"); assert books() == {k: v for k, v in books().items() if k != "tds_payable"} and books()["bank"] == -10000
    assert client.get("/admin/finance/tax-handed", headers=admin).status_code == 404


def test_a_rate_comes_from_the_ca_and_only_from_finance(client, admin, riya, monkeypatch):
    on(monkeypatch, "taxRules", "payoutTax"); assert client.get("/admin/finance/tax-rules", headers=admin).json()["payout"] == {}      # nothing is preset
    assert ask(client, riya, 100) == {"on": False}
    assert "CA's reference" in rule(client, admin, 400, ca="")["detail"]; rule(client, admin, 422, bps=3001); rule(client, admin, 422, section="<b>")
    got = rule(client, admin, noPanBps=2000, fromPaise=500000, whole=True); assert got["payout"] == {"bps": 1000, "noPanBps": 2000, "fromPaise": 500000, "whole": True, "section": "194-O"} and got["payoutOn"] is True
    keep = client.put("/admin/finance/tax-rules", headers=admin, json={"caReference": "CA letter 12", "tcsBps": 50, "reason": "stores only"}).json(); assert keep["payout"] == got["payout"] and keep["tcsBps"] == 50      # the stores' rates alone leave it as it is
    assert client.put("/admin/finance/tax-rules", headers=riya, json={"reason": "mine now"}).status_code == 403
    client.put("/admin/approvals/settings", json={"enabled": True}, headers=admin)
    asked = rule(client, admin, 202, bps=500)["request"]; assert "5% (a checked PAN is needed) once a year's payouts are over ₹0" in asked["summary"]
    assert client.get("/admin/finance/tax-rules", headers=admin).json()["payout"]["bps"] == 1000      # not before the second person


@pytest.mark.parametrize("whole,taxes", [(False, [0, 500, 1000]), (True, [0, 2500, 1000])])
def test_what_stays_free_counts_over_the_year(client, admin, riya, monkeypatch, whole, taxes):
    """₹200 of a year stay free. ₹100, ₹150 and ₹100 are asked for: the second one goes over it by ₹50."""
    ready(client, admin, riya, monkeypatch, fromPaise=20000, whole=whole); assert client.get("/me/earnings", headers=riya).json()["payoutTax"] is True
    for rupees, tax in zip((100, 150, 100), taxes):
        seen = ask(client, riya, rupees); assert (seen["tax"], seen["net"], seen["section"]) == (tax, rupees * 100 - tax, "194-O")
        p = request_payout(client, riya, rupees).json(); assert p["amount"] == rupees and p.get("tax", 0) == tax / 100 and p.get("net", rupees) == rupees - tax / 100
    mine = client.get("/me/earnings", headers=riya).json(); assert mine["available"] == 100000 - 35000      # the whole payout leaves the balance
    with SessionLocal() as db: assert db.query(M.KV).filter_by(ns=PT.NS).count() == 2      # nothing is kept of one without tax
    rows = client.get("/admin/payouts", headers=admin).json(); assert sorted(r.get("tax", 0) for r in rows) == sorted(t / 100 for t in taxes)


def test_last_years_payouts_do_not_count(client, admin, riya, monkeypatch):
    ready(client, admin, riya, monkeypatch, fromPaise=20000); p = request_payout(client, riya, 150).json(); assert "tax" not in p
    assert ask(client, riya, 100)["tax"] == 500
    name, start, end = PT.year_of(M.now_ms()); assert PT.year_of(start)[0] == name == PT.year_of(end - 1)[0] and PT.year_of(start - 1)[0] != name != PT.year_of(end)[0]
    assert dt.datetime.fromtimestamp(start / 1000, PT.IST).strftime("%d %m %H:%M") == "01 04 00:00"
    with SessionLocal() as db: db.get(M.Payout, p["id"]).at = start - 1; db.commit()
    assert ask(client, riya, 100)["tax"] == 0


def test_the_provider_sends_what_is_left_and_only_that_settles_it(client, admin, riya, providers, monkeypatch):      # noqa: F811
    ready(client, admin, riya, monkeypatch); p = request_payout(client, riya).json(); assert (p["tax"], p["net"]) == (10, 90); approve(client, admin, p["id"])
    seen = client.get(f"/admin/payouts/send-screen?pid={p['id']}", headers=admin).json()["payout"]; assert (seen["amount"], seen["tax"], seen["net"]) == (100, 10, 90)
    assert client.post(f"/admin/payouts/{p['id']}/send", json={"provider": "razorpayx"}, headers=admin).json()["status"] == "processing"; assert providers["calls"][-1][1]["amount"] == 9000
    def hook(paise, eid):
        ev = json.dumps({"event": "payout.processed", "payload": {"payout": {"entity": {"id": "pout_1", "status": "processed", "utr": "UTR555", "amount": paise, "notes": {"payoutId": p["id"]}}}}}).encode()
        return client.post("/webhooks/razorpayx", content=ev, headers={"X-Razorpay-Signature": hmac.new(b"rzpx_wh", ev, hashlib.sha256).hexdigest(), "X-Razorpay-Event-Id": eid}).json()["status"]
    assert hook(10000, "evt-gross") == "processing"      # the whole amount would mean that the tax was sent to the creator: nobody is told "paid", finance gets an alert
    assert hook(9000, "evt-net") == "paid"
    b = books(); assert (b["bank"], b["tds_payable"]) == (-9000, -1000)
    e = client.get("/me/earnings", headers=riya).json(); assert e["paid"] == 10000 and e["available"] == 90000
    body, = told("Payout sent"); assert "₹90" in body and "₹10 tax (TDS) held back" in body and "UTR555" in body


def test_noted_by_hand_and_sent_back_by_the_bank(client, admin, riya, monkeypatch):
    ready(client, admin, riya, monkeypatch); p = request_payout(client, riya).json(); approve(client, admin, p["id"]); by_hand(client, admin, p["id"], reference="UTR 77")
    was = books(); assert (was["bank"], was["tds_payable"]) == (-9000, -1000); assert "₹10 tax (TDS) held back" in told("Payout sent")[0]
    by_hand(client, admin, p["id"], "failed", reason="the bank sent it back"); left = books(); assert "bank" not in left and "tds_payable" not in left      # the tax comes back with it
    assert client.get("/me/earnings", headers=riya).json()["available"] == 100000
    again = request_payout(client, riya).json(); assert again["tax"] == 10


def test_a_refused_payout_frees_what_it_used(client, admin, riya, monkeypatch):
    ready(client, admin, riya, monkeypatch, fromPaise=20000); p = request_payout(client, riya, 200).json(); assert ask(client, riya, 100)["tax"] == 1000
    at = client.post("/admin/approvals", headers=admin, json={"action": "payout", "payload": f"decide:{p['id']}:rejected"}).json()["token"]
    assert client.post(f"/admin/payouts/{p['id']}/decide", headers=admin, json={"decision": "rejected", "approvalToken": at}).status_code == 200; assert ask(client, riya, 100)["tax"] == 0


def test_without_a_checked_pan(client, admin, riya, monkeypatch):
    setup(client, admin); client.put("/admin/kyc/settings", json={"required": False}, headers=admin); on(monkeypatch, "taxRules", "payoutTax"); rule(client, admin, fromPaise=5000)
    assert ask(client, riya, 50)["tax"] == 0      # no tax yet, so no PAN is needed yet
    r = client.get("/me/payouts/tax?amount=100", headers=riya); assert r.status_code == 403 and r.json()["detail"]["code"] == "need_pan"; assert request_payout(client, riya).status_code == 403
    rule(client, admin, fromPaise=5000, noPanBps=2000); assert ask(client, riya, 100) | {"year": ""} == {"on": True, "amount": 10000, "tax": 1000, "net": 9000, "bps": 2000, "year": "", "section": "194-O"}
    client.put("/me/kyc", json=KYC, headers=riya); assert ask(client, riya, 100)["bps"] == 2000      # sent in, not checked yet
    client.post("/admin/kyc/usr_riya", json={"status": "verified"}, headers=admin); assert ask(client, riya, 100)["bps"] == 1000


def test_nobody_signs_for_an_amount_they_did_not_see(client, admin, riya, monkeypatch):
    ready(client, admin, riya, monkeypatch, bps=3000, fromPaise=50000, whole=True); token = lambda n: client.post("/approvals", headers=riya, json={"action": "payout", "payload": f"{n}"}).json()["token"]      # noqa: E731
    t = token(490); r = client.post("/payouts", headers=riya, json={"amount": 490, "approvalToken": t, "tax": 5}); assert r.status_code == 409 and r.json()["detail"]["code"] == "tax_changed"
    assert client.post("/payouts", headers=riya, json={"amount": 490, "approvalToken": t, "tax": 0}).status_code == 200      # the sign-off was not used up by the refusal
    r = client.get("/me/payouts/tax?amount=20", headers=riya); assert r.status_code == 409 and r.json()["detail"]["code"] == "tax_more" and "₹153" in json.dumps(r.json(), ensure_ascii=False)      # 30% of the whole ₹510 is more than ₹20
    assert client.post("/payouts", headers=riya, json={"amount": 20, "approvalToken": token(20)}).status_code == 409 and ask(client, riya, 300)["net"] == 30000 - 23700


def test_it_stands_in_every_paper(client, admin, riya, monkeypatch):
    ready(client, admin, riya, monkeypatch); on(monkeypatch, "creatorTaxDocs", "money", "transactions"); p = request_payout(client, riya).json(); approve(client, admin, p["id"]); by_hand(client, admin, p["id"], reference="UTR 9")
    fy = PT.year_of(M.now_ms())[0]; y = client.get(f"/me/earnings/tax-summary?fy={fy}", headers=riya).json(); assert y["tds"] == 1000 and y["totals"]["paidOut"] == 10000 and "held back ₹10 of tax" in y["note"]
    month = dt.datetime.now(PT.IST).strftime("%Y-%m"); s = client.get(f"/me/earnings/statement?month={month}", headers=riya).json(); assert s["tds"] == {p["id"]: 1000}
    assert client.get(f"/me/earnings/statement?month={month}&format=pdf", headers=riya).content[:4] == b"%PDF"
    boot = client.get("/bootstrap", headers=riya).json()["payouts"][0]; assert (boot["amount"], boot["tax"], boot["net"]) == (100, 10, 90)
    with SessionLocal() as db:
        from app.pay_more import FILES
        start, end = PT.year_of(M.now_ms())[1:]; head, row = FILES["payout-tax"](db, start, end); line = dict(zip(head, row))
        assert line["pan"].endswith("234F") and "ABCDE1234F" not in str(row) and line["name"] == "Riya Kapoor" and line["section"] == "194-O" and line["year"] == fy and line["status"] == "paid" and [str(line[k]) for k in ("payout amount", "taxed amount", "tax", "sent")] == ["100.00", "100.00", "10.00", "90.00"]
    t = client.get("/me/transactions", headers=riya); assert t.status_code == 200, t.text; x = next(i for i in t.json()["items"] if i["id"] == f"out:{p['id']}"); assert x["amount"] == 9000 and "₹10 tax held back" in x["what"]


# ---------------------------------------------------------------- tax paid to the government
def sold(gst=1800, credit=300, tds=500):
    """A month's sale with GST, a gateway fee with its credit, and a payout with tax held back, straight in the books."""
    with SessionLocal() as db:
        J.post(db, "platform_sale", [("gateway_clearing", None, 10000 + gst), ("revenue_subscription", None, -10000), ("tax_payable", None, -gst)], idem="t:sale"); J.on_settlement(db, "razorpay", "set_1", 5000, 1000, credit, "test")
        J.post(db, "payout", [("creator_payable", "usr_riya", 5000), ("bank", None, tds - 5000), ("tds_payable", None, -tds)], idem="t:payout"); db.commit()

def test_tax_that_was_paid_is_no_longer_owed(client, admin, monkeypatch):
    on(monkeypatch, "finance", "taxHanded"); sold(); at = "/admin/finance/tax-handed"; today = dt.datetime.now(PT.IST).date(); body = {"kind": "gst", "amount": 1800, "credit": 300, "day": today.isoformat(), "reference": "cpin 0001", "reason": "GSTR-3B"}
    assert client.get(at, headers=admin).json() == {"owed": {"gst": 1800, "tds": 500, "credit": 300}, "items": []}; bank = books()["bank"]
    no = lambda **x: client.post(at, headers=admin, json={**body, **x})      # noqa: E731
    assert "₹18" in no(amount=1801).json()["detail"] and no(credit=301).status_code == 400 and no(kind="tds", amount=100).status_code == 400 and no(day=(today + dt.timedelta(days=1)).isoformat()).status_code == 400 and no(reference="x").status_code == 422 and no(amount=0).status_code == 422
    assert client.get(at, headers=admin).json()["items"] == []
    r = no(); assert r.status_code == 200, r.text; r = r.json(); x, = r["items"]; assert r["owed"] == {"gst": 0, "tds": 500, "credit": 0} and (x["kind"], x["amount"], x["credit"], x["fromBank"], x["reference"], x["takenBack"]) == ("gst", 1800, 300, 1500, "CPIN 0001", False)
    assert books()["bank"] == bank - 1500 and no(amount=100, credit=0).status_code in (400, 409)
    r = no(kind="tds", amount=500, credit=0, reference="cpin 0001").json(); assert r["owed"]["tds"] == 0 and len(r["items"]) == 2      # the same number for the other tax is another payment
    month = today.strftime("%Y-%m"); see = lambda: client.get(f"/admin/finance/position?from={month}&to={month}", headers=admin).json()["period"]["gstCollected"]; assert see() == 1800      # noqa: E731  what the month collected stays
    assert client.post(f"/admin/journal/{x['id']}/reverse", headers=admin, json={"reason": "typed twice"}).status_code == 200
    r = client.get(at, headers=admin).json(); assert r["owed"] == {"gst": 1800, "tds": 0, "credit": 300} and [i["takenBack"] for i in r["items"] if i["kind"] == "gst"] == [True] and see() == 1800
    assert no().status_code == 200 and no().status_code in (400, 409); sold_again = client.get(at, headers=admin).json(); assert len(sold_again["items"]) == 3 and sold_again["owed"]["gst"] == 0      # the number is free again, once

def test_one_challan_counts_once(client, admin, monkeypatch):
    on(monkeypatch, "finance", "taxHanded"); sold(); body = {"kind": "gst", "amount": 500, "day": "2026-12-01", "reference": "CPIN-7", "reason": "part"}; put = lambda **x: client.post("/admin/finance/tax-handed", headers=admin, json={**body, **x})      # noqa: E731
    if dt.date.today() < dt.date(2026, 12, 1): body["day"] = dt.date.today().isoformat()
    assert put().status_code == 200; r = put(reference="cpin-7"); assert r.status_code == 409 and r.json()["detail"]["code"] == "written"; assert put(reference="CPIN-8").status_code == 200

def test_writing_it_down_needs_finance_and_a_second_person(client, admin, riya, monkeypatch):
    on(monkeypatch, "finance", "taxHanded"); sold(); body = {"kind": "tds", "amount": 500, "day": "2026-11-30", "reference": "CPIN-9", "reason": "TDS of November"}
    if dt.date.today() < dt.date(2026, 11, 30): body["day"] = dt.date.today().isoformat()
    assert client.post("/admin/finance/tax-handed", headers=riya, json=body).status_code == 403 and client.get("/admin/finance/tax-handed", headers=riya).status_code == 403
    fin = finance_staff(client); client.put("/admin/approvals/settings", json={"enabled": True}, headers=admin); r = client.post("/admin/finance/tax-handed", headers=admin, json=body); assert r.status_code == 202, r.text
    assert "TDS of ₹5 paid to the government" in r.json()["request"]["summary"] and client.get("/admin/finance/tax-handed", headers=admin).json()["owed"]["tds"] == 500
    done = client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", json={"note": "seen the challan"}, headers=fin); assert done.status_code == 200, done.text
    assert client.get("/admin/finance/tax-handed", headers=admin).json()["owed"]["tds"] == 0
