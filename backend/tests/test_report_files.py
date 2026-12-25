"""Every admin report as CSV, Excel or PDF (report_files.py; vl5, 26 Dec): one switch, the page's own rights and filters, the exporter that was there."""
import csv, datetime as dt, io, re, zipfile
import pytest
from sqlalchemy import select
from app import models as M
from app.db import SessionLocal
from app.report_files import IST, REPORTS
from tests.conftest import login
from tests.test_trust_safety import cfg

AT, NOW = "/admin/export/reports", dt.datetime.now(IST); MONTH = NOW.strftime("%Y-%m"); DAY = NOW.date().isoformat()
# the filters a page always sends
MS = {"from": M.now_ms() - 86_400_000, "to": M.now_ms() + 86_400_000}
ASKS = {"creators-income": {"from": DAY, "to": DAY}, "gateway-fees": {"month": MONTH}, "affiliate": {"month": MONTH}, "complaints": {"month": MONTH}, "creator-statement": {"id": "u2", "month": MONTH}, "shop-desk": {"id": "history"},
        "orders-shared": {"fromMs": MS["from"], "toMs": MS["to"]}, **{n: {"from": MONTH, "to": MONTH} for n in ("position", "gst", "invoices")}, **{n: MS for n in REPORTS if n.startswith(("money-", "plans-")) and n not in ("money-overview", "money-by-kind")}}
# the pages with a switch of their own
OWN = ("settleTracker", "feeExplorer", "refundCost", "vendorBills", "gstMismatch", "rcmBook", "debitNotes", "adsTotals", "supportReportFile", "affiliatePayout", "invoiceRegister")


def rows(r) -> list[list[str]]: return list(csv.reader(io.StringIO(r.content.decode("utf-8-sig"))))
def get(c, h, name, fmt="csv", **q): return c.get(f"{AT}/{name}", headers=h, params={"fmt": fmt, **ASKS.get(name, {}), **q})
def staff(c, who, role):
    h = login(c, f"{who}@demo.vibeloop.app")
    with SessionLocal() as db: db.get(M.User, who).role = role; db.commit()
    return h

@pytest.fixture()
def on(client, admin):
    cfg(client, admin, {"features": {"reportFiles": True}}); return admin

@pytest.fixture()
def full(client, on):
    """One real row for each report, made the way the app makes it where that is short."""
    from app import costs, debit_notes, disputes, ledger as L, models_recon as R, money_next as MN, pay_more, routes_money as RM, routes_recon as RR
    from app.deferral import DeferralSchedule
    from app.income import IncomeEvent
    from app.routes_ad_billing import AdInvoice
    cfg(client, on, {"features": {k: True for k in ("reportFiles", "money", *OWN)}}); now = M.now_ms()
    with SessionLocal() as db:
        for i, (kind, who) in enumerate((("tip", "u2"), ("subscription", None), ("tip", "u2"))):
            db.merge(M.Order(id=f"ord_rf{i}", user_id="usr_riya", kind=kind, ref_id="ref", creator_id=who, amount=12_345, currency="INR", status="created", provider="razorpay", provider_ref=f"sbx{i}", pay_url="https://x",
                             test_mode=False, at=now, note="")); db.commit()
            RM.mark_paid(db, f"ord_rf{i}", "razorpay"); db.commit()
        r = R.Refund(order_id="ord_rf2", amount=12_345, reason="=not wanted", status="requested", requested_by="test"); db.add(r); db.flush(); RR.finalize(db, r, "processed", "rf_1", "test")
        db.add(M.Payout(creator_id="u2", amount_paise=50_050, token_id="t", status="requested")); db.add(R.ReconRun(by="test", kind="ledger", issues=[{"detail": "x"}]))
        db.add(M.Ticket(id="tk_rf", code="VL-RF1", reporter_id="usr_riya", category="refund", target_id="ord_rf0", target_type="order", details="Too late\nmore", status="open", priority="normal", at=now, updated_at=now))
        db.add(M.Ticket(id="tk_rf2", code="VL-RF2", reporter_id="usr_riya", category="technical", target_type="none", details="How do I", status="open", priority="normal", at=now, updated_at=now))
        if not db.scalar(select(M.Subscription.id).limit(1)): db.add(M.Subscription(user_id="usr_riya", plan_id=db.scalar(select(M.Plan.id).limit(1)), order_id="ord_rf1", status="active", renews_at=now + 10**9, at=now))
        db.merge(DeferralSchedule(order_id="ord_rf1", amount=10_000, unreleased=9_000, start_at=now, end_at=now + 10**9, last_at=now)); db.add(L.LedgerEntry(account="creator", kind="affiliate", creator_id="u2", gross=10_000, commission=0, net=500, status="held", note="n", at=now, idem="rf_aff"))
        db.add(IncomeEvent(key="rf", creator_id="u2", source="tip", day=DAY, month=MONTH, milli=100_000, at=now))
        db.add(AdInvoice(number="VL/T/A/1", fy="2026-27", seq=99_999, kind="invoice", advertiser_id="adv_x", month=MONTH, gross=11_800, taxable=10_000, cgst=900, sgst=900, buyer_gstin="33AAAAA0000A1Z5"))
        for ns, k, v in ((disputes.NS, "dp_rf", {"id": "dp_rf", "provider": "razorpay", "providerRef": "d1", "orderId": "ord_rf0", "amount": 12_345, "status": "open", "outcome": None, "reason": "r", "at": now, "history": [], "dueAt": now}),
                         (pay_more.EVENTS, "razorpay", {"rows": [{"at": now, "result": "paid", "why": "", "order": "ord_rf0"}], "count": {}}), (costs.NS, MONTH, {"bills": [{"service": "aws", "amount": 70_000}], "budget": 90_000}),
                         (MN.NS, "vbills", [{"id": "vb1", "supplier": "Shop", "amount": 4_000, "billNo": "7", "status": "waiting", "at": now, "payRef": None}]), (MN.NS, "rcm", [{"id": "r1", "supplier": "Law", "amount": 5_000, "gst": 900, "at": now, "by": "a", "why": "w"}]),
                         (debit_notes.NS, "dn_rf", {"ref": "x", "amount": 700, "reason": "short", "at": now, "receivedAt": None})): db.merge(M.KV(ns=ns, key=k, value=v))
        db.commit()
    return on


