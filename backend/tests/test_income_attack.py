"""Income by views, attacked (owner, 16 Dec, REST_23 section V): the same view twice, two at once, a new rate in the middle of a month, content removed after counting,
one event with two sources, a budget that runs out while many are counted, staff approving their own change, a change by hand without a reason. Against .coord/INCOME_API.md."""
import threading
import pytest
from sqlalchemy import delete, insert, select, update
from app import ledger as L, models as M
from app.db import SessionLocal, engine
from app.kvutil import kv_put
from tests.test_admin_roles import as_role

pytestmark = pytest.mark.usefixtures("dated")
income = pytest.importorskip("app.income")
CREATOR, DAY, IST = "usr_riya", 86_400_000, 19_800_000


# ---- what the tests stand on. Everything that depends on the shape of income.py is in this part only.
def second(client, r, role="super_admin"):
    """Another person says yes; their answer."""
    d = r.json(); rid = d.get("id") or d["request"]["id"]; return client.post(f"/admin/approvals/requests/{rid}/approve", headers=as_role(client, role), json={"note": "checked"})
def rate(amount, source="views", kind="any", starts=0, ends=None, version=1, who="everyone", who_id=""):
    """An amount that already had its second yes. (That nobody gets one alone: test_nobody_says_yes_to_their_own.)"""
    rid = M.nid("inr")
    with SessionLocal() as db: db.add(income.IncomeRate(id=rid, source=source, who=who, who_id=who_id, kind=kind, amount=amount, starts_at=starts, ends_at=ends, version=version, note="test", by="a", approved_by="b")); db.commit()
    return rid
def budget(total, name="views", source="views"):
    with SessionLocal() as db: old = income.budget(db, name); kv_put(db, "incomecap", f"budget:{name}", {"spent": old.get("spent", 0), "title": name, "source": source, "total": total, "from": None, "to": None}); db.commit()
def rules(**k):
    with SessionLocal() as db: kv_put(db, "income", "rules", {"dayMax": 10**9, "monthMax": 10**9, "first": "ads", "pay": "views", **k}); db.commit()

@pytest.fixture()
def earning(client, riya, monkeypatch):
    """Riya may earn by views: switches, an approved Earn application, the own yes, a large budget, large limits. No amount yet."""
    from app import monetize_eligibility, routes_earn
    from app.config_resolver import BASE
    for k in ("money", "earn", "incomePage", "watchEvents", "qualifiedViews", "viewIncome", "adShare", "ads"): monkeypatch.setitem(BASE["features"], k, True)
    monkeypatch.setattr(monetize_eligibility, "eligible", lambda db, u: True); monkeypatch.setattr(routes_earn, "can_earn", lambda db, u, k: True)
    with SessionLocal() as db:
        for t in (income.IncomeEvent, income.IncomeRate): db.execute(delete(t))
        db.execute(delete(M.KV).where(M.KV.ns.in_(("incomecap", "income", "income_yes"))))
        for k in ("views", "ads"): kv_put(db, "income_yes", f"{CREATOR}:{k}", {"on": True, "at": 0})
        db.commit()
    budget(10**9); budget(10**9, "ads", "ads"); rules()


# ---- helpers on the names the file promises
def india(at): return income.today(at)
def view(who, at=None, post="pst_a", **k): at = at or M.now_ms(); return {"event": f"view:{post}:{who}:{india(at)}", "creator": CREATOR, "kind": "video", "ref": post, "at": at, **k}
def count(*rows, source="views"):
    with SessionLocal() as db: out = income.count(db, source, list(rows)); db.commit(); return out
def events(**by):
    t = income.IncomeEvent.__table__
    with SessionLocal() as db: return [dict(r) for r in db.execute(select(t).where(*[t.c[k] == v for k, v in by.items()]).order_by(t.c.id)).mappings()]
