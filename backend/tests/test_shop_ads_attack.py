"""vibeloop6: privacy and money attacks on small-shop ads, step A (easy ad, hold, run again)."""
import threading
import pytest
from app import ad_hold as H, models as M, models_ads as A, shop_ads as SH
from app.db import SessionLocal
from tests.conftest import login
from tests.test_ad_creatives import upload  # noqa: F401
from tests.test_ad_hold import run, st, staff, verify  # noqa: F401
from tests.test_adworks import business, campaign, fake_provider, fund, on, post  # noqa: F401
from tests.test_shop_ads import CIRCLE, DAY, HOUR, act, change, kv, sw, tick, told  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")
EASY = {"line": "Fresh dosa daily", "place": {"pins": ["600001"]}, "budget": 100000, "days": 3}

def person(email, **profile):
    with SessionLocal() as db:
        u = db.query(M.User).filter(M.User.email == email).first(); u.profile = {**{k: v for k, v in (u.profile or {}).items() if k not in ("birthDate", "teen")}, "country": "IN", "pin": "600001", **profile}; u.state = "TN"; db.commit()

def live(client, admin, riya, sw, **kw):
    on(client, admin, maxPerUserDay=50, maxPerSession=20); sw("adsEasy", "adsHold"); business(client, admin, riya); fund(client, riya, 300000)
    cid = client.post("/business/ads/easy", headers=riya, json={**EASY, **kw}).json()["campaign"]["id"]
    assert client.post(f"/business/campaigns/{cid}/submit", headers=riya).status_code == 200 and staff(client, admin, cid, "approve").status_code == 200
    cr = client.get(f"/business/campaigns/{cid}/creatives", headers=riya).json()["creatives"][0]["id"]
    assert client.post(f"/admin/ads/creatives/{cr}/review", json={"action": "approve"}, headers=admin).status_code == 200
    return cid

def ad(client, h): return client.get("/ads/slot?place=feed", headers=h).json()["ad"]
def see(client, h, a): return client.post(f"/ads/campaigns/{a['campaignId']}/event", headers=h, json={"type": "impression", "token": a["token"]})
def camp(cid):
    with SessionLocal() as db: c = db.get(A.Campaign, cid); return {k: getattr(c, k) for k in ("status", "spent", "budget", "start_at", "end_at")}

@pytest.mark.parametrize("who", [{"birthDate": "2011-01-01", "teen": True}, {"birthDate": "2011-01-01"}, {}], ids=["teen", "young-by-date", "no-date"])
def test_a_pin_code_ad_never_reaches_somebody_not_known_to_be_an_adult(client, admin, riya, sw, who):
    cid = live(client, admin, riya, sw); h = login(client, "u4@demo.vibeloop.app")
    person("u4@demo.vibeloop.app", birthDate="1995-01-01"); assert ad(client, h)["campaignId"] == cid
    person("u4@demo.vibeloop.app", **who); assert ad(client, h) is None

def test_a_showing_held_before_it_is_reported_costs_nothing(client, admin, riya, sw):
    cid = live(client, admin, riya, sw); h = login(client, "u4@demo.vibeloop.app"); person("u4@demo.vibeloop.app", birthDate="1995-01-01"); a = ad(client, h)
    act(client, riya, cid, "hold"); assert see(client, h, a).status_code == 404 and camp(cid)["spent"] == 0

def test_budget_is_never_passed_over_holds_and_many_people(client, admin, riya, sw):
    cid = live(client, admin, riya, sw); hs = []
    for n in ("u1", "u2", "u3", "u4", "u5"): e = f"{n}@demo.vibeloop.app"; person(e, birthDate="1995-01-01"); hs.append(login(client, e))
    got = [(h, ad(client, h)) for h in hs]; got = [(h, a) for h, a in got if a]; assert len(got) >= 3
    change(cid, budget=camp(cid)["spent"] + 5)                      # five paise are left
    act(client, riya, cid, "hold"); assert act(client, riya, cid, "run-again", endDate="add").status_code == 200
    ad(client, hs[0])                                               # the slot starts it again
    ts = [threading.Thread(target=see, args=(client, h, a)) for h, a in got]; [t.start() for t in ts]; [t.join() for t in ts]
    c = camp(cid); assert c["spent"] <= c["budget"], c

def test_hold_run_again_and_the_job_at_the_same_moment(client, riya, run, sw):
    sw("adsHold"); cid = run()["id"]; end = camp(cid)["end_at"]; change(cid, start_at=M.now_ms() - 5 * DAY)
    for _ in range(4):
        assert act(client, riya, cid, "hold", until=M.now_ms() + HOUR, endDate="add").status_code == 200
        kv(cid, until=M.now_ms() - 1, at=M.now_ms() - HOUR); before = camp(cid)["end_at"]; got = []
        ts = [threading.Thread(target=tick), threading.Thread(target=tick), threading.Thread(target=lambda: got.append(act(client, riya, cid, "run-again", endDate="add").status_code))]
        [t.start() for t in ts]; [t.join() for t in ts]
        assert st(cid) == "approved" and got[0] in (200, 409) and abs(camp(cid)["end_at"] - before - HOUR) < 60_000      # one hour once, not twice
        assert kv(cid) == {}
    assert camp(cid)["end_at"] > end

