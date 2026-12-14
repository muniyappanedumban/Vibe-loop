"""vibeloop6: money and clock attacks on small-shop ads, step B (times of day and their price)."""
import random
import threading
import pytest
from app import ads_auction as AU, models as M, models_ads as A, routes_advertisers as RA, shop_ads as SH
from app.db import SessionLocal
from tests.conftest import login
from tests.test_ad_hold import run, staff  # noqa: F401
from tests.test_adworks import DAY, campaign, fake_provider, on  # noqa: F401
from tests.test_shop_ads import act, change, sw  # noqa: F401
from tests.test_shop_slots import EVE, ms, seed
pytestmark = pytest.mark.usefixtures("dated")
ALL = {"id": "all", "name": "All day", "from": "00:00", "to": "23:59", "on": True, "bps": 20000}
U4 = "u4@demo.vibeloop.app"
WEEK = [ms(14, "00:00") + k * 60_000 for k in range(7 * 1440)]      # every minute, Monday to Sunday

def ad(client, h): return client.get("/ads/slot?place=feed", headers=h).json()["ad"]
def see(client, h, a): return client.post(f"/ads/campaigns/{a['campaignId']}/event", headers=h, json={"type": "impression", "token": a["token"]}).json()
def camp(cid):
    with SessionLocal() as db: c = db.get(A.Campaign, cid); return {k: getattr(c, k) for k in ("status", "spent", "budget", "targeting", "cpm_rate")}

def test_every_minute_of_the_week_against_a_second_reading_of_the_rule():
    """Minutes are laid out one by one from each slot's start; the app's answer must be the same for all 10,080 of them."""
    r = random.Random(6); hm = lambda k: f"{k // 60:02d}:{k % 60:02d}"
    def some(i):
        a = r.choice([0, 1380, 1439, r.randrange(1440)]); z = r.choice([0, 1439, r.randrange(1440)]); z = z if (z - a) % 1440 >= 15 else (a + 30) % 1440
        return {"id": f"s{i}", "name": "S1", "from": hm(a), "to": hm(z), "bps": r.choice([1000, 8000, 10000, 20000]), "dayBps": {r.choice(SH.DAYS): 15000}}
    def covers(x):
        a, z = SH._m(x["from"]), SH._m(x["to"]); z = 1440 if x["to"] == "23:59" else z; n = z - a if z > a else z - a + 1440
        return {(d * 1440 + a + k) % 10080: d for d in range(7) for k in range(n)}
    for _ in range(25):
        tb = [some(i) for i in range(3)]; own = [{k: some(9)[k] for k in ("from", "to")}] if r.random() < .5 else []; days = r.choice([[], ["mon"], ["sat", "sun"]])
        t = {"slots": {"ids": ["s0"], "list": [tb[0]], "own": own, "days": days}}; ok = {SH.DAYS.index(d) for d in days or SH.DAYS}
        want = {k for x in [tb[0], *own] for k, d in covers(x).items() if d in ok}; got = {k for k, n in enumerate(WEEK) if SH.in_slot(t, n)}
        assert got == want, t
        prices = {SH.bps_at(t, tb, WEEK[k]) for k in got}; assert SH.range_of(t, tb, 10000) == (min(prices), max(prices)), (t, tb)

def test_a_showing_from_the_last_minute_costs_what_it_was_sold_for(client, admin, riya, run, sw):
    seed([ALL]); sw("adsSlots", "adsSlotPrices"); cid = run(targeting={"slots": {"ids": ["all"]}})["id"]; h = login(client, U4); a = ad(client, h); assert a["campaignId"] == cid
    t = camp(cid)["targeting"]; gone = {"ids": [], "list": [], "own": [{"from": "00:00", "to": "00:01"}], "days": []}
    change(cid, targeting={**t, "slots": gone, "slotPrices": [{**ALL, "bps": 50000}]}); r = see(client, h, a)
    assert r["counted"] and 10 <= r["cost"] <= 30 and camp(cid)["spent"] == r["cost"]

def test_the_dear_price_never_passes_budget_or_daily_cap(client, admin, riya, run, sw):
    seed([{**ALL, "bps": 50000}]); sw("adsSlots", "adsSlotPrices"); cid = run(dailyCap=10000)["id"]; got = []
    for n in ("u1", "u2", "u3", "u4", "u5"):
        h = login(client, f"{n}@demo.vibeloop.app"); a = ad(client, h); got += [(h, a)] if a else []
    assert len(got) >= 3; change(cid, daily_cap=60)
    ts = [threading.Thread(target=see, args=(client, h, a)) for h, a in got]; [t.start() for t in ts]; [t.join() for t in ts]
    assert 0 < camp(cid)["spent"] <= 60

def test_prices_stay_the_approved_ones_after_a_hold_and_a_new_table(client, admin, riya, run, sw):
    seed([ALL]); sw("adsHold", "adsSlots", "adsSlotPrices"); cid = run()["id"]; was = camp(cid)
    seed([{**ALL, "bps": 50000}]); act(client, riya, cid, "hold"); assert act(client, riya, cid, "run-again", endDate="keep").status_code == 200
    now = camp(cid); assert (now["targeting"], now["cpm_rate"]) == (was["targeting"], was["cpm_rate"])

def test_an_edit_before_approval_cannot_bring_its_own_price_or_times(client, admin, riya, run, sw):
    seed([EVE]); sw("adsSlots", "adsSlotPrices"); c = run(approve=False); assert staff(client, admin, c["id"], "request_changes").status_code == 200
    body = {"name": "x", "postId": c.get("postId") or c.get("post_id"), "budget": 100000, "startAt": M.now_ms(), "endAt": M.now_ms() + DAY,
            "targeting": {"slotPrices": [{**EVE, "bps": 1}], "slots": {"ids": ["evening"], "list": [{"id": "evening", "name": "Evening", "from": "00:00", "to": "23:59"}]}}}
    r = client.put(f"/business/campaigns/{c['id']}", json=body, headers=riya); assert r.status_code == 200, r.text
    t = camp(c["id"])["targeting"]; assert "slotPrices" not in t and t["slots"]["list"][0]["from"] == "17:00"

def test_a_cheap_time_still_runs_with_the_price_book_minimum(client, admin, riya, run, sw, monkeypatch):
    seed([{**ALL, "bps": 5000}]); sw("adsSlots", "adsSlotPrices"); cid = run()["id"]
    monkeypatch.setattr(RA, "bid_minimums", lambda db, pol=None: {"cpm": 15000})      # the price book's least bid = the normal price
    a = ad(client, login(client, U4)); assert a and a["campaignId"] == cid

def test_staffs_preview_shows_the_price_of_this_time(client, admin, riya, run, sw):
    seed([ALL]); sw("adsSlots", "adsSlotPrices"); cid = run()["id"]
    r = client.get("/admin/ads/auction/preview?userId=u4", headers=admin).json(); row = next(x for x in r["candidates"] if x["campaignId"] == cid); assert row["maxBid"] == 30000

def test_the_quote_warns_when_the_days_never_come(client, admin, riya, sw):
    on(client, admin); seed([EVE]); sw("adsSlots"); now = M.now_ms(); far = SH.DAYS[(SH.dt.datetime.fromtimestamp(now / 1000, SH.TZ).weekday() + 4) % 7]
    q = client.post("/business/campaigns/quote", headers=riya, json={"budget": 100000, "startAt": now, "endAt": now + DAY, "targeting": {"slots": {"ids": ["evening"], "days": [far]}}}).json()
    assert not q["ok"], q
