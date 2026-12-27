"""Creators' income, the engine and the desk (income.py, routes_income.py). What counts as a view is view_quality's (a stand-in here)."""
import sys, types
import pytest
from app import income as I, ledger as L, models as M
from app.activity import today
from app.db import SessionLocal
from app.journal import JournalEntry, JournalLine
from sqlalchemy import func, select
from tests.conftest import login
from tests.test_earn import adult, approve, on
pytestmark = pytest.mark.usefixtures("dated")
UID = "usr_riya"; OLD = "2026-01"

@pytest.fixture()
def db(): s = SessionLocal(); yield s; s.rollback(); s.close()

@pytest.fixture()
def desk(client, admin, riya):
    """Switches on, limits and a budget typed and agreed, and a second person from finance."""
    on(client, admin); adult(UID); approve(client, admin, riya, UID, "tips")
    c = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base", {})
    assert client.put("/admin/config/base", json={**c, "features": {**c.get("features", {}), "watchEvents": True, "qualifiedViews": True, "viewIncome": True, "adShare": True, "incomePage": True}}, headers=admin).status_code == 200
    s = SessionLocal(); u = s.get(M.User, "u4"); u.role = "finance_admin"; s.commit(); s.close(); two = login(client, "u4@demo.vibeloop.app")
    def yes(path, body, method="post"):
        r = getattr(client, method)(path, json=body, headers=admin); assert r.status_code == 202, r.text
        rid = r.json()["request"]["id"]; assert client.post(f"/admin/approvals/requests/{rid}/approve", json={}, headers=admin).status_code == 403      # never one's own
        r = client.post(f"/admin/approvals/requests/{rid}/approve", json={}, headers=two); return r.json()
    assert yes("/admin/income/rules", {"dayMax": 100_000, "monthMax": 200_000, "first": "ads", "pay": "views", "reason": "first limits"}, "put")["status"] == "executed"
    assert yes("/admin/income/budgets", {"name": "views", "source": "views", "title": "Views", "total": 150_000, "reason": "first budget"}, "put")["status"] == "executed"
    s = SessionLocal(); s.merge(M.KV(ns="income_yes", key=f"{UID}:views", value={"on": True, "at": 1})); s.add(I.IncomeRate(id="r1", source="views", amount=2000, starts_at=1, by="t", approved_by="t")); s.commit(); s.close()
    return yes

def ms(day): return I._day_ms(day) + 12 * 3_600_000
def row(event, day=f"{OLD}-05", units=1, **k): return {"event": event, "creator": UID, "kind": "video", "ref": k.pop("ref", "p1"), "at": ms(day), "units": units, **k}
def add(db, *rows): r = I.count(db, "views", list(rows)); db.commit(); return r


def test_one_event_earns_once_and_the_part_that_fits(desk, db):
    a = add(db, row("e1"), row("e1"), row("e2", units=10)); assert [x["milli"] for x in a] == [2000, 2000, 20_000] and [x["twice"] for x in a] == [False, True, False]
    assert add(db, row("e1"))[0]["twice"] is True
    b = add(db, row("big", units=100_000))[0]; assert b["milli"] == 100_000_000 - 22_000 and b["state"] == "est"      # the day's limit is 1,000 rupees
    assert db.scalar(select(I.IncomeEvent.units).where(I.IncomeEvent.why == "day limit")) == 50_011
    add(db, row("next", day=f"{OLD}-06", units=100_000)); assert I.budget(db, "views")["spent"] == 150_000_000      # the budget, to the last milli
    assert add(db, row("late", day=f"{OLD}-07"))[0] == {"key": I.key_of("late"), "state": "out", "milli": 0, "why": "budget", "twice": False}

def test_nothing_without_an_amount_a_yes_or_the_switch(client, admin, desk, db):
    r = db.get(I.IncomeRate, "r1"); r.ends_at = 2; db.commit(); assert add(db, row("n1"))[0]["state"] == "no" and not db.scalar(select(func.count()).select_from(I.IncomeEvent))
    db.add(I.IncomeRate(source="views", who="person", who_id=UID, amount=500, starts_at=1, by="t", approved_by="t")); db.commit(); assert add(db, row("n2"))[0]["milli"] == 500
    assert add(db, row("n3", kind="watch"))[0]["why"].startswith("We pay by views")
    db.merge(M.KV(ns="income_yes", key=f"{UID}:views", value={"on": False, "at": 5})); db.commit(); assert add(db, row("n4"))[0]["state"] == "no"

