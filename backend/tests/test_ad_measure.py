import hashlib
import pytest
from app.db import SessionLocal
from app import models as M
from app import models_ads as A
from app.routes_money import mark_paid
from app import routes_ad_measure as ME
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")   # who buys and sells here is an adult; the seed's people have no date

DAY = 86_400_000


@pytest.fixture(autouse=True)
def fake_provider(monkeypatch):
    from app.providers import razorpay
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/x"})

def setup(c, admin, h):
    c.put("/admin/money/settings", json={"money": True, "ads": True, "reason": "test setup"}, headers=admin)
    c.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_test_x", "keySecret": "s", "webhookSecret": "w"}}, headers=admin)
    c.put("/admin/ads/policy", json={"maxPerUserDay": 50, "maxPerSession": 20}, headers=admin)
    a = c.post("/business/account", json={"businessName": "Dosa Corner", "email": "a@b.co", "category": "food"}, headers=h).json()
    c.post(f"/admin/advertisers/{a['id']}/verify", json={"status": "verified"}, headers=admin)
    o = c.post("/business/wallet/topup", json={"amount": 500000}, headers=h).json()
    db = SessionLocal(); mark_paid(db, o["orderId"], "razorpay"); db.commit(); db.close()
    return a

def campaign(c, admin, h, name="Camp"):
    pid = c.post("/posts", json={"kind": "thought", "text": "ad"}, headers=h).json()["id"]
    now = M.now_ms()
    cp = c.post("/business/campaigns", json={"name": name, "postId": pid, "budget": 100000, "startAt": now - 1000, "endAt": now + 7 * DAY,
                                             "creative": {"url": "https://dosa.example.in/menu"}}, headers=h).json()
    c.post(f"/business/campaigns/{cp['id']}/submit", headers=h); c.post(f"/admin/campaigns/{cp['id']}/review", json={"action": "approve"}, headers=admin)
    return cp

def see(c, v, cp, click=False):
    c.put("/me/ad-preferences", json={"personalized": True}, headers=v)   # refused for a teen
    s = c.get("/ads/slot?place=feed", headers=v).json()["ad"]
    assert s and s["campaignId"] == cp["id"]
    c.post(f"/ads/campaigns/{cp['id']}/event", json={"type": "impression", "token": s["token"]}, headers=v)
    if click: c.post(f"/ads/campaigns/{cp['id']}/event", json={"type": "click", "token": s["token"]}, headers=v)
    return s


def test_api_conversions_click_view_attribution_and_report(client, admin, riya):
    a = setup(client, admin, riya); cp = campaign(client, admin, riya)
    k = client.post("/business/measure/keys", headers=riya).json()
    v5, v6 = login(client, "u5@demo.vibeloop.app"), login(client, "u6@demo.vibeloop.app")
    see(client, v5, cp, click=True); see(client, v6, cp)
    land = client.get(f"/ads/campaigns/{cp['id']}/landing", headers=v5).json()["url"]
    assert land.startswith("https://dosa.example.in/menu?vlclid=")
    clid = land.split("vlclid=")[1]
    db = SessionLocal(); e6 = db.get(M.User, "u6").email; db.close()
    h6 = hashlib.sha256(e6.strip().lower().encode()).hexdigest()
    body = {"events": [{"event": "purchase", "eventId": "o-1", "value": 25000, "vlclid": clid},
                       {"event": "purchase", "eventId": "o-2", "value": 15000, "emailSha256": h6},
                       {"event": "purchase", "eventId": "o-3", "value": 999},
                       {"event": "teleport", "eventId": "o-4"}]}
    assert client.post("/measure/conversions", json=body, headers={"X-VL-Key": "nope"}).status_code == 401
    r = client.post("/measure/conversions", json=body, headers={"X-VL-Key": k["apiKey"]}).json()
    assert [x["status"] for x in r["results"]] == ["accepted", "accepted", "accepted", "rejected"] and all(set(x) <= {"eventId", "status", "reason"} for x in r["results"])   # taken or not; never whom it found
    db = SessionLocal(); assert {c.event_id: c.attribution for c in db.query(ME.AdConversion)} == {"o-1": "click", "o-2": "view", "o-3": "none"}; db.close()
    assert client.post("/measure/conversions", json={"events": body["events"][:1]}, headers={"X-VL-Key": k["apiKey"]}).json()["results"][0]["status"] == "duplicate"
    rep = client.get(f"/business/campaigns/{cp['id']}/measurement", headers=riya).json()
    assert rep["reach"] == 2 and rep["frequency"] == 1.0 and rep["conversionsByMonth"] == [] and not {"conversions", "value", "roas", "cpa", "byAttribution", "byEvent"} & set(rep)
    old = client.post("/business/measure/keys", headers=riya).json()  # rotate: previous key dies
    assert client.post("/measure/conversions", json=body, headers={"X-VL-Key": k["apiKey"]}).status_code == 401 and old["pixelId"] == k["pixelId"]


