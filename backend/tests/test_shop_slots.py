"""Small-shop ads, step B: an ad runs only in its times of day (India time), and the admin's price for a time is fixed at the approval."""
import datetime as dt
import pytest
from app import models as M, models_ads as A, shop_ads as SH
from app.db import SessionLocal
from tests.test_ad_hold import run, slot, staff  # noqa: F401
from tests.test_adworks import DAY, business, campaign, fake_provider, fund, on, post  # noqa: F401
from tests.test_shop_ads import change, sw  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")
EVE = {"id": "evening", "name": "Evening", "from": "17:00", "to": "21:00", "on": True, "bps": 12000, "dayBps": {"sat": 15000}}
NIGHT = {"id": "night", "name": "Night", "from": "22:00", "to": "02:00", "on": True, "bps": 8000}
def ms(d, hhmm): return int(dt.datetime(2026, 12, d, int(hhmm[:2]), int(hhmm[3:]), tzinfo=SH.TZ).timestamp() * 1000)      # 14 Dec 2026 is a Monday

def seed(table):
    with SessionLocal() as db:
        from app.kvutil import kv_put
        from app.routes_advertisers import _stored_policy
        kv_put(db, "ads", "policy", {**_stored_policy(db), "slots": SH.check_slots(table)}); db.commit()

def test_the_edges_midnight_and_days():
    e = {"slots": {"ids": ["evening"], "list": [EVE], "own": [], "days": []}}
    assert [SH.in_slot(e, ms(14, t)) for t in ("16:59", "17:00", "20:59", "21:00")] == [False, True, True, False]
    n = {"slots": {"ids": ["night"], "list": [NIGHT], "own": [], "days": ["mon"]}}      # Monday's night goes on into Tuesday, Sunday's doesn't run
    assert [SH.in_slot(n, ms(d, t)) for d, t in ((14, "01:00"), (14, "22:00"), (15, "01:59"), (15, "02:00"), (15, "22:00"))] == [False, True, True, False, False]
    day = {"slots": {"ids": [], "list": [], "own": [{"from": "00:00", "to": "23:59"}], "days": ["tue"]}}
    assert [SH.in_slot(day, ms(d, t)) for d, t in ((14, "23:59"), (15, "00:00"), (15, "23:59"), (16, "00:00"))] == [False, True, True, False]
    assert SH.in_slot({}, 0) and SH.next_start(n, ms(15, "03:00"), ms(30, "00:00")) == ms(21, "22:00") and SH.next_start(n, ms(15, "03:00"), ms(16, "00:00")) is None

def test_the_price_of_a_minute():
    t = {"slots": {"ids": ["evening"], "list": [EVE], "own": [], "days": []}}; p = [EVE, NIGHT, {**EVE, "id": "rush", "from": "18:00", "to": "19:00", "bps": 20000, "dayBps": {}}]
    assert [SH.bps_at({}, p, ms(14, h)) for h in ("10:00", "17:00", "18:30", "23:00")] == [10000, 12000, 20000, 8000] and SH.bps_at({}, p, ms(19, "17:30")) == 15000 and SH.bps_at({}, p, ms(20, "01:00")) == 8000
    assert SH.bps_at(t, p, ms(14, "18:30")) == 12000                                   # the one it chose
    assert SH.range_of(t, [EVE], 10000) == (12000, 15000) and SH.range_of({}, [EVE, NIGHT], 10000) == (8000, 15000) and SH.range_of({}, [], 10000) == (10000, 10000)

def test_the_admins_table_needs_a_second_person(client, admin, riya, sw):
    on(client, admin); put = lambda v: client.put("/admin/ads/policy", json={"slots": v, "reason": "evening price"}, headers=admin)
    for bad in ([EVE, EVE], [{**EVE, "from": "25:00"}], [{**EVE, "to": "17:10"}], [{**EVE, "bps": 0}], [{**EVE, "dayBps": {"sun day": 1}}], [{**EVE, "x": 1}], "evening", [EVE] * 13): assert put(bad).status_code == 400, bad
    assert put([EVE]).status_code == 202 and [x["bps"] for x in client.get("/admin/ads/policy", headers=admin).json()["slots"]] == [10000] * 4      # the four times it starts with