def test_the_closest_amount_and_its_own_time(desk, db):
    R = lambda **k: I.IncomeRate(by="t", approved_by="t", source="views", **{"who": "everyone", "who_id": "", "kind": "any", "category": "", "campaign": "", "starts_at": 1, "amount": 1, **k})  # noqa: E731
    rs = sorted([R(amount=1), R(amount=2, kind="video"), R(amount=3, who="place", who_id="KL"), R(amount=4, who="person", who_id=UID, category="Music"), R(amount=5, starts_at=9)], key=lambda r: -r.starts_at); me = {"person": UID, "place": "kl"}
    assert I.pick(rs, me, "short", "music").amount == 4 and I.pick(rs, me, "short").amount == 3 and I.pick(rs, {}, "long").amount == 2 and I.pick(rs, {}, "post").amount == 5
    g = [R(amount=7, who="group", who_id="gold"), R(amount=8, who="level", who_id="top")]; assert I.pick(g, {"in": lambda x: {"gold"} & set(x), "level": "top"}, "video").amount == 7 and I.pick(g, {"in": lambda x: set(), "level": "top"}, "video").amount == 8

def test_staff_change_a_day_and_content_goes_and_comes_back(desk, db):
    add(db, row("d", units=50)); spent = lambda: I.budget(db, "views")["spent"]; assert spent() == 100_000  # noqa: E731
    add(db, row("d", units=20, rev=1)); assert spent() == 40_000 and [r.state for r in db.scalars(select(I.IncomeEvent).order_by(I.IncomeEvent.id))] == ["out", "est"]
    assert I.take_back(db, "p1", "removed") == 1 and I.take_back(db, "p1", "removed") == 0; db.commit(); assert spent() == 0
    assert I.restore(db, "p1") == 1; db.commit(); assert spent() == 40_000

def test_a_month_is_booked_once_by_two_people(client, admin, desk, db):
    add(db, row("m1", units=1001), row("m2", units=1, ref="p2")); db.execute(I.update(I.IncomeEvent).where(I.IncomeEvent.ref == "p2").values(milli=999)); db.commit()
    assert client.post("/admin/income/month/approve", json={"month": OLD, "total": 2002, "reason": "january"}, headers=admin).status_code == 409      # not closed
    assert client.post("/admin/income/month/close", json={"month": today()[:7]}, headers=admin).status_code == 409
    assert client.post("/admin/income/month/close", json={"month": OLD}, headers=admin).status_code == 200
    m = client.get(f"/admin/income/month?month={OLD}", headers=admin).json(); assert m["total"] == 2002 and m["closed"]      # 2,002,999 milli: cut down once
    assert client.post("/admin/income/month/approve", json={"month": OLD, "total": 2003, "reason": "january"}, headers=admin).status_code == 409
    assert desk("/admin/income/month/approve", {"month": OLD, "total": 2002, "reason": "january"})["status"] == "executed"
    db.expire_all(); e = db.scalars(select(L.LedgerEntry).where(L.LedgerEntry.kind == "views")).one(); assert (e.creator_id, e.net, e.gross) == (UID, 2002, 2002)
    assert db.scalar(select(func.sum(JournalLine.amount)).join(JournalEntry, JournalEntry.id == JournalLine.entry_id).where(JournalEntry.kind == "reward", JournalLine.account == "creator_payable")) == -2002
    assert client.get(f"/admin/income/month?month={OLD}", headers=admin).json()["total"] == 0
    r = client.get(f"/admin/income/reports?from={OLD}-01&to={OLD}-31", headers=admin).json(); assert r["same"]["ok"] and r["items"][0]["booked"] == 2002
    assert I.take_back(db, "p1", "removed") == 1 and I.take_back(db, "p1", "removed") == 0; db.commit()      # a minus in this month, the booked row stays
    back = db.scalars(select(I.IncomeEvent).where(I.IncomeEvent.milli < 0)).one(); assert back.milli == -2_002_000 and back.month == today()[:7] and db.scalar(select(func.sum(L.LedgerEntry.net)).where(L.LedgerEntry.kind == "views")) == 2002

def test_changes_need_a_reason_a_second_person_and_never_ones_own(client, admin, desk, db):
    assert client.post("/admin/income/adjust", json={"person": UID, "amount": 500, "reason": "   "}, headers=admin).status_code == 400
    assert client.post("/admin/income/rates", json={"source": "views", "amount": 100, "from": M.now_ms() - 86_400_000, "reason": "too early"}, headers=admin).status_code == 400
    assert desk("/admin/income/adjust", {"person": UID, "amount": 500, "reason": "missed views"})["status"] == "executed"
    r = desk("/admin/income/rates", {"source": "views", "amount": 3000, "to": M.now_ms() + 9 * 86_400_000, "reason": "festival week"}); assert r["status"] == "executed", r
    db.expire_all(); new = db.scalars(select(I.IncomeRate).where(I.IncomeRate.amount == 3000)).one(); assert new.version == 2 and new.supersedes == "r1" and new.starts_at > M.now_ms() and db.get(I.IncomeRate, "r1").ends_at is None      # the next day in India; the ordinary one stays