def test_every_report_has_its_columns_and_all_three_files(client, full, riya, monkeypatch):
    """Each column names a key the page's answer really has: a wrong key would be an empty column that nobody notices. No report holds a word of anybody's chats."""
    from app import shop_admin
    monkeypatch.setattr(shop_admin, "_shown", lambda *a: True)      # the Shop itself can't open in a test without its papers
    empty, bad, secret = [], [], "only the two of us 7741"
    for to in ("/chats/c1/messages", "/conv/cv_u1/messages"): assert client.post(to, headers=riya, json={"text": secret}).status_code == 200
    for n, r in REPORTS.items():
        f = {k: get(client, full, n, k) for k in ("csv", "xlsx", "pdf")}
        if no := [x.text[:200] for x in f.values() if x.status_code != 200]: bad.append((n, no)); continue
        assert secret.encode() not in f["csv"].content, n
        assert f["pdf"].content[:5] == b"%PDF-" and zipfile.ZipFile(io.BytesIO(f["xlsx"].content)).testzip() is None and f'{n}-{DAY}.xlsx"' in f["xlsx"].headers["content-disposition"], n
        if r.rows is None: continue
        got = r.rows(client.get(r.at.replace("{id}", str(ASKS.get(n, {}).get("id"))), headers=full, params={**ASKS.get(n, {}), **r.always}).json()); keys = {k for x in got for k in x}
        if not got: empty.append(n)
        elif miss := [k for k, _, _ in r.cols if k not in keys and not re.fullmatch(r"p\d+", k)]: bad.append((n, miss, sorted(keys)))
        assert rows(f["csv"])[0] == [h for _, h, _ in r.cols]
    assert not bad, bad
    assert not empty, f"no row to check: {empty}"


