"""L1417: a creator's April–March earnings summary, behind creatorTaxDocs (OFF). It sums the creator's own ledger; it is not a tax certificate."""
import datetime as dt

import pytest

from app import ledger as L
from app.activity import IST
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal

pytestmark = pytest.mark.usefixtures("dated")


def at(y, m, d=10): return int(dt.datetime(y, m, d, 12, tzinfo=IST).timestamp() * 1000)


@pytest.fixture
def on(monkeypatch):
    for k in ("money", "creatorTaxDocs"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()


def test_off_by_default(client, riya):
    assert BASE["features"]["creatorTaxDocs"] is False
    assert client.get("/me/earnings/tax-summary?fy=2025-26", headers=riya).status_code == 404


def test_a_year_runs_april_to_march_and_adds_up(client, riya, on):
    uid = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db:
        for when, gross, com, tax in ((at(2025, 4), 10000, 1000, 180), (at(2026, 3), 5000, 500, 90), (at(2025, 3), 99999, 0, 0), (at(2026, 4), 77777, 0, 0)):
            db.add(L.LedgerEntry(account="creator", creator_id=uid, kind="tip", gross=gross, commission=com, tax=tax, net=gross - com - tax, status="available", at=when, idem=f"taxsum:{when}"))
        db.add(L.LedgerEntry(account="creator", creator_id=uid, kind="payout", gross=0, net=-3000, status="paid", at=at(2025, 9), idem="taxsum:payout"))
        db.commit()
    s = client.get("/me/earnings/tax-summary?fy=2025-26", headers=riya).json()
    assert [m["month"] for m in s["months"]][0] == "2025-04" and s["months"][-1]["month"] == "2026-03" and len(s["months"]) == 12
    t = s["totals"]
    assert (t["gross"], t["commission"], t["tax"], t["earned"], t["paidOut"]) == (15000, 1500, 270, 13230, 3000)      # March 2025 and April 2026 are other years
    assert "not a tax certificate" in s["note"]


def test_a_bad_year_and_csv(client, riya, on):
    assert client.get("/me/earnings/tax-summary?fy=2025", headers=riya).status_code == 400
    assert client.get("/me/earnings/tax-summary?fy=2025-27", headers=riya).status_code == 400
    r = client.get("/me/earnings/tax-summary?fy=2025-26&format=csv", headers=riya)
    lines = r.text.splitlines()
    assert r.status_code == 200 and lines[0].startswith("month,") and len(lines) == 15
    assert lines[13].startswith("total 2025-26,") and "not a tax certificate" in lines[14]