def milli(*states): return sum(e["milli"] for e in events() if e["state"] in (states or ("est", "held", "waiting", "booked")))      # out keeps its amount written, and counts for nothing
def last_month():
    """A moment in the middle of the last month in India, and its name."""
    import datetime as dt
    first = dt.datetime.fromtimestamp((M.now_ms() + IST) / 1000, dt.timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    mid = (first - dt.timedelta(days=1)).replace(day=15, hour=6); return int(mid.timestamp() * 1000) - IST, mid.strftime("%Y-%m")
def close(month):
    with SessionLocal() as db: out = income.close_month(db, month); db.commit(); return out
def together(jobs):
    if engine.dialect.name != "postgresql": pytest.skip("two at once needs Postgres")
    gate, out = threading.Barrier(len(jobs)), []
    def go(j):
        gate.wait(10)
        try: out.append(j())
        except Exception as x: out.append(x)
    ts = [threading.Thread(target=go, args=(j,)) for j in jobs]; [t.start() for t in ts]; [t.join(40) for t in ts]
    assert len(out) == len(jobs) and not [x for x in out if isinstance(x, Exception)], out
    return out


# ---- 1. the same view
def test_the_same_view_again_earns_once(earning):
    rate(20_00); now = M.now_ms(); a = count(view("u1", now))[0]; b = count(view("u1", now))[0]
    assert a["milli"] == 2000 and not a.get("twice") and b["twice"] and b["key"] == a["key"] and milli() == 2000 and len(events()) == 1

def test_the_same_view_twice_in_one_call(earning):
    rate(20_00); now = M.now_ms(); out = count(view("u1", now), view("u1", now), view("u2", now))
    assert len(out) == 3 and milli() == 4000 and len(events()) == 2

def test_a_repeat_with_other_numbers_changes_nothing(earning):
    rate(20_00); now = M.now_ms(); count(view("u1", now)); count({**view("u1", now), "units": 5000, "creator": "usr_dev", "ref": "pst_b"})
    e, = events(); assert (e["units"], e["creator_id"], e["ref"], e["milli"]) == (1, CREATOR, "pst_a", 2000)

def test_the_same_view_from_many_at_once(earning):
    rate(20_00); now = M.now_ms(); out = together([lambda: count(view("u1", now))[0] for _ in range(8)])
    assert len(events()) == 1 and milli() == 2000 and sum(not r.get("twice") for r in out) == 1

def test_lists_that_cross_do_not_lock_each_other(earning):
    rate(20_00); now = M.now_ms(); rows = [view(f"u{i}", now) for i in range(30)]
    together([lambda r=r: count(*r) for r in (rows, rows[::-1], rows[10:], rows[:20][::-1])]); assert len(events()) == 30 and milli() == 60_000

def test_a_view_that_was_left_out_does_not_come_back_by_the_side_door(earning, client, admin):
    """Refused for the budget, then sent again once there is money: the same event, the same answer."""
    rate(20_00); budget(1); now = M.now_ms(); assert count(view("u1", now))[0]["state"] == "out"
    budget(10**9); assert count(view("u1", now))[0]["state"] == "out" and milli() == 0


# ---- 2. one event, two sources
def test_one_event_earns_under_one_source(earning, client, riya):
    client.put("/me/income/sources/ads", headers=riya, json={"on": True}); rate(20_00); rate(90_00, source="ads"); now = M.now_ms()
    a = count(view("u1", now))[0]; b = count(view("u1", now, base=10), source="ads")[0]; e, = events()
    assert b.get("twice") and b["key"] == a["key"] and e["source"] == "views" and milli() == 2000

def test_two_sources_at_the_same_moment(earning, client, riya):
    client.put("/me/income/sources/ads", headers=riya, json={"on": True}); rate(20_00); rate(20_00, source="ads"); now = M.now_ms()
    together([lambda s=s: count(view("u1", now, base=10), source=s) for s in ("views", "ads") * 4]); assert len(events()) == 1 and milli() == 2000


# ---- 3. rates
def test_no_rate_is_no_money(earning):
    out = count(view("u1"))[0]; assert out["milli"] == 0 and milli() == 0

def test_a_new_rate_in_the_middle_of_a_month(earning):
    """Each view has the rate of its own moment, also when it is counted late; a counted row never moves."""
    mid, month = last_month(); old = rate(20_00, starts=mid - 10 * DAY); count(view("u1", mid - DAY)); new = rate(50_00, starts=mid, version=2)
    count(view("u2", mid - DAY), view("u3", mid), view("u4", mid + DAY)); got = {e["rate_id"]: 0 for e in events()}
    for e in events(): got[e["rate_id"]] += e["milli"]
    assert got == {old: 4000, new: 10_000}
    close(month); assert milli() == 14_000

def test_a_rate_for_the_future_earns_nothing_today(earning):
    rate(20_00, starts=M.now_ms() + DAY); assert count(view("u1"))[0]["milli"] == 0

def test_an_ended_rate_is_over(earning):
    now = M.now_ms(); rate(20_00, starts=now - 9 * DAY, ends=now - 5 * DAY); assert count(view("u1", now))[0]["milli"] == 0 and count(view("u1", now - 6 * DAY))[0]["milli"] == 2000

def test_a_rate_cannot_start_in_the_past(earning, client, admin):
    """Else views that were counted at one rate would stand beside late ones at another, for the same day."""
    r = client.post("/admin/income/rates", headers=admin, json={"source": "views", "amount": 99_00, "from": M.now_ms() - 20 * DAY, "reason": "more for old views"})
    assert r.status_code in (400, 422), r.text


# ---- 4. budget and limits
def test_many_at_once_never_go_over_the_budget(earning, client, admin):
    """The budget is for 10 views of 2 paise; 40 come at the same moment."""
    rate(20_00); budget(20); now = M.now_ms()
    together([lambda n=n: count(*[view(f"u{n}_{i}", now) for i in range(5)]) for n in range(8)])
    assert milli("est", "held") == 20_000 and len(events()) == 40 and all(e["milli"] == 0 for e in events(state="out"))

def test_one_call_stops_at_the_budget(earning, client, admin):
    rate(20_00); budget(5); out = count(*[view(f"u{i}") for i in range(4)])
    assert [r["state"] == "out" for r in out] == [False, False, True, True] and milli() == 4000 and all(r["why"] for r in out[2:])

@pytest.mark.parametrize("limit", ["dayMax", "monthMax"])
def test_the_limit_of_one_person(earning, client, admin, limit):
    rate(20_00); rules(**{"dayMax": 10**9, "monthMax": 10**9, limit: 6}); now = M.now_ms()
    for i in range(6): count(view(f"u{i}", now))
    assert milli() == 6000


def whole_day(n, rev=1, post="pst_a", kind="short", at=None):
    """vibeloop7's row: all counted views of one post in one day."""
    return {**view("x", at, post=post), "event": f"viewday:{post}:{india(at or M.now_ms())}", "rev": rev, "kind": kind, "units": n}

def test_a_big_day_earns_up_to_the_limit_and_not_nothing(earning, client, admin):
    rate(20_00); rules(dayMax=10, monthMax=10**9); count(whole_day(100)); assert milli() == 10_000
    count(whole_day(5, post="pst_b")); assert milli() == 10_000

def test_views_and_minutes_of_the_same_viewing_are_not_both_paid(earning):
    rate(20_00, kind="short"); rate(20_00, kind="watch"); now = M.now_ms(); count(whole_day(10, at=now), {**whole_day(10, at=now, kind="watch"), "event": f"watchday:pst_a:{india(now)}"}); assert milli() == 20_000

def test_a_day_that_staff_put_back_is_paid_once(earning):
    rate(20_00); now = M.now_ms(); count(whole_day(10, 1, at=now)); count(whole_day(8, 3, at=now)); assert milli() == 16_000
    count(whole_day(10, 1, at=now)); assert milli() == 16_000      # an old answer that comes late


def test_back_and_again_in_one_transaction_leaves_the_budget_right(earning):
    """Recount a day, take it back and put it back without a commit between: the budget holds exactly what is earned."""
    rate(20_00); now = M.now_ms(); spent = lambda db: income.budget(db, "views").get("spent", 0)      # noqa: E731
    with SessionLocal() as db:
        income.count(db, "views", [whole_day(10, 1, at=now)]); income.count(db, "views", [whole_day(6, 2, at=now)]); income.count(db, "views", [whole_day(9, 3, at=now)]); db.commit()
    with SessionLocal() as db: assert milli() == 18_000 and spent(db) == 18_000
    with SessionLocal() as db: income.take_back(db, "pst_a", "removed"); income.restore(db, "pst_a"); income.take_back(db, "pst_a", "removed"); income.restore(db, "pst_a"); db.commit()
    with SessionLocal() as db: assert milli() == 18_000 and spent(db) == 18_000

def test_a_temporary_amount_does_not_end_the_ordinary_one(earning, client, admin):
    """A festival week: after it the ordinary amount goes on."""
    was = rate(20_00); now = M.now_ms(); r = client.post("/admin/income/rates", headers=admin, json={"source": "views", "amount": 50_00, "from": now + 3 * DAY, "to": now + 9 * DAY, "reason": "festival week"})
    assert second(client, r).status_code == 200
    with SessionLocal() as db: u = db.get(M.User, CREATOR); at = lambda d: income.rate_at(db, u, "views", "short", now + d * DAY).amount; assert [at(1), at(6), at(20)] == [20_00, 50_00, 20_00] and db.get(income.IncomeRate, was).ends_at is None      # noqa: E731

def test_an_ad_that_earned_nothing_does_not_eat_the_view(earning):
    """The budget for ads is used up: the view still earns as a view."""
    rate(20_00); rate(50_00, source="ads"); budget(1, "ads", "ads"); now = M.now_ms(); ad = {"event": "ad:1", "creator": CREATOR, "kind": "video", "ref": "pst_a", "at": now, "base": 100_000, "also": ["view:x"]}
    assert count(ad, source="ads")[0]["state"] in ("out", "no")
    with SessionLocal() as db: rows, left = income._without_ads(db, [whole_day(10, at=now)], india(now))
    assert rows[0]["units"] == 10 and not left

def test_a_day_is_counted_only_when_it_is_closed(earning, monkeypatch):
    """vibeloop7 closes a day page by page. What is closed later, a live that ended after midnight too, must still earn."""
    from app import view_quality as C
    from app.models_views import ViewDay as D
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "qualifiedViews", True); rate(20_00); y = india(M.now_ms() - DAY)
    def day(i, kind="video"): return D(item_id=i, day=y, kind=kind, author_id=CREATOR, seen=10, ok=10, ok_ms=0, held=0, held_ms=0, out={}, state="closed", why=[], rules=1, rev=1, by="", note="", at=M.now_ms(), changed_at=M.now_ms())
    with SessionLocal() as db: db.execute(delete(D)); db.add(day("pst_a")); kv_put(db, C.NS, "mark", {"day": y, "id": "pst_a"}); db.commit(); income.due(db); db.commit()
    with SessionLocal() as db: db.add(day("pst_b")); db.add(day("lv_late", "live")); kv_put(db, C.NS, "mark", {"day": india(M.now_ms()), "id": ""}); db.commit(); income.due(db); db.commit()
    assert milli() == 60_000