def test_money_is_right_in_the_file(client, full):
    r = rows(get(client, full, "payouts")); assert r[1][2] == r[2][2] == "500.50"      # Payout.amount is rupees, everything else paise
    r = rows(get(client, full, "refunds")); assert r[1][2] == "123.45" and r[1][4] == "'=not wanted" and r[1][0].startswith(DAY[:7])      # a formula stays text
    o = rows(get(client, full, "orders")); a = o[0].index("amount"); mine = [x for x in o if x[0].startswith("ord_rf")]
    assert {x[a] for x in mine} == {"123.45"} and mine[0][o[0].index("at")].startswith(DAY[:7])
    b = rows(get(client, full, "trial-balance")); t = next(x for x in b if x[0].endswith((" rows", " row"))); assert t[2] == t[3] != "0.00"      # debit and credit are the same
    x = zipfile.ZipFile(io.BytesIO(get(client, full, "refunds", "xlsx").content)).read("xl/worksheets/sheet1.xml").decode(); assert "<v>123.45</v>" in x and ">=not wanted<" in x


def test_the_page_filter_reaches_the_file(client, full):
    assert len([x for x in rows(get(client, full, "refunds", status="processed")) if x[1] == "ord_rf2"]) == 1
    r = rows(get(client, full, "refunds", status="failed")); assert r[1][0] == "0 rows" and r[2][0] == "Filters: status: failed"
    assert not any("Filters" in c for x in rows(get(client, full, "trial-balance", account="bank")) for c in x)      # the journal page's filter isn't the balance's
    assert get(client, full, "disputes", status="nonsense").status_code == 422 and get(client, full, "burn-rate", "docx").status_code == 422
    for bad in ("", "../refunds", "u2/pdf", "a" * 41): assert client.get(f"{AT}/creator-statement", headers=full, params={"id": bad, "month": MONTH}).status_code == 422      # only an id, never another address


def test_off_unknown_and_who_may(client, admin):
    assert client.get(AT, headers=admin).json() == {"on": False, "reports": []} and get(client, admin, "refunds").status_code == 404
    cfg(client, admin, {"features": {"reportFiles": True}})
    assert get(client, admin, "nothing").status_code == 404 and get(client, admin, "settlements").status_code == 404      # that page's own switch is off
    assert {x["name"] for x in client.get(AT, headers=admin).json()["reports"]} == set(REPORTS)
    assert client.get(f"{AT}/refunds").status_code == 401 and get(client, login(client, "riya@vibeloop.app"), "refunds").status_code == 403
    v = staff(client, "u4", "finance_viewer"); assert client.get("/admin/finance/overview", headers=v).status_code == 200
    assert get(client, v, "money-overview").status_code == 403 and "money-overview" not in {x["name"] for x in client.get(AT, headers=v).json()["reports"]}      # may look, may not take out
    s = staff(client, "u5", "support"); names = {x["name"] for x in client.get(AT, headers=s).json()["reports"]}
    assert names and not names & {"orders", "payouts", "journal", "action-log"}
    names.remove("shop-desk"); assert get(client, s, "shop-desk").status_code in (403, 404)      # each desk asks its own right
    for n in set(REPORTS) - {"shop-desk"}: assert (get(client, s, n).status_code in (200, 404)) == (n in names), n      # the list and the door agree


def test_no_export_for_a_person_whose_admin_access_says_so(client, admin):
    from app import staff_security as SS
    cfg(client, admin, {"features": {"reportFiles": True, "staff_scopes": True}}); s = staff(client, "u5", "support")
    assert get(client, s, "help-queue").status_code == 200
    assert "/export" in AT and "/export" in SS.EXPORT_MARKS      # enforce_scope reads the address
    assert client.put("/admin/staff/u5/scope", headers=admin, json={"export": False, "reason": "no files"}).status_code == 200
    assert get(client, s, "help-queue").status_code == 403


def test_each_file_is_in_the_action_log_and_a_cut_one_says_so(client, on, monkeypatch):
    from app import report_files as RF
    with SessionLocal() as db:
        db.add_all([M.Payout(creator_id="u2", amount_paise=100, token_id="t", status="requested") for _ in range(230)]); db.commit()
    assert len(rows(get(client, on, "payouts"))) == 233      # three pages of the address, read one after the other
    monkeypatch.setattr(RF, "MOST", 150); r = rows(get(client, on, "payouts")); assert r[-2][0].startswith("Only the newest 200")
    monkeypatch.setattr(RF, "MOST_PDF", 50); p = get(client, on, "payouts", "pdf"); assert p.status_code == 400 and "Take Excel" in p.text
    with SessionLocal() as db: assert [a.detail for a in db.scalars(select(M.Audit).where(M.Audit.action == "report.export").order_by(M.Audit.id))][:1] == ["payouts csv 230 rows "]