def test_pixel_app_events_and_teens_never_matched(client, admin, riya):
    a = setup(client, admin, riya); cp = campaign(client, admin, riya)
    k = client.post("/business/measure/keys", headers=riya).json()
    db = SessionLocal(); t = db.get(M.User, "u6"); t.profile = {**(t.profile or {}), "teen": True}; db.commit(); db.close()
    teen = login(client, "u6@demo.vibeloop.app")
    see(client, teen, cp, click=True)
    assert "vlclid" not in client.get(f"/ads/campaigns/{cp['id']}/landing", headers=teen).json()["url"]
    r = client.post("/ads/app-events", json={"advertiserId": a["id"], "event": "purchase", "eventId": "t1", "value": 500}, headers=teen).json()
    assert r["status"] == "accepted" and "attribution" not in r
    db = SessionLocal(); cv = db.query(ME.AdConversion).filter_by(source="app").one(); assert cv.user_id is None and "u6" not in cv.event_id; db.close()
    v = login(client, "u5@demo.vibeloop.app"); see(client, v, cp, click=True)
    clid = client.get(f"/ads/campaigns/{cp['id']}/landing", headers=v).json()["url"].split("vlclid=")[1]
    px = client.get(f"/measure/px.gif?p={k['pixelId']}&e=signup&eid=px-1&vlclid={clid}")
    assert px.status_code == 200 and px.headers["content-type"] == "image/gif"
    forged = clid[:-3] + "abc"
    client.get(f"/measure/px.gif?p={k['pixelId']}&e=signup&eid=px-2&vlclid={forged}")
    db = SessionLocal()
    assert db.query(ME.AdConversion).filter_by(event_id="px-1").one().attribution == "click"
    assert db.query(ME.AdConversion).filter_by(event_id="px-2").one().user_id is None
    db.close()


@pytest.fixture
def reports(monkeypatch):
    from app.cache import cache
    from app.config_resolver import BASE
    for k in ("adNumbersFloor", "adworks.abTests", "adworks.audienceReport"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); yield; cache.clear()

def test_ab_test_splits_viewers_and_reports(client, admin, riya, reports):
    setup(client, admin, riya)
    c1, c2 = campaign(client, admin, riya, "Arm A"), campaign(client, admin, riya, "Arm B")
    x = client.post("/business/experiments", json={"name": "Menu vs offer", "campaignIds": [c1["id"], c2["id"]], "metric": "click"}, headers=riya).json()
    assert client.post("/business/experiments", json={"name": "dup", "campaignIds": [c1["id"], c2["id"]]}, headers=riya).status_code == 409
    db = SessionLocal(); xe = db.get(ME.AdExperiment, x["id"]); db.close()
    for uid in ("u5", "u6"):
        v = login(client, f"{uid}@demo.vibeloop.app")
        for _ in range(3):
            s = client.get("/ads/slot?place=feed", headers=v).json()["ad"]
            assert s["campaignId"] == ME.arm_of(xe, uid)  # always the same arm
    rep = client.get("/business/experiments", headers=riya).json()["experiments"][0]
    assert [a["campaignId"] for a in rep["arms"]] == [c1["id"], c2["id"]] and rep["status"] == "running"
    assert client.post(f"/business/experiments/{x['id']}/end", headers=riya).json()["status"] == "ended"