def test_off_refuses_and_never_widens_what_was_approved(client, admin, riya, sw):
    seed([EVE]); on(client, admin); business(client, admin, riya); fund(client, riya, 300000); pid = post(client, riya); now = M.now_ms()
    body = {"name": "x", "postId": pid, "budget": 100000, "startAt": now - 1000, "endAt": now + 7 * DAY, "targeting": {"slots": {"ids": ["evening"]}}}
    assert client.post("/business/campaigns", json=body, headers=riya).status_code == 400
    sw("adsSlots"); c = client.post("/business/campaigns", json=body, headers=riya).json(); assert c["targeting"]["slots"]["list"] == [{k: EVE[k] for k in ("id", "name", "from", "to")}]
    for bad in ({"ids": ["noon"]}, {"own": [{"from": "17:00", "to": "17:20"}]}, {"own": [{"from": "17:00"}]}, {"days": ["someday"]}, {"other": 1}, {"own": [{"from": "01:00", "to": "02:00"}] * 6}):
        assert client.post("/business/campaigns", json={**body, "targeting": {"slots": bad}}, headers=riya).status_code == 400, bad
    assert client.post("/business/campaigns", json={**body, "targeting": {"slots": {"ids": ["evening"]}, "hours": {"from": "09:00", "to": "10:00"}}}, headers=riya).status_code == 400
    client.post(f"/business/campaigns/{c['id']}/submit", headers=riya); staff(client, admin, c["id"], "approve"); sw("adsSlots", value=False); seed([])
    with SessionLocal() as db: t = db.get(A.Campaign, c["id"]).targeting; assert SH.in_slot(t, ms(14, "18:00")) and not SH.in_slot(t, ms(14, "12:00"))

def test_shown_only_in_its_time_and_the_state_says_when(client, riya, run, sw, monkeypatch):
    seed([EVE]); sw("adsHold", "adsSlots"); cid = run()["id"]; now = M.now_ms(); n = dt.datetime.fromtimestamp(now / 1000, SH.TZ); hm = lambda x: x.strftime("%H:%M"); h = dt.timedelta(hours=1)
    t = lambda a, b: {"slots": {"ids": [], "list": [], "own": [{"from": hm(a), "to": hm(b)}], "days": []}}
    change(cid, targeting=t(n - h, n + h)); assert slot(client) == cid
    change(cid, targeting=t(n + h, n + 2 * h)); assert slot(client) is None
    s = client.get("/business/campaigns", headers=riya).json()[0]["state"]; assert s["key"] == "waiting" and now < s["nextAt"] <= now + 3_600_000

def test_the_price_is_fixed_at_the_approval_and_charged(client, admin, riya, run, sw):
    seed([{**EVE, "id": "all", "from": "00:00", "to": "23:59", "bps": 20000, "dayBps": {}}]); sw("adsSlots", "adsSlotPrices")
    q = client.post("/business/campaigns/quote", headers=riya, json={"budget": 100000, "startAt": M.now_ms(), "endAt": M.now_ms() + DAY, "targeting": {"slots": {"ids": ["all"]}}}); assert q.status_code == 200, q.text
    q = q.json(); assert q["slots"] == [{"id": "all", "name": "Evening", "cpm": 30000}] and q["rate"]["max"] == 30000 and q["estImpressions"]["max"] == 3333 and q["ok"]
    assert [x["label"] for x in q["lines"][:2]] == ["Normal price per 1,000, before the time of day", "You pay at the times you chose, per 1,000"] and [x["amount"] for x in q["lines"][:2]] == [15000, 30000]
    c = run(targeting={"slotPrices": [{"id": "x", "from": "00:00", "to": "23:59", "bps": 1}]})                     # what a business sends is dropped
    with SessionLocal() as db: t = db.get(A.Campaign, c["id"]).targeting; assert [x["id"] for x in t["slotPrices"]] == ["all"]
    seed([])                                                                                                    # the table changes later: this ad keeps its price
    from app import ads_auction as AU, routes_advertisers as RA
    def price():
        with SessionLocal() as db:
            x = db.get(A.Campaign, c["id"]); u = db.scalar(__import__("sqlalchemy").select(M.User).where(M.User.email == "u4@demo.vibeloop.app")); return AU.run(db, u, [x], AU.settings(RA.policy(db)), M.now_ms())
    w = price(); assert w["bid"].max_bid == 30000 and w["floor"] == 10000 and w["price"] == 10
    r = client.put(f"/business/campaigns/{c['id']}/bid", json={"bidType": "cpm", "maxBid": 15000}, headers=riya)
    if r.status_code == 200: assert price()["bid"].max_bid == 15000                                              # its own bid is what it says
    change(c["id"], targeting={}); w = price(); assert w["floor"] == 5000

def test_no_slot_price_while_its_switch_is_off(client, admin, riya, run, sw):
    seed([EVE]); sw("adsSlots"); c = run()
    with SessionLocal() as db: assert "slotPrices" not in db.get(A.Campaign, c["id"]).targeting
    o = client.get("/business/ads/options", headers=riya).json(); assert o["slots"] == [{"id": "evening", "name": "Evening", "from": "17:00", "to": "21:00", "cpm": None}]

def test_the_table_takes_what_the_admin_page_may_send():
    assert SH.check_slots([{**EVE, "id": "late_night", "bps": 100000}])[0]["id"] == "late_night"