def test_an_amount_for_a_state_a_plan_or_a_level_must_fit_somebody(client, admin, desk, db):
    c = client.get("/admin/income/rates", headers=admin).json()["choices"]; assert {"id": "TN", "name": "Tamil Nadu"} in c["place"] and len(c["place"]) >= 36 and c["plan"]
    for who, x in (("place", "Tamilnad"), ("plan", "gold card"), ("level", "nobody")):
        r = client.post("/admin/income/rates", json={"source": "views", "who": who, "whoId": x, "amount": 2100, "reason": "a word nobody has"}, headers=admin); assert r.status_code == 422 and "Choose it from the list" in r.text, r.text
    assert desk("/admin/income/rates", {"source": "views", "who": "place", "whoId": "tamil nadu", "amount": 2100, "reason": "state week"})["status"] == "executed"
    assert desk("/admin/income/rates", {"source": "views", "who": "plan", "whoId": c["plan"][0]["id"], "amount": 2200, "reason": "plan week"})["status"] == "executed"
    db.expire_all(); assert db.scalars(select(I.IncomeRate.who_id).where(I.IncomeRate.amount == 2100)).all() == ["TN"]

def test_the_persons_page_adds_up(client, riya, desk, db):
    add(db, row("v1", day=today(), units=700)); I.left_out(db, "views", UID, "p1", M.now_ms(), "staff", 3); db.commit()
    p = client.get("/me/income", headers=riya).json(); v = next(s for s in p["sources"] if s["key"] == "views"); assert v["estimated"] == 1400 and v["mine"] is True and p["total"]["estimated"] == sum(s["estimated"] for s in p["sources"])
    assert p["views"]["counted"] == 700 and p["views"]["leftOut"][0] | {"words": ""} == {"why": "staff", "count": 3, "words": ""} and p["views"]["perThousand"] == 2000 and sum(b["net"] for b in p["bars"]) == sum(p["total"].values())
    i = client.get("/me/income/views", headers=riya).json()["items"]; assert len(i) == 1 and i[0]["net"] == 1400 and i[0]["state"] == "estimated"
    assert client.get("/me/income/calculator?views=100000", headers=riya).json()["amount"] == 200_000 and client.get("/me/income/rules", headers=riya).json()["rates"][0]["perThousand"] == 2000
    assert "14.00" in client.get("/me/income/report.csv", headers=riya).text
    assert client.put("/me/income/sources/views", json={"on": False}, headers=riya).json() == {"key": "views", "mine": False}

def test_the_daily_count_waits_for_closed_days_and_ads_take_their_views(desk, db, monkeypatch):
    y = I.dt.date.fromisoformat(today()) - I.dt.timedelta(days=1); y = y.isoformat(); end = [""]
    fake = types.SimpleNamespace(qualified=lambda d, c, day: ([{"event": f"viewday:p1:{day}", "creator": UID, "ref": "p1", "kind": "short", "units": 10, "at": ms(day), "rev": 0}], [(UID, "p1", "robot", 4)]), changed=lambda d, a: [], closed_to=lambda d: end[0], totals=lambda *a: {"counted": 10, "watchSec": 90})
    monkeypatch.setitem(sys.modules, "app.view_quality", fake); import app; monkeypatch.setattr(app, "view_quality", fake, raising=False)
    assert I.due(db) == 0; end[0] = today()
    db.add(I.IncomeEvent(key="a", creator_id=UID, source="ads", ref="p1", day=y, state="out", why="ad", month=y[:7])); db.commit()
    want = "est" if y[:7] == today()[:7] else "waiting"      # on the 1st, yesterday's month is over and closed in the same round
    assert I.due(db) == 1 and I.due(db) == 0; e = db.scalars(select(I.IncomeEvent).where(I.IncomeEvent.state == want)).one(); assert e.units == 9 and e.milli == 18_000
    assert I.activity(db, UID, y, y) == {"views": 10, "watch": 1}

def test_the_seven_rights_are_separate(client, admin, desk, db):
    u = db.get(M.User, "u4"); u.role = "payout_approver"; db.commit(); h = login(client, "u4@demo.vibeloop.app")
    for p in ("rules", "budgets", "rates", f"people/{UID}", "events", f"month?month={OLD}", f"reports?from={OLD}-01&to={OLD}-02"): assert client.get("/admin/income/" + p, headers=h).status_code == 403, p


def test_a_long_rate_id_is_not_found_not_a_crash(client, admin, desk, db):
    r = client.post("/admin/income/rates/" + "x" * 60 + "/end", headers=admin, json={"reason": "ZAP long id check"})
    assert r.status_code in (404, 422), r.status_code