def test_audience_k_anonymity_and_ad_library(client, admin, riya, monkeypatch, reports):
    from app.cache import cache
    setup(client, admin, riya); cp = campaign(client, admin, riya)
    see(client, login(client, "u5@demo.vibeloop.app"), cp)
    au = client.get(f"/business/campaigns/{cp['id']}/audience", headers=riya).json()
    assert au["reach"] == "<50" and au["byCountry"] == {}      # the report needs the floor of 50 (adNumbersFloor)
    assert client.get(f"/business/campaigns/{cp['id']}/audience", headers=login(client, "u4@demo.vibeloop.app")).status_code in (403, 404)
    assert client.get("/ads/library", headers=riya).status_code == 404
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "adworks.adLibrary", True); cache.clear()
    lib = client.get("/ads/library?q=dosa", headers=login(client, "u4@demo.vibeloop.app")).json()["ads"]
    assert lib[0]["sponsor"] == "Dosa Corner" and lib[0]["running"] and lib[0]["spendRange"].startswith("₹0") and "spent" not in lib[0]
    assert client.get("/ads/library?q=nothing-like-this", headers=riya).json()["ads"] == []
    get = lambda h=riya, **k: client.get("/ads/library", params=k, headers=h).json(); see_ = lambda **t: _set(cp["id"], targeting=t)
    assert get(q="%")["ads"] == [] and get(q=cp["name"])["ads"] == []      # a % is a letter; only the business's name is searched
    two = campaign(client, admin, riya, "Second"); assert len(get()["ads"]) == 1      # not shown to anybody yet
    _set(two["id"], impressions=5, status="active"); a = get(limit=1); b = get(limit=1, before=a["next"]); assert {x["ads"][0]["campaignId"] for x in (a, b)} == {cp["id"], two["id"]} and b["next"] is None
    with SessionLocal() as db: x = db.get(M.User, "usr_riya"); x.profile = {k: v for k, v in (x.profile or {}).items() if k != "birthDate"}; db.commit()
    for t in ({"adultsOnly": True}, {"category": "alcohol"}, {"category": "gambling"}): see_(**t); assert cp["id"] not in [x["campaignId"] for x in get()["ads"]], t
    # gap L1552: the same library signed out, only while adworks.adLibraryPublic is on too; adults-only and restricted ones never show there
    see_()
    assert client.get("/public/ads/library").status_code == 404
    monkeypatch.setitem(BASE["features"], "adworks.adLibraryPublic", True); cache.clear()
    pub = client.get("/public/ads/library").json()["ads"]; assert cp["id"] in [x["campaignId"] for x in pub]
    for t in ({"adultsOnly": True}, {"category": "alcohol"}): see_(**t); assert cp["id"] not in [x["campaignId"] for x in client.get("/public/ads/library").json()["ads"]], t
    see_(); h = client.get("/_site/ad-library").text; assert "Paid for by" in h and "Dosa Corner" in h
    monkeypatch.setitem(BASE["features"], "adworks.adLibrary", False); cache.clear(); assert client.get("/public/ads/library").status_code == 404
    assert client.get("/_site/ad-library").status_code == 404

def _set(cid, **k):
    from app import models_ads as A
    with SessionLocal() as db:
        c = db.get(A.Campaign, cid)
        for f, v in k.items(): setattr(c, f, v)
        db.commit()


@pytest.fixture(autouse=True)
def _admin_personalization_on(monkeypatch):
    """R32 (1 Dec): personalised ads are the admin's switch, OFF by default (tests/test_personalized_admin_only.py).
    These cases test the per-person rules that apply once the admin has it on."""
    from app import ads_auction
    monkeypatch.setattr(ads_auction, "admin_personalization_on", lambda db=None: True)


def test_test_events_are_shown_to_the_business_and_never_counted(client, admin, riya):
    from app.config_resolver import BASE
    from tests.test_public_discover import put
    a = setup(client, admin, riya); cp = campaign(client, admin, riya); k = client.post("/business/measure/keys", headers=riya).json(); H = {"X-VL-Key": k["apiKey"]}
    v5 = login(client, "u5@demo.vibeloop.app"); see(client, v5, cp, click=True); clid = client.get(f"/ads/campaigns/{cp['id']}/landing", headers=v5).json()["url"].split("vlclid=")[1]
    ev = [{"event": "purchase", "eventId": "vltest_1", "value": 100, "vlclid": clid}, {"event": "teleport", "eventId": "vltest_2"}, {"event": "app_install", "eventId": "vltest_3", "vlclid": "x"}]
    n = lambda: _all(a["id"])      # noqa: E731
    assert "tests" not in client.get("/business/measure", headers=riya).json()      # OFF
    put(client, admin, **{k: True for k in ("adsManager", "adworks.measure", "adworks.testEvents") if k in BASE["features"]}); before = n()
    r = client.post("/measure/conversions", json={"events": ev}, headers=H).json()
    assert [x["status"] for x in r["results"]] == ["test", "rejected", "test"] and r["accepted"] == 0
    client.get("/measure/px.gif", params={"p": k["pixelId"], "e": "lead", "eid": "vltest_4"})
    t = client.get("/business/measure", headers=riya).json()["tests"]
    assert [(x["eventId"], x["click"], x["problem"]) for x in t] == [("vltest_4", None, None), ("vltest_3", False, None), ("vltest_2", None, "unknown event"), ("vltest_1", True, None)]
    assert n() == before and "u5" not in str(t)
    for i in range(25): client.get("/measure/px.gif", params={"p": k["pixelId"], "e": "lead", "eid": f"vltest_x{i}"})
    assert len(client.get("/business/measure", headers=riya).json()["tests"]) <= 20

def _all(adv):
    with SessionLocal() as db: return [c.id for c in db.query(ME.AdConversion).filter(ME.AdConversion.advertiser_id == adv)]