# ---- 5. removed, held, closed
def test_removed_before_the_month_is_closed(earning):
    mid, month = last_month(); rate(20_00); count(view("u1", mid), view("u2", mid, post="pst_b"))
    with SessionLocal() as db: income.take_back(db, "pst_a", "removed"); db.commit()
    close(month); assert milli("est", "held", "waiting") == 2000

def test_held_money_is_not_closed_into_the_month(earning):
    mid, month = last_month(); rate(20_00); count(view("u1", mid, hold="Too many at once"), view("u2", mid)); close(month)
    assert milli("waiting") == 2000 and milli("held") == 2000

def test_closing_twice_and_closing_together(earning):
    mid, month = last_month(); rate(20_00); count(*[view(f"u{i}", mid) for i in range(5)]); close(month); close(month); assert milli("waiting") == milli() == 10_000
    together([lambda: close(month) for _ in range(4)]); assert milli("waiting") == milli() == 10_000

def test_the_running_month_is_not_closed(earning):
    rate(20_00); count(view("u1")); _, month = last_month(); now = __import__("datetime").datetime.fromtimestamp((M.now_ms() + IST) / 1000, __import__("datetime").timezone.utc).strftime("%Y-%m"); assert now != month
    try: close(now)
    except Exception: pass      # refusing is right too
    assert milli("est") == 2000 and not milli("waiting")

