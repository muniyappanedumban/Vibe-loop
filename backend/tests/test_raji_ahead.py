"""JNF-36 (A13): RAJI looks ahead on the staff desk. Totals only, with the reason; OFF at first."""
import datetime as dt
import pytest
from app import models as M, raji_ahead as A
from app.activity import day_start_ms, today_date
from app.config_resolver import BASE
from app.db import SessionLocal

@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("rji", "rjiAdmin", "rajiAhead"): monkeypatch.setitem(BASE["features"], k, True)

def test_off_at_first_and_says_nothing(client, admin, riya, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); assert BASE["features"]["rajiAhead"] is False
    for k in ("rji", "rjiAdmin"): monkeypatch.setitem(BASE["features"], k, True)
    assert client.get("/admin/rji/desk", headers=admin).json()["ahead"] is None
    assert client.get("/admin/rji/desk", headers=riya).status_code == 403

def test_a_day_is_odd_only_with_enough_people():
    assert A.odd(0, [2, 1, 3, 2]) is None and A.odd(4, [1, 1, 1, 1]) is None
    assert A.odd(5, [10, 10, 10, 10]) == "low" and A.odd(20, [10, 10, 10, 10]) == "high" and A.odd(8, [10, 9, 11, 10]) is None

def test_renewals_days_and_places_with_the_reason(client, admin, riya, on):
    me = client.get("/me", headers=riya).json()["id"]; now = M.now_ms()
    y = day_start_ms((today_date() - dt.timedelta(days=1)).isoformat()) + 3_600_000
    new = lambda n, at, st, tag: [M.User(id=f"u_ah{tag}{i}", email=f"ah{tag}{i}@example.test", name="Ahead", handle=f"ah_{tag}{i}", password_hash="x", created_at=at, state=st) for i in range(n)]
    with SessionLocal() as db:
        db.add_all(new(90, y, "KL", "a") + new(3, y, "GA", "b"))
        db.add_all([M.Subscription(user_id=me, plan_id="p", renews_at=now + d * A.DAY, order_id="o") for d in (2, 9)])
        db.add(M.Subscription(user_id=me, plan_id="p", renews_at=now + 2 * A.DAY, order_id="o", status="ended")); db.commit()
    xs = client.get("/admin/rji/desk", headers=admin).json()["ahead"]; by = {k: [x for x in xs if x["kind"] == k] for k in ("renewals", "days", "places")}
    assert any(x["text"].startswith("Memberships that end in the next 7 days: 1.") and x["why"].endswith("after that: 1.") for x in by["renewals"]), xs
    assert any("New accounts yesterday" in x["text"] and "higher" in x["text"] and "four weeks" in x["why"] for x in by["days"])
    assert any(" KL: 90 " in x["text"] for x in by["places"]) and not any(" GA" in x["text"] for x in xs)          # three people are never named by their State
    assert all(x["why"] and x["page"] for x in xs) and me not in str(xs) and "₹" not in str(xs)
