"""Next phase ads (next_ads.py): every part sits out while its switch is OFF; on, each narrows or orders only as written."""
from app import models as M
from app import models_ads as A
from app import next_ads as NA
from app.config_resolver import BASE
from app.db import SessionLocal
from app.activity import today
from tests.conftest import login
from tests.test_trust_safety import cfg

KEYS = ("electionSafe", "weatherAds", "regionalAdPacks", "districtAds", "budgetGuard", "festivalBooster", "footfallAds")


def _setup():
    with SessionLocal() as db:
        if not db.get(A.Advertiser, "na_a"):
            db.add(A.Advertiser(id="na_a", owner_id="usr_riya", business_name="B", email="b@e.com", category="food", status="verified")); db.flush()
            db.add(A.Campaign(id="na_c", advertiser_id="na_a", name="c", placements=["feed"], targeting={}, creative={}, budget=10_000, start_at=0, end_at=M.now_ms() + 9_999_999, status="active"))
        db.commit()


def test_off_by_default_and_each_rule_when_on(client, admin, riya, monkeypatch):
    _setup(); now = M.now_ms(); d = today(now)
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.state = "TN"; c = db.get(A.Campaign, "na_c")
        db.merge(M.KV(ns="adv_kind", key="na_a", value={"kind": "political"}))
        db.merge(M.KV(ns=NA.OWN, key="na_c", value={"weather": "rain", "pack": "south", "districts": ["Chennai"], "guardPct": 10, "festivalBoost": True}))
        db.merge(M.KV(ns=NA.NS, key="cfg", value={"elections": [{"state": "TN", "from": d, "to": d, "source": "ECI"}], "weather": {"TN": "rain"}, "packs": [{"id": "south", "states": ["TN"], "langs": []}], "festivalFactor": 1.4}))
        db.commit()
        assert all(BASE["features"][k] is False for k in KEYS)
        assert NA.keep(db, u, c, now) is None and NA.boost(db, u, c, now) == 1.0      # every switch OFF: nothing changes
    cfg(client, admin, {"features": {k: True for k in KEYS}})
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); c = db.get(A.Campaign, "na_c")
        assert NA.keep(db, u, c, now) == "electionQuiet"
        db.merge(M.KV(ns="adv_kind", key="na_a", value={"kind": "business"})); db.flush()
        assert NA.keep(db, u, c, now) == "district"          # weather and pack match; Riya's district is not Chennai
        u.profile = {**(u.profile or {}), "district": "Chennai"}; db.flush()
        assert NA.keep(db, u, c, now) is None
        db.add(A.AdEvent(campaign_id="na_c", user_id="usr_riya", kind="impression", dedupe="na-x", cost=1_000, day=d)); db.flush()
        assert NA.keep(db, u, c, now) == "budgetGuard"       # 10 % of 10,000 spent today
        u.state = "KA"; db.flush()
        assert NA.keep(db, u, c, now) == "weather"
        db.rollback()


def test_admin_and_owner_routes(client, admin, riya, monkeypatch):
    _setup(); cfg(client, admin, {"features": {k: True for k in KEYS}})
    bad = client.put("/admin/ads/next", headers=admin, json={"weather": {"ZZ": "rain"}, "reason": "test"})
    assert bad.status_code == 400
    ok = client.put("/admin/ads/next", headers=admin, json={"weather": {"tn": "rain"}, "packs": [{"id": "south", "name": "South", "states": ["TN"], "langs": ["ta"]}], "reason": "test"})
    assert ok.status_code == 200 and ok.json()["weather"] == {"TN": "rain"}
    assert client.put("/business/campaigns/na_c/next", headers=riya, json={"pack": "nope"}).status_code == 400
    r = client.put("/business/campaigns/na_c/next", headers=riya, json={"pack": "south", "guardPct": 50})
    assert r.status_code == 200 and r.json()["pack"] == "south" and r.json()["guardPct"] == 50
    other = login(client, "u1@demo.vibeloop.app")
    assert client.get("/business/campaigns/na_c/next", headers=other).status_code == 404       # only the advertiser's owner
    f = client.get("/business/campaigns/na_c/footfall", headers=riya)
    assert f.status_code == 200 and set(f.json()) == {"clicked", "ordered", "stores", "days"}
    assert [p["id"] for p in client.get("/ads/packs", headers=riya).json()["items"]] == ["south"]


