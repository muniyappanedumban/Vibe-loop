"""Small-shop ads (owner 14 Dec): the easy form makes an ordinary draft; a business holds its ad, also until a time, and runs it again."""
import threading
import pytest
from app import ad_hold as H, models as M, models_ads as A, shop_ads as SH
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_ad_creatives import upload
from tests.test_ad_hold import run, st, staff  # noqa: F401
from tests.test_adworks import business, fake_provider, fund, on  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")
DAY, HOUR = 86_400_000, 3_600_000
CIRCLE = {"lat": 13.0827, "lng": 80.2707, "km": 3}

@pytest.fixture()
def sw(monkeypatch):
    def go(*keys, value=True):
        for k in keys: monkeypatch.setitem(BASE["features"], k, value)
        cache.clear()
    return go

def act(client, h, cid, what, **b): return client.post(f"/business/campaigns/{cid}/{what}", headers=h, json=b)
def change(cid, **kw):
    with SessionLocal() as db:
        c = db.get(A.Campaign, cid)
        for k, v in kw.items(): setattr(c, k, v)
        db.commit()
def kv(cid, **kw):
    with SessionLocal() as db:
        if kw:
            from app.kvutil import kv_put
            kv_put(db, H.NS, cid, {**H.kept(db, cid), **kw}); db.commit()
        return H.kept(db, cid)
def tick():
    with SessionLocal() as db: return SH.lift_due(db)
def told():
    with SessionLocal() as db: return [f"{n.title} {n.body}" for n in db.query(M.Notice).filter(M.Notice.kind == "business")]

def test_off_by_default(client, riya, run):
    assert BASE["features"]["adsEasy"] is False and BASE["features"]["adsHold"] is False
    c = run(); assert "state" not in c
    assert act(client, riya, c["id"], "hold").status_code == 404 and act(client, riya, c["id"], "run-again", endDate="keep").status_code == 404
    assert client.post("/business/ads/easy", headers=riya, json={"line": "Fresh dosa daily", "place": {"pins": ["600001"]}, "budget": 100000, "days": 3}).status_code == 404
    assert not any(client.get("/business/ads/options", headers=riya).json()["on"].values())

def test_easy_ad_is_an_ordinary_draft_then_runs_its_days(client, admin, riya, sw):
    on(client, admin, radius={"enabled": True, "minKm": 1, "maxKm": 20}); sw("adsEasy"); b = {"line": "Fresh dosa daily", "place": CIRCLE, "budget": 100000, "days": 3}
    assert client.post("/business/ads/easy", headers=riya, json=b).status_code == 404      # the business form first
    business(client, admin, riya); pic = client.get("/business/ads/options", headers=riya).json()
    assert pic["on"]["easy"] is True and pic["on"]["hold"] is False and pic["radius"] == {"enabled": True, "minKm": 1, "maxKm": 20} and pic["cpm"] > 0
    r = client.post("/business/ads/easy", headers=riya, json=b); assert r.status_code == 200, r.text
    c, q = r.json()["campaign"], r.json()["quote"]
    assert c["status"] == "draft" and c["targeting"]["radius"]["km"] == 3 and q["budget"] == 100000 and len(q["problems"]) == 1 and "PIN codes" in q["problems"][0] and q["days"] >= 3
    img = upload(client, riya); r = client.post("/business/ads/easy", headers=riya, json={**b, "photo": f"/media/{img}.png", "place": {"pins": ["600001", "600002"]}}); assert r.status_code == 200, r.text
    k = r.json()["campaign"]; assert k["targeting"]["zone"]["pins"] == ["600001", "600002"]
    cr = client.get(f"/business/campaigns/{k['id']}/creatives", headers=riya).json()["creatives"]
    assert [(x["format"], x["title"], x["status"]) for x in cr] == [("click_to_chat", "Fresh dosa daily", "pending")]
    r = client.post("/business/ads/easy", headers=riya, json={**b, "photo": f"/media/{img}.png", "url": "https://dosa.example"}).json()["campaign"]["id"]
    cr = client.get(f"/business/campaigns/{r}/creatives", headers=riya).json()["creatives"]; assert [(x["format"], x["url"]) for x in cr] == [("image", "https://dosa.example")]
    gone = client.delete(f"/business/campaigns/{r}", headers=riya); assert gone.status_code == 200                # going back and starting again leaves no second draft
    # refused, and nothing is left behind
    n = len(client.get("/business/campaigns", headers=riya).json())
    for bad in ({"line": "Dosa"}, {"place": {}}, {"place": {**CIRCLE, "pins": ["600001"]}}, {"place": {**CIRCLE, "km": 50}}, {"budget": 100}, {"category": "casino"}, {"photo": "/media/nobodys.png"}):
        assert client.post("/business/ads/easy", headers=riya, json={**b, **bad}).status_code == 400, bad
    assert len(client.get("/business/campaigns", headers=riya).json()) == n
    # a review that took two days doesn't eat the three days paid for
    fund(client, riya, 300000); now = M.now_ms(); change(k["id"], start_at=now - 2 * DAY, end_at=now + DAY)
    assert client.post(f"/business/campaigns/{k['id']}/submit", headers=riya).status_code == 200
    x = staff(client, admin, k["id"], "approve").json(); assert x["endAt"] - x["startAt"] == 3 * DAY and x["startAt"] >= now

