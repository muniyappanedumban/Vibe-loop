"""Audit D/L3 (A04/A19), vibeloop6: ad spend caps hold when many people's ad views are charged at the same moment.
The server checks the caps again when it charges a view, under a lock on the campaign. These tests send the views together on real
Postgres and look at what was charged. Sandbox money only, no provider is called. SQLite has no row locks, so it is skipped there.
What this does not prove: speed at production volume (that needs the staging load test)."""
import concurrent.futures as cf
import threading
import pytest
from sqlalchemy import func, select
from app import ads_auction as AU, models as M, models_ads as A
from app.db import SessionLocal, engine
from tests.conftest import SEED_ADULTS, login
from tests.test_acceptance_vibe_reach import live
from tests.test_adworks import fake_provider  # noqa: F401

pytestmark = [pytest.mark.usefixtures("dated"), pytest.mark.skipif(engine.dialect.name != "postgresql", reason="needs Postgres row locks")]
PRICE = 100   # paise for one view, sealed in the delivery token as /ads/slot does


def viewers(client):
    with SessionLocal() as db:
        mails = [u.email for i in SEED_ADULTS if (u := db.get(M.User, i)) and u.email and u.email.startswith("u")]
    return [(client.get("/me", headers=h).json()["id"], h) for h in (login(client, m) for m in mails)]


def all_at_once(client, cid, jobs):
    """One request per job, released together by a barrier."""
    client.get("/ads/slot?place=feed", headers=jobs[0][1])      # an approved campaign starts when a slot is asked for
    gate = threading.Barrier(len(jobs))

    def go(job):
        uid, h = job
        token = AU.seal(cid, uid, "cpm", PRICE, M.now_ms()); gate.wait(120)
        return client.post(f"/ads/campaigns/{cid}/event", json={"type": "impression", "session": f"s{uid}", "token": token}, headers=h)
    with cf.ThreadPoolExecutor(len(jobs)) as ex: rs = list(ex.map(go, jobs))
    assert all(r.status_code in (200, 404) for r in rs), [r.text for r in rs]      # 404: the budget ran out while this one waited
    return [r.json() for r in rs if r.status_code == 200]


def charged(cid):
    with SessionLocal() as db:
        c = db.get(A.Campaign, cid)
        total, views = db.execute(select(func.coalesce(func.sum(A.AdEvent.cost), 0), func.count()).where(A.AdEvent.campaign_id == cid, A.AdEvent.kind == "impression")).one()
        return int(total), int(views), c.spent, c.impressions


def test_the_daily_cap_holds_when_views_arrive_together(client, admin, riya):
    people = viewers(client); cap = 2 * PRICE + PRICE // 2      # two full views and half of a third
    assert len(people) * PRICE > 2 * cap, "not enough people to go over the cap"
    c = live(client, admin, riya, dailyCap=cap)
    before = client.get("/business/account", headers=riya).json()["wallet"]
    all_at_once(client, c["id"], people)
    total, views, spent, imps = charged(c["id"])
    assert total == cap and spent == cap and views == imps == 3                                           # spent exactly the cap, never a paisa more
    assert before - client.get("/business/account", headers=riya).json()["wallet"] == cap                 # and the wallet paid exactly that


def test_the_whole_budget_holds_when_views_arrive_together(client, admin, riya):
    people = viewers(client); c = live(client, admin, riya)
    with SessionLocal() as db:
        row = db.get(A.Campaign, c["id"]); row.spent = row.budget - (PRICE + PRICE // 2); db.commit(); start, budget = row.spent, row.budget
    all_at_once(client, c["id"], people)
    total, views, spent, _ = charged(c["id"])
    assert total == budget - start and spent == budget and views == 2


def test_one_person_sending_the_same_view_many_times_pays_once(client, admin, riya):
    uid, h = viewers(client)[0]; c = live(client, admin, riya)
    out = all_at_once(client, c["id"], [(uid, h)] * 8)
    total, views, spent, imps = charged(c["id"])
    assert (total, views, spent, imps) == (PRICE, 1, PRICE, 1) and sum(1 for r in out if r["counted"]) == 1