def test_website_slots(client, admin):
    from tests.test_trust_safety import cfg
    assert client.get("/ads/web/web_watch").json() == {"ad": None}
    cfg(client, admin, {"features": {"webAds": True}})
    assert client.get("/ads/web/web_watch").json() == {"ad": None}          # slot still OFF
    r = client.put("/admin/ads/web", headers=admin, json={"slots": {"web_watch": True}, "reason": "test slot"})
    assert r.status_code == 200 and r.json()["slots"]["web_watch"] is True
    assert client.put("/admin/ads/web", headers=admin, json={"slots": {"chats": True}, "reason": "bad"}).status_code == 400
    assert client.get("/ads/web/web_watch").json()["ad"] is None            # nothing running
    assert client.post("/ads/web/web_watch/x/event", json={"type": "click", "token": "bad"}).json() == {"counted": False}


def _on_the_website(client, admin, **own):
    """A business with money and one running campaign that asked for the videos page of the website."""
    _setup(); cfg(client, admin, {"features": {"webAds": True, "ads": True, "money": True}})
    assert client.put("/admin/ads/web", headers=admin, json={"slots": {"web_watch": True}, "reason": "test slot"}).status_code == 200
    with SessionLocal() as db:
        if not db.get(A.Campaign, "na_w"):
            db.add(A.AdWalletEntry(advertiser_id="na_a", kind="topup", amount=100_000, idem="na-web-money"))
            db.add(A.Campaign(id="na_w", advertiser_id="na_a", name="Plan B for Diwali", placements=["feed"], targeting={"countries": ["IN"]}, creative={"title": "Fresh cakes", "body": "Every morning", "cta": "Shop now", "url": "https://cakes.example/today"},
                              budget=10_000, pricing="cpm", start_at=0, end_at=M.now_ms() + 9_999_999, status="active")); db.flush()
        c = db.get(A.Campaign, "na_w"); c.spent, c.pricing, c.status, c.targeting, c.daily_cap = 0, "cpm", "active", {"countries": ["IN"]}, None
        c.creative = {"title": "Fresh cakes", "body": "Every morning", "cta": "Shop now", "url": "https://cakes.example/today"}
        db.merge(M.KV(ns=NA.OWN, key="na_w", value={"webSlots": ["web_watch"], **own})); db.commit()


def _shown(client): return client.get("/ads/web/web_watch").json()["ad"]


def _change(**new):
    with SessionLocal() as db:
        c = db.get(A.Campaign, "na_w")
        for k, v in new.items(): setattr(c, k, v)
        db.commit()


def test_a_website_ad_says_who_paid_and_never_the_campaigns_own_name(client, admin):
    _on_the_website(client, admin); ad = _shown(client)
    assert (ad["title"], ad["sponsor"], ad["label"], ad["cta"], ad["url"]) == ("Fresh cakes", "B", "Sponsored", "Shop now", "https://cakes.example/today") and "Plan B" not in str(ad)
    _change(creative={"body": "Every morning", "mediaUrl": "https://elsewhere.example/a.jpg", "cta": "Call now", "url": "tel:+910000000000"}); ad = _shown(client)
    assert ad["title"] == "B" and ad["mediaUrl"] == "" and ad["cta"] == ad["url"] == ""      # no picture from another address, no button a website can't keep
    _change(creative={}); assert _shown(client) is None      # no words, no picture: nothing, not the campaign's name


def test_a_website_ad_follows_the_rules_of_the_app(client, admin, riya):
    """Money over, a day that is full, an ad for some people only, an adult category, a stop: it rests on the website too."""
    _on_the_website(client, admin); assert _shown(client)
    for t in ({"interests": ["Food"]}, {"cities": ["Salem"]}, {"zone": {"states": ["TN"], "strict": True}}, {"age": {"min": 25, "max": 40}}, {"gender": "female"}, {"langs": ["ta"]}, {"category": "alcohol"}, {"adultsOnly": True}, {"radius": {"lat": 12.1, "lng": 78.1, "km": 5}}):
        _change(targeting=t); assert _shown(client) is None, t
    _change(targeting={"countries": ["IN"]}); assert _shown(client)
    for new, back in (({"spent": 10_000}, {"spent": 0}), ({"status": "paused"}, {"status": "active"}), ({"pricing": "free"}, {"pricing": "cpm"}), ({"end_at": 1}, {"end_at": M.now_ms() + 9_999_999}), ({"start_at": M.now_ms() + 9_999_999}, {"start_at": 0})):
        _change(**new); assert _shown(client) is None, new
        _change(**back); assert _shown(client), back
    _change(pricing="fixed", spent=10_000); assert _shown(client)      # paid whole at the start: it runs to its last day
    _change(pricing="cpm", spent=0)
    with SessionLocal() as db: db.add(A.AdWalletEntry(advertiser_id="na_a", kind="spend", amount=-100_000, idem="na-web-empty")); db.commit()
    assert _shown(client) is None      # nothing left to spend
    with SessionLocal() as db: db.add(A.AdWalletEntry(advertiser_id="na_a", kind="topup", amount=100_000, idem="na-web-again")); db.commit()
    assert _shown(client)
    cfg(client, admin, {"features": {"webAds": True, "money": True, "ads": False}}); assert _shown(client) is None      # paid ads are closed
    cfg(client, admin, {"features": {"webAds": True, "money": True, "ads": True}}); assert _shown(client)
    _on_the_website(client, admin, districts=["Salem"]); assert _shown(client) is None      # the business's own rule: some districts only
    r = client.get("/business/campaigns/na_w/next", headers=riya).json(); assert r["webFits"] is False and r["webOpen"]["web_watch"] is True