def test_the_admin_closes_the_app_or_the_website(client, admin, riya, sw):
    on(client, admin, shop={"app": False}); sw("adsEasy"); ask = lambda p: client.get("/business/ads/options", headers={**riya, "X-Platform": p}).json()["on"]["easy"]
    business(client, admin, riya); assert (ask("android"), ask("ios"), ask("web")) == (False, False, True)
    for bad in ({"app": 1}, {"minPeople": 999}, {"holdsPerDay": 0}, {"other": 1}, []): assert client.put("/admin/ads/policy", json={"shop": bad}, headers=admin).status_code == 400, bad
    assert client.get("/admin/ads/policy", headers=admin).json()["shop"] == {**SH.DEFAULTS, "app": False}

def test_hold_and_run_again_keep_or_add(client, riya, run, sw):
    sw("adsHold"); c = run(); cid, end = c["id"], c["endAt"]
    h = act(client, riya, cid, "hold"); assert h.status_code == 200 and h.json()["status"] == "paused" and h.json()["state"]["key"] == "held" and h.json()["state"]["by"] == "you"
    kv(cid, at=M.now_ms() - 2 * DAY); change(cid, start_at=M.now_ms() - 3 * DAY)
    r = act(client, riya, cid, "run-again", endDate="add").json(); assert r["status"] == "approved" and r["state"]["key"] == "running" and abs(r["endAt"] - end - 2 * DAY) < 60_000
    act(client, riya, cid, "hold"); kv(cid, at=M.now_ms() - 2 * DAY); end = r["endAt"]
    assert act(client, riya, cid, "run-again", endDate="keep").json()["endAt"] == end
    assert act(client, riya, cid, "run-again", endDate="keep").status_code == 409      # not on hold
    act(client, riya, cid, "hold"); kv(cid, at=M.now_ms() - 400 * DAY); change(cid, start_at=M.now_ms() - 95 * DAY, end_at=M.now_ms() - 90 * DAY)
    assert act(client, riya, cid, "run-again", endDate="keep").status_code == 409      # over: the old end date can't run
    r = act(client, riya, cid, "run-again", endDate="add").json(); assert r["endAt"] - r["startAt"] <= 180 * DAY

def test_until_starts_again_by_itself(client, riya, run, sw):
    sw("adsHold"); c = run(); cid = c["id"]; now = M.now_ms()
    assert act(client, riya, cid, "hold", until=now + HOUR).status_code == 400                       # keep or add?
    assert act(client, riya, cid, "hold", until=now - HOUR, endDate="keep").status_code == 400
    assert act(client, riya, cid, "hold", until=c["endAt"] + HOUR, endDate="keep").status_code == 400 and st(cid) == "approved"
    s = act(client, riya, cid, "hold", until=now + HOUR, endDate="add").json()["state"]; assert s["key"] == "held_until" and s["until"] == now + HOUR
    assert tick() == 0 and st(cid) == "paused"
    kv(cid, until=M.now_ms() - 1, at=M.now_ms() - HOUR); assert tick() == 1 and st(cid) == "approved" and tick() == 0
    with SessionLocal() as db: assert abs(db.get(A.Campaign, cid).end_at - c["endAt"] - HOUR) < 60_000 or db.get(A.Campaign, cid).end_at > c["endAt"]
    assert any("running again" in x for x in told())

def test_a_gate_that_says_no_keeps_it_on_hold_and_says_why(client, admin, riya, run, sw):
    sw("adsHold"); cid = run()["id"]; assert act(client, riya, cid, "hold", until=M.now_ms() + HOUR, endDate="keep").status_code == 200
    kv(cid, until=M.now_ms() - 1); client.put("/admin/money/settings", json={"money": True, "ads": False, "reason": "test stop"}, headers=admin)
    assert tick() == 0 and st(cid) == "paused" and "until" not in kv(cid) and any("still on hold" in x for x in told()) and tick() == 0

def test_switched_off_it_never_starts_by_itself(client, riya, run, sw):
    sw("adsHold"); cid = run()["id"]; act(client, riya, cid, "hold", until=M.now_ms() + HOUR, endDate="keep"); kv(cid, until=M.now_ms() - 1)
    sw("adsHold", value=False); assert tick() == 0 and st(cid) == "paused"
    sw("adsHold"); assert tick() == 0 and st(cid) == "paused"                                         # nor long after, when it is ON again

def test_staffs_hold_needs_a_reason_and_is_staffs_to_end(client, admin, riya, run, sw):
    sw("adsHold"); cid = run()["id"]; act(client, riya, cid, "hold", until=M.now_ms() + HOUR, endDate="keep")
    say = lambda note: client.post(f"/admin/campaigns/{cid}/review", json={"action": "pause", "note": note}, headers=admin)
    assert say(" ").status_code == 400 and say("Wrong price in the picture").status_code == 200 and "until" not in kv(cid)
    for what, b in (("hold", {}), ("run-again", {"endDate": "keep"}), ("resume", {})): assert act(client, riya, cid, what, **b).status_code == 403, what
    s = client.get("/business/campaigns", headers=riya).json()[0]["state"]; assert s["key"] == "stopped" and s["reason"] == "Wrong price in the picture"
    kv(cid, until=M.now_ms() - 1); assert tick() == 0 and st(cid) == "paused"

