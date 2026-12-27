"""Sales by time, place, plan, creator size and price step; renewals ahead and plans that ended (features.salesSplit, OFF). Real rows only, small groups folded, no forecast out of nothing."""
import datetime as dt
import pytest
from app import models as M, models_recon as R, sales_report as SR, sales_split as SP
from app.config_resolver import BASE
from app.db import SessionLocal
from app.price_book import OrderLine
from app.routes_subs import SubEvent, SubLifecycle

T = lambda d, h=12: int(dt.datetime.combine(dt.date.fromisoformat(d), dt.time(h), SR.IST).timestamp() * 1000)      # noqa: E731
YEAR = "from=2024-04-01&to=2025-03-31"      # before any other test's rows

@pytest.fixture
def sold(client, admin, monkeypatch):
    monkeypatch.setitem(BASE["features"], "salesSplit", True); made = []
    def put(db, r): db.add(r); db.flush(); made.append((type(r), r.id)); return r
    with SessionLocal() as db:
        plan = put(db, M.Plan(id="pl_split", name="Split plan", prices={"IN": 9900}, period="month")); us = [put(db, M.User(id=f"sp_{i}", handle=f"split{i}", email=f"split{i}@example.com", password_hash="x", name="S", state="TN" if i < 12 else "KL", city=" salem " if i < 11 else "Salem")) for i in range(15)]
        def o(i, u, day, **k): return put(db, M.Order(**{"id": f"sp_o{i}", "user_id": u.id, "kind": "tip", "ref_id": "x", "amount": 1000, "provider": "razorpay", "status": "paid", "test_mode": False, "paid_at": T(day), **k}))
        for i, u in enumerate(us): o(i, u, "2024-05-10", creator_id=us[0].id)
        o("late", us[0], "2024-05-31", paid_at=T("2024-05-31", 23)); o("jun", us[0], "2024-06-01", paid_at=T("2024-06-01", 0)); o("sub", us[1], "2025-01-05", kind="subscription", ref_id="pl_split", amount=9900, status="refunded")
        put(db, R.Refund(order_id="sp_osub", amount=900, status="processed", requested_by="x")); o("test", us[2], "2024-05-10", test_mode=True); o("out", us[2], "2025-04-01")
        for q, p in ((1, 500), (10, 400), (20, 400)): put(db, OrderLine(order_id="sp_o0", code="sp_x", name="Shout", unit_price=p, qty=q, amount=p * q, status="paid"))
        db.commit()
    yield made, plan.id
    with SessionLocal() as db:
        for m, i in reversed(made):
            if r := db.get(m, i): db.delete(r); db.flush()
        db.commit()

def get(client, admin, q, code=200, at="/admin/finance/sales/split"):
    r = client.get(f"{at}?{q}", headers=admin); assert r.status_code == code, (q, r.status_code, r.text[:300]); return r

def test_off_and_rights(client, admin, riya):
    assert BASE["features"]["salesSplit"] is False; get(client, admin, YEAR, 404); get(client, admin, "", 404, "/admin/money/plans/outlook")
    assert client.get(f"/admin/finance/sales/split?{YEAR}", headers=riya).status_code == 403 and client.get("/admin/money/plans/outlook", headers=riya).status_code == 403

def test_time_and_totals(client, admin, sold):
    r = get(client, admin, f"by=kind&each=month&{YEAR}").json(); assert [(x["time"], x["orders"], x["collected"], x["refunded"]) for x in r["rows"]] == [("Jan 2025", 1, 9900, 900), ("Jun 2024", 1, 1000, 0), ("May 2024", 16, 16000, 0)]      # India's midnight parts May from June
    assert client.get(f"/admin/finance/sales/split?by=kind&each=day&{YEAR}", headers=admin).status_code == 422      # a year day by day is too long
    for each, n in (("day", "days"), ("week", "weeks")):
        got = get(client, admin, f"by=kind&each={each}&from=2024-05-01&to=2024-07-15").json(); assert got["rows"] and got["total"] == get(client, admin, "by=kind&each=month&from=2024-05-01&to=2024-07-15").json()["total"], n
        assert all(x["from"][:4] == "2024" and (each == "day" or __import__("datetime").date.fromisoformat(x["from"]).weekday() == 0) for x in got["rows"])
    for each, names in (("quarter", ["Jan to Mar 2025", "Apr to Jun 2024"]), ("year", ["2025", "2024"]), ("gstyear", ["Apr 2024 to Mar 2025"] * 2)):
        d = get(client, admin, f"by=kind&each={each}&{YEAR}").json(); assert [x["time"] for x in d["rows"]] == names and d["total"] == r["total"] == {"orders": 18, "collected": 26900, "refunded": 900, "kept": 0}
    assert get(client, admin, f"by=kind&includeTest=true&{YEAR}").json()["total"]["orders"] == 19 and get(client, admin, f"by=kind&kind=subscription&{YEAR}").json()["total"]["orders"] == 1
    get(client, admin, "by=kind&from=2025-01-02&to=2025-01-01", 422); get(client, admin, "by=kind&from=2020-01-01&to=2025-01-01", 422)

