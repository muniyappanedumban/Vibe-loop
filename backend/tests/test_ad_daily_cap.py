"""A campaign never charges more than its daily cap, however many tokens were given out before the cap was reached."""
import threading
import pytest
from app import models as M, models_ads as A, ads_auction as AU, routes_advertisers as R
from app.db import SessionLocal
from tests.conftest import login
from tests.test_adworks import business, campaign, fake_provider, fund, on, post  # noqa: F401  (fake_provider is autouse: no real Razorpay call)
PRICE = 40
pytestmark = pytest.mark.usefixtures("dated")      # who advertises and who sees ads here is a known adult; the seed has no birth dates

@pytest.fixture()
def camp(client, admin, riya):
    on(client, admin, cpmRate=20000, maxPerUserDay=50); business(client, admin, riya); fund(client, riya, 300000)
    c = campaign(client, riya, post(client, riya), dailyCap=100)
    client.post(f"/business/campaigns/{c['id']}/submit", headers=riya); client.post(f"/admin/campaigns/{c['id']}/review", json={"action": "approve"}, headers=admin)
    with SessionLocal() as db: x = db.get(A.Campaign, c["id"]); x.status = "active"; db.commit()
    return c["id"]
def cap(cid, v):
    with SessionLocal() as db: db.get(A.Campaign, cid).daily_cap = v; db.commit()
def viewers(client, n): return [(f"u{i}", login(client, f"u{i}@demo.vibeloop.app")) for i in range(1, 7)][:n]
def show(c, cid, v, price=PRICE): return c.post(f"/ads/campaigns/{cid}/event", json={"type": "impression", "session": "s", "token": AU.seal(cid, v[0], "cpm", price, M.now_ms())}, headers=v[1]).json()
def books(cid):
    with SessionLocal() as db:
        c = db.get(A.Campaign, cid); day = R.spent_on(db, cid, R.day())
        return day, c.spent, -sum(x.amount for x in db.query(A.AdWalletEntry).filter_by(campaign_id=cid, kind="spend"))
def v(client): return viewers(client, 5)

@pytest.mark.parametrize("limit,costs", [(100, [40, 40, 20, None, None]), (40, [40, None, None, None, None]), (39, [39, None, None, None, None]), (None, [40] * 5), (200, [40] * 5), (201, [40] * 5)])
def test_tokens_given_out_together(client, camp, limit, costs):
    cap(camp, limit); got = [show(client, camp, x) for x in v(client)]
    assert [r["cost"] if r["counted"] else None for r in got] == costs and books(camp) == (sum(c or 0 for c in costs),) * 3
    assert all(r["reason"] == "daily cap reached" for r in got if not r["counted"])
@pytest.mark.parametrize("limit,total", [(100, 100), (None, 200)])
def test_at_once(client, camp, limit, total):
    cap(camp, limit); vs = v(client); b = threading.Barrier(len(vs)); out = []
    def go(x): b.wait(10); out.append(show(client, camp, x))
    ts = [threading.Thread(target=go, args=(x,)) for x in vs]; [t.start() for t in ts]; [t.join(30) for t in ts]
    assert len(out) == len(vs) and books(camp) == (total,) * 3
@pytest.mark.parametrize("day,left", [("today", 60), ("yesterday", 100)])
def test_only_todays_charges_count(client, camp, day, left):
    with SessionLocal() as db:
        db.add(A.AdEvent(campaign_id=camp, user_id="u6", kind="impression", session="x", dedupe="t:1", cost=40, day=R.day(M.now_ms() - (0 if day == "today" else 86_400_000)))); db.commit()
    got = [show(client, camp, x) for x in v(client)]; assert sum(r.get("cost", 0) for r in got if r["counted"]) == left
@pytest.mark.parametrize("reached", [True, False])
def test_a_click_that_costs_nothing_is_still_counted(client, camp, reached):
    """Cap or not, what isn't charged isn't refused."""
    x = v(client)[0]; assert show(client, camp, x)["counted"]; cap(camp, 40 if reached else 500)
    r = client.post(f"/ads/campaigns/{camp}/event", json={"type": "click", "token": AU.seal(camp, x[0], "cpm", PRICE, M.now_ms())}, headers=x[1]).json(); assert r["counted"] and r["cost"] == 0
def test_the_budget_still_ends_it(client, camp):
    with SessionLocal() as db: db.get(A.Campaign, camp).budget = 60; db.commit()
    got = [show(client, camp, x) for x in v(client)[:2]]; assert [r["cost"] for r in got] == [40, 20]
    with SessionLocal() as db: assert db.get(A.Campaign, camp).status == "completed"
@pytest.mark.parametrize("price,limit,cost", [(500, 100, 100), (100, 100, 100), (101, 100, 100), (99, 100, 99)])
def test_a_token_dearer_than_what_is_left(client, camp, price, limit, cost): cap(camp, limit); assert show(client, camp, v(client)[0], price)["cost"] == cost and books(camp) == (cost,) * 3
@pytest.mark.parametrize("when,costs", [("before", [40, None]), ("after", [40, 40])])
def test_midnight_between_the_slot_and_the_charge(client, camp, monkeypatch, when, costs):
    """Midnight in India. The day of the CHARGE counts: yesterday's full cap doesn't stop a token given out just before midnight."""
    cap(camp, 40); real, night = M.now_ms, ((M.now_ms() + 19_800_000) // 86_400_000 + 1) * 86_400_000 - 19_800_000; clock = [night - 2000]
    monkeypatch.setattr(M, "now_ms", lambda: clock[0]); vs = v(client)
    with SessionLocal() as db: db.get(A.Campaign, camp).end_at = night + 86_400_000; db.commit()
    tok = lambda x: AU.seal(camp, x[0], "cpm", PRICE, night - 2000)  # noqa: E731
    go = lambda x: client.post(f"/ads/campaigns/{camp}/event", json={"type": "impression", "session": "s", "token": tok(x)}, headers=x[1]).json()  # noqa: E731
    a = go(vs[0]); clock[0] = night - 1000 if when == "before" else night + 1000; b = go(vs[1])
    assert [r["cost"] if r["counted"] else None for r in (a, b)] == costs, (a, b)