def test_staff_stop_wins_over_the_job(client, admin, riya, run, sw):
    sw("adsHold")
    for _ in range(3):
        cid = run()["id"]; act(client, riya, cid, "hold", until=M.now_ms() + HOUR, endDate="keep"); kv(cid, until=M.now_ms() - 1)
        ts = [threading.Thread(target=tick), threading.Thread(target=staff, args=(client, admin, cid, "pause"))]; [t.start() for t in ts]; [t.join() for t in ts]
        tick(); assert st(cid) == "paused" and kv(cid)["by"] == "staff"

@pytest.mark.parametrize("days", [3, 90])
def test_adding_days_again_and_again_stops_at_ninety(client, riya, run, sw, days):
    sw("adsHold"); cid = run()["id"]; start = M.now_ms() - 120 * DAY; change(cid, start_at=start, end_at=start + days * DAY)
    with SessionLocal() as db:
        c = db.get(A.Campaign, cid); c.end_at = start + days * DAY; end = c.end_at
        for _ in range(5): c.end_at = SH.moved_end(db, c, M.now_ms() - 60 * DAY, M.now_ms())
        assert 0 < c.end_at - end <= 90 * DAY, (c.end_at - end) / DAY
        db.rollback()

def test_the_last_moment_of_the_day_in_india(client, admin, riya, run, sw, monkeypatch):
    sw("adsHold"); client.put("/admin/ads/policy", json={"shop": {"holdsPerDay": 1}}, headers=admin); cid = run()["id"]
    with SessionLocal() as db:
        now = M.now_ms(); mid = now - (now + SH.IST) % DAY
        db.add(M.Audit(actor="x", action="campaign.hold", detail=cid, at=mid - 1)); db.commit(); assert SH._today(db, cid) == 0
        db.add(M.Audit(actor="x", action="campaign.hold", detail=cid, at=mid)); db.commit(); assert SH._today(db, cid) == 1
    assert act(client, riya, cid, "hold").status_code == 409 and st(cid) == "approved"

def test_dates_changed_in_the_long_form_are_the_ones_it_runs(client, admin, riya, sw):
    on(client, admin); sw("adsEasy"); business(client, admin, riya); fund(client, riya, 300000); c = client.post("/business/ads/easy", headers=riya, json=EASY).json()["campaign"]; now = M.now_ms()
    r = client.put(f"/business/campaigns/{c['id']}", headers=riya, json={"name": c["name"], "type": c["type"], "budget": c["budget"], "startAt": now, "endAt": now + 7 * DAY, "targeting": {k: v for k, v in c["targeting"].items()}, "placements": c["placements"], "creative": c["creative"]})
    assert r.status_code == 200, r.text
    client.post(f"/business/campaigns/{c['id']}/submit", headers=riya); change(c["id"], start_at=M.now_ms() - DAY, end_at=now + 6 * DAY); x = staff(client, admin, c["id"], "approve").json()
    assert x["endAt"] - x["startAt"] >= 7 * DAY - 60_000

def test_an_ordinary_campaign_cannot_give_itself_easy_days(client, admin, riya, run):
    c = run(approve=False, creative={"easyDays": 90}); x = staff(client, admin, c["id"], "approve").json()
    assert x["endAt"] == c["endAt"]

@pytest.mark.parametrize("gone", ["suspended", "deleting"])
def test_a_hold_ends_safely_when_its_owner_is_gone(client, riya, run, sw, gone):
    sw("adsHold"); cid = run()["id"]; act(client, riya, cid, "hold", until=M.now_ms() + HOUR, endDate="keep"); kv(cid, until=M.now_ms() - 1)
    with SessionLocal() as db:
        c = db.get(A.Campaign, cid); u = db.get(M.User, db.get(A.Advertiser, c.advertiser_id).owner_id)
        if gone == "suspended": u.suspended = True
        else: u.settings = {**(u.settings or {}), "deleteAt": M.now_ms() + DAY}
        db.commit()
    assert tick() == 0 and st(cid) == "paused"

def test_many_stuck_holds_do_not_stop_the_others(client, riya, run, sw, monkeypatch):
    sw("adsHold"); a, b = run()["id"], run()["id"]
    for c, t in ((a, 2), (b, 1)): act(client, riya, c, "hold", until=M.now_ms() + HOUR, endDate="keep"); kv(c, until=M.now_ms() - t)
    real = SH._run; monkeypatch.setattr(SH, "_run", lambda db, u, adv, c, end: (_ for _ in ()).throw(RuntimeError("broken")) if c.id == a else real(db, u, adv, c, end))
    tick(); assert st(a) == "paused" and st(b) == "approved"