def test_late_views_do_not_open_a_closed_month(earning):
    mid, month = last_month(); rate(20_00); count(view("u1", mid)); close(month); count(view("u2", mid)); late, = [e for e in events() if e["state"] == "est"]
    assert late["month"] != month and late["day"] == events(state="waiting")[0]["day"] and milli("waiting") == 2000

def booked(client, admin, month):
    total = sum(e["milli"] for e in events(state="waiting")) // 1000
    return client.post("/admin/income/month/approve", headers=admin, json={"month": month, "total": total, "reason": "checked the month"})

def test_removed_after_the_month_is_booked(earning, client, admin):
    """Nothing in the books is changed; a row with a minus comes in the running month."""
    mid, month = last_month(); rate(20_00); count(*[view(f"u{i}", mid) for i in range(10)]); close(month); assert second(client, booked(client, admin, month)).status_code == 200
    before = events(month=month); lines = ledger(); assert sum(lines) == 20
    for _ in range(2):
        with SessionLocal() as db: income.take_back(db, "pst_a", "removed"); db.commit()
    assert events(month=month) == before and milli() == 0 and ledger()[:len(lines)] == lines      # taken back once, also when asked twice

def ledger():
    with SessionLocal() as db: return [x.net for x in db.scalars(select(L.LedgerEntry).where(L.LedgerEntry.creator_id == CREATOR, L.LedgerEntry.idem.like("income:%")).order_by(L.LedgerEntry.at, L.LedgerEntry.id))]

def test_booking_twice_gives_one_row(earning, client, admin):
    mid, month = last_month(); rate(20_00); count(*[view(f"u{i}", mid) for i in range(10)]); close(month); r = booked(client, admin, month); assert second(client, r).status_code == 200
    with SessionLocal() as db:
        try: income.book_month(db, month, 20, "usr_b", "again"); db.commit()
        except Exception: db.rollback()
    assert sum(ledger()) == 20