def test_holds_a_day_and_two_at_once(client, admin, riya, run, sw):
    sw("adsHold"); client.put("/admin/ads/policy", json={"shop": {"holdsPerDay": 2}}, headers=admin); cid = run()["id"]; got = []
    ts = [threading.Thread(target=lambda: got.append(act(client, riya, cid, "hold").status_code)) for _ in range(4)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert sorted(got) == [200, 200, 409, 409] and st(cid) == "paused" and kv(cid)["from"] == "approved"
    assert act(client, riya, cid, "run-again", endDate="keep").status_code == 200 and act(client, riya, cid, "hold").status_code == 409

def test_only_its_own_business(client, riya, run, sw):
    from tests.conftest import login
    sw("adsHold"); cid = run()["id"]; assert act(client, login(client, "u4@demo.vibeloop.app"), cid, "hold").status_code in (403, 404) and st(cid) == "approved"

def test_an_easy_ad_reaches_its_pin_codes_only_and_stops_on_hold(client, admin, riya, sw):
    from tests.conftest import login
    on(client, admin); sw("adsEasy", "adsHold"); business(client, admin, riya); fund(client, riya, 300000)
    with SessionLocal() as db:
        for u in db.query(M.User).filter(M.User.email.in_(["u4@demo.vibeloop.app", "u5@demo.vibeloop.app"])):
            u.profile = {**(u.profile or {}), "country": "IN", "pin": "600001" if u.email.startswith("u4") else "110001"}; u.state = "TN" if u.email.startswith("u4") else "DL"
        db.commit()
    cid = client.post("/business/ads/easy", headers=riya, json={"line": "Fresh dosa daily", "place": {"pins": ["600001"]}, "budget": 100000, "days": 3}).json()["campaign"]["id"]
    client.post(f"/business/campaigns/{cid}/submit", headers=riya); state = lambda: client.get("/business/campaigns", headers=riya).json()[0]["state"]["key"]
    seen = lambda who: (client.get("/ads/slot?place=feed", headers=login(client, f"{who}@demo.vibeloop.app")).json()["ad"] or {}).get("campaignId")
    assert staff(client, admin, cid, "approve").status_code == 200 and state() == "review" and seen("u4") is None
    cr = client.get(f"/business/campaigns/{cid}/creatives", headers=riya).json()["creatives"][0]["id"]
    r = client.post(f"/admin/ads/creatives/{cr}/review", json={"action": "approve"}, headers=admin); assert r.status_code == 200, r.text
    assert state() == "running" and seen("u4") == cid and seen("u5") is None
    act(client, riya, cid, "hold"); assert seen("u4") is None
    act(client, riya, cid, "run-again", endDate="add"); assert seen("u4") == cid

def test_the_same_try_sent_again_is_one_draft(client, admin, riya, sw):
    on(client, admin, radius={"enabled": True, "minKm": 1, "maxKm": 20}); sw("adsEasy"); business(client, admin, riya)
    n = lambda: len(client.get("/business/campaigns", headers=riya).json()); was = n()
    b = {"line": "Fresh dosa daily", "place": CIRCLE, "budget": 100000, "days": 3, "key": "try-easy-0001"}; got = [client.post("/business/ads/easy", headers=riya, json=b) for _ in range(2)]
    assert [r.status_code for r in got] == [200, 200] and got[0].json()["campaign"]["id"] == got[1].json()["campaign"]["id"] and got[1].json()["quote"]["budget"] == 100000 and n() == was + 1
    now = M.now_ms(); c = {"name": "Tea week", "type": "profile_promotion", "budget": 100000, "startAt": now + HOUR, "endAt": now + 3 * DAY, "placements": ["feed"], "key": "try-long-0001"}
    out = []; ts = [threading.Thread(target=lambda: out.append(client.post("/business/campaigns", headers=riya, json=c))) for _ in range(3)]; [t.start() for t in ts]; [t.join() for t in ts]      # three at the same moment
    assert [r.status_code for r in out] == [200] * 3 and len({r.json()["id"] for r in out}) == 1 and n() == was + 2
    cid = out[0].json()["id"]; gone = client.delete(f"/business/campaigns/{cid}", headers=riya); again = client.post("/business/campaigns", headers=riya, json=c)
    assert gone.status_code == 200 and again.json()["id"] != cid      # the draft was thrown away: a new one
    assert client.post("/business/campaigns", headers=riya, json={**c, "key": "no spaces!"}).status_code == 422
    assert client.post("/business/campaigns", headers=riya, json={**c, "key": None}).json()["id"] != client.post("/business/campaigns", headers=riya, json={**c, "key": None}).json()["id"]
