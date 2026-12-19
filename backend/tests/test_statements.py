"""Profit and loss, and balance sheet (statements.py): off by default, read from the journal, balanced, test mode left out, CSV audited."""
from app import journal as J
from app import models as M
from app import statements as ST
from app.db import SessionLocal
from tests.test_calls_v2 import set_features

def _post():
    with SessionLocal() as db:
        J.post(db, "platform_sale", [("gateway_clearing", None, 11800), ("revenue_subscription", None, -10000), ("tax_payable", None, -1800)], idem="st-sale-1")
        J.post(db, "settlement", [("bank", None, 11500), ("gateway_fees", None, 300), ("gateway_clearing", None, -11800)], idem="st-settle-1")
        J.post(db, "platform_sale", [("gateway_clearing", None, 5000), ("revenue_subscription", None, -5000)], idem="st-test-1", test_mode=True)
        db.commit()

def test_off_then_both_statements(client, admin):
    _post(); day = ST.dt.datetime.now(ST.IST).strftime("%Y-%m-%d")
    assert client.get(f"/admin/journal/profit-and-loss?from={day}&to={day}", headers=admin).status_code == 404
    set_features(client, admin, financeStatements=True)
    p = client.get(f"/admin/journal/profit-and-loss?from={day}&to={day}", headers=admin).json()
    inc = {r["account"]: r["amount"] for r in p["income"]}; cost = {r["account"]: r["amount"] for r in p["costs"]}
    assert inc["revenue_subscription"] >= 10000 and cost["gateway_fees"] >= 300 and p["profit"] == p["totalIncome"] - p["totalCosts"]
    t = client.get(f"/admin/journal/profit-and-loss?from={day}&to={day}&includeTest=true", headers=admin).json()
    assert t["totalIncome"] == p["totalIncome"] + 5000      # test-mode money only when asked
    b = client.get(f"/admin/journal/balance-sheet?asOf={day}", headers=admin).json()
    assert b["balanced"] and b["totalAssets"] == b["totalLiabilities"] + b["profitKept"]
    assert client.get("/admin/journal/profit-and-loss?from=2026-12-10&to=2026-12-01", headers=admin).status_code == 400
    assert client.get("/admin/journal/balance-sheet?asOf=2026-02-31", headers=admin).status_code == 400

def test_csv_is_audited(client, admin):
    set_features(client, admin, financeStatements=True); day = ST.dt.datetime.now(ST.IST).strftime("%Y-%m-%d")
    r = client.get(f"/admin/journal/balance-sheet?asOf={day}&format=csv", headers=admin)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv") and "Total assets" in r.text
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "finance.export", M.Audit.detail == f"balance sheet {day}").count() >= 1

def test_people_cannot_open_them(client, admin, riya):
    set_features(client, admin, financeStatements=True)
    assert client.get("/admin/journal/balance-sheet?asOf=2026-12-01", headers=riya).status_code in (401, 403)

def test_statements_as_pdf(client, admin, monkeypatch):
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "financeStatements", True); monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0)
    for u in ("profit-and-loss?from=2026-12-01&to=2026-12-02", "balance-sheet?asOf=2026-12-02"):
        r = client.get(f"/admin/journal/{u}&format=pdf", headers=admin); assert r.status_code == 200 and r.content.startswith(b"%PDF")