def test_the_total_that_was_approved_is_the_total_that_is_booked(earning, client, admin):
    mid, month = last_month(); rate(20_00); count(*[view(f"u{i}", mid) for i in range(10)]); close(month); r = booked(client, admin, month); assert r.status_code == 202
    with SessionLocal() as db: db.execute(update(income.IncomeEvent.__table__).values(milli=9_000_000)); db.commit()      # changed between the first and the second yes
    assert second(client, r).json()["status"] == "failed" and not ledger()


# ---- 6. staff
ASK = {"rate": ("/admin/income/rates", {"source": "views", "amount": 50_00, "reason": "new year rate"}),
       "by hand": ("/admin/income/adjust", {"person": CREATOR, "amount": 5000, "reason": "missed in November", "ref": "pst_a"})}

@pytest.mark.parametrize("what", ASK)
def test_nobody_says_yes_to_their_own(earning, client, admin, what):
    url, body = ASK[what]; was = len(events()); r = client.post(url, headers=admin, json=body); assert r.status_code == 202, r.text
    rid = r.json().get("id") or r.json()["request"]["id"]; no = client.post(f"/admin/approvals/requests/{rid}/approve", headers=admin, json={"note": "fine"}); assert no.status_code in (403, 409), no.text
    with SessionLocal() as db: assert not db.scalars(select(income.IncomeRate.id)).all()
    assert len(events()) == was and not ledger()

@pytest.mark.parametrize("reason", [None, "", "   ", "ok"])
def test_by_hand_needs_a_reason(earning, client, admin, reason):
    body = {"person": CREATOR, "amount": 5000, "ref": "pst_a", **({} if reason is None else {"reason": reason})}
    assert client.post("/admin/income/adjust", headers=admin, json=body).status_code in (400, 422) and not events() and not ledger()

def test_staff_give_themselves_nothing(earning, client, admin):
    me = client.get("/me", headers=admin).json()["id"]; r = client.post("/admin/income/adjust", headers=admin, json={"person": me, "amount": 5000, "reason": "for my own work", "ref": ""}); assert r.status_code in (403, 409), r.text
    with SessionLocal() as db: db.execute(insert(income.IncomeEvent.__table__).values(key="k" * 64, creator_id=me, source="views", kind="video", category="", campaign="", ref="pst_z", day="2026-11-02", units=1, milli=2000, state="held", why="jump", month="2026-11", at=0)); db.commit()
    assert client.post("/admin/income/free", headers=admin, json={"person": me, "real": True, "reason": "it is fine"}).status_code in (403, 409) and events(key="k" * 64)[0]["state"] == "held"

@pytest.mark.parametrize("path", ["rules", "budgets", "rates", "events", "reports?from=2026-11-01&to=2026-11-30", f"people/{CREATOR}", "month?month=2026-11"])
def test_people_without_the_right_see_nothing(earning, client, riya, path): assert client.get(f"/admin/income/{path}", headers=riya).status_code in (401, 403)


# ---- 7. off, and the sums
def test_off_earns_nothing_and_keeps_the_history(earning, client, riya, monkeypatch):
    from app.config_resolver import BASE
    rate(20_00); count(view("u1")); monkeypatch.setitem(BASE["features"], "viewIncome", False); count(view("u2")); assert milli() == 2000
    assert client.get("/me/income?period=month", headers=riya).status_code == 200

def test_a_no_of_the_creator_counts_at_once(earning, client, riya):
    rate(20_00); client.put("/me/income/sources/views", headers=riya, json={"on": False}); count(view("u1")); assert milli() == 0

def test_small_parts_are_cut_once_and_the_page_agrees(earning, client, riya):
    """333 paise for 1,000 views: one view is 0.333 paise. Added up first, cut down once."""
    rate(333); count(*[view(f"u{i}") for i in range(7)]); assert milli() == 7 * 333
    t = client.get("/me/income?period=month", headers=riya).json()["total"]; assert t["estimated"] == 7 * 333 // 1000 == 2 and all(isinstance(v, int) for v in t.values())

def test_nobody_reads_another_persons_income(earning, client, riya, admin):
    rate(20_00); count(view("u1")); t = client.get("/me/income?period=month", headers=admin).json(); assert not (t.get("total") or {}).get("estimated")
    assert "u1" not in client.get("/me/income/views?period=month", headers=riya).text.replace("u10", "")      # who watched is never told