def test_places_are_folded(client, admin, sold, monkeypatch):
    may = lambda by: {x["name"]: x["orders"] for x in get(client, admin, f"by={by}&each=month&from=2024-05-01&to=2024-05-31").json()["rows"]}      # noqa: E731
    assert may("state") == {"Other": 16} and may("city") == {"Salem": 16}; monkeypatch.setattr(SR, "FEW", 2); assert may("state") == {"TN": 13, "KL": 3} and sum(may("zone").values()) == 16
    for by in ("state", "zone", "city", "kind"): assert get(client, admin, f"by={by}&{YEAR}").json()["total"] == get(client, admin, f"by=kind&{YEAR}").json()["total"], by

def test_plan_size_and_step(client, admin, sold):
    assert [(x["name"], x["collected"]) for x in get(client, admin, f"by=plan&{YEAR}").json()["rows"]] == [("Split plan", 9900)] and get(client, admin, f"by=slab&{YEAR}").json()["total"]["orders"] == 15
    assert [(x["price"], x["pieces"], x["least"], x["most"], x["listed"]) for x in get(client, admin, f"by=step&{YEAR}").json()["rows"]] == [(500, 1, 1, 1, 500), (400, 30, 10, 20, 12000)]
    for by in SP.BY:
        for f in ("csv", "xlsx", "pdf"): assert len(get(client, admin, f"by={by}&{YEAR}&format={f}").content) > 60

def test_renewals_ahead_and_plans_that_ended(client, admin, sold):
    made, pid = sold; now = T("2024-08-15")
    with SessionLocal() as db:
        none = SP.outlook(db, 3, False, now); assert none["endedBps"] is None and none["ahead"] == [] and "no likely number" in none["note"]
        def sub(i, day, **k): s = M.Subscription(id=f"sp_s{i}", user_id=f"sp_{i}", plan_id=pid, order_id="sp_osub", renews_at=T(day), **k); db.add(s); db.flush(); made.append((M.Subscription, s.id)); return s
        a = sub(3, "2024-09-10"); sub(4, "2024-09-12", price=5000); stop = sub(5, "2024-09-20"); trial = sub(6, "2024-09-21"); trial.order_id = "trial:pl_split"; sub(7, "2024-12-20"); sub(8, "2024-09-22").order_id = "sp_otest"; db.add(SubLifecycle(sub_id=stop.id, cancel_at_period_end=True))
        for k, d in (("renewed", "2024-08-02"), ("renewed", "2024-08-03"), ("renewed", "2024-07-03"), ("expired", "2024-07-09"), ("trial_ended", "2024-07-09"), ("expired", "2024-05-09")): e = SubEvent(sub_id=a.id, kind=k, at=T(d)); db.add(e); db.flush(); made.append((SubEvent, e.id))
        db.flush(); d = SP.outlook(db, 3, False, now); db.commit()
    x, = d["ahead"]; assert (x["time"], x["due"], x["stopping"], x["trials"], x["money"], x["likely"], x["likelyMoney"]) == ("Sep 2024", 2, 1, 1, 14900, 2, 11175)
    assert [(b["time"], b["renewed"], b["ended"], b["endedBps"], b["trialsEnded"]) for b in d["behind"]] == [("Aug 2024", 2, 0, 0, 0), ("Jul 2024", 1, 1, 5000, 1), ("Jun 2024", 0, 0, None, 0)] and d["endedBps"] == 2500
    for f in ("json", "csv", "xlsx", "pdf"): get(client, admin, f"months=3&format={f}", at="/admin/money/plans/outlook")