def test_a_website_ad_shows_an_approved_version_inside_its_dates(client, admin):
    from app.routes_ad_creatives import AdCreative
    _on_the_website(client, admin); now = M.now_ms()
    with SessionLocal() as db: db.merge(AdCreative(id="na_v1", campaign_id="na_w", advertiser_id="na_a", format="text", title="Plum cake", body="Till Sunday", cta="Order now", url="https://cakes.example/plum", status="pending")); db.commit()
    assert _shown(client) is None      # versions, and none is approved
    def version(**new):
        with SessionLocal() as db:
            x = db.get(AdCreative, "na_v1")
            for k, v in new.items(): setattr(x, k, v)
            db.commit()
    version(status="approved"); ad = _shown(client); assert (ad["title"], ad["body"], ad["cta"], ad["url"]) == ("Plum cake", "Till Sunday", "Order now", "https://cakes.example/plum")
    version(lead_form={"dates": {"until": now - 1}}); assert _shown(client) is None
    version(lead_form={"dates": {"from": now - 1, "until": now + 9_999_999}}); assert _shown(client)
    version(format="lead_form"); assert _shown(client) is None      # a form needs the app
    with SessionLocal() as db: db.delete(db.get(AdCreative, "na_v1")); db.commit()


def test_a_website_ad_is_counted_once_for_a_visitor_and_never_charged(client, admin, riya):
    _on_the_website(client, admin); ad = _shown(client); say = lambda k, to="/_site/ad", **x: client.post(to, json={"slot": "web_watch", "id": ad["id"], "type": k, "token": ad["token"], **x}).json()["counted"]
    assert say("click") is False      # nobody taps what was not seen
    assert say("impression") is True and say("impression") is False and say("impression", "/ads/web/event") is False      # one visitor, one hour
    assert say("click") is True and say("click", token="0" * 24) is False
    r = client.get("/business/campaigns/na_w/web", headers=riya).json(); one = next(x for x in r["slots"] if x["slot"] == "web_watch")
    assert (one["impressions"], one["clicks"], r["charged"]) == (1, 1, False)
    with SessionLocal() as db: assert db.get(A.Campaign, "na_w").spent == 0 and not db.query(A.AdEvent).filter(A.AdEvent.campaign_id == "na_w").count()


def test_a_campaign_rests_when_clicks_cost_too_much(client, admin, riya, monkeypatch):
    _setup(); cfg(client, admin, {"features": {"budgetGuard": True}}); now = M.now_ms(); d = today(now)
    r = client.put("/business/campaigns/na_c/next", headers=riya, json={"stopCpc": 100}); assert r.status_code == 200 and r.json()["resting"] is None
    assert client.put("/business/campaigns/na_c/next", headers=riya, json={"stopCpc": 5}).status_code == 422
    with SessionLocal() as db:
        c, o = db.get(A.Campaign, "na_c"), {"stopCpc": 100}
        def ev(k, kind, cost): db.add(A.AdEvent(campaign_id="na_c", user_id="usr_riya", kind=kind, dedupe=k, cost=cost, day=d)); db.flush()
        ev("cg-1", "impression", 499); assert NA.resting(db, c, o, d) is None                # not enough spent to judge
        ev("cg-2", "impression", 1); assert NA.resting(db, c, o, d) == "costGuard"          # 500 paise and no click
        [ev(f"cg-c{i}", "click", 0) for i in range(5)]; assert NA.resting(db, c, o, d) is None     # 5 clicks: exactly the most
        ev("cg-3", "impression", 1); assert NA.resting(db, c, o, d) == "costGuard"; db.rollback()
