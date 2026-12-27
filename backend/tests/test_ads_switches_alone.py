"""Each switch of the ads group and of the lead forms by itself: with every other one ON and this one OFF nothing of it is there, with only this one ON it
works, and a person it isn't for is refused. test_next_ads, test_ads_plus, test_marketing_plus and test_leads_next turn them all on together."""
import datetime as dt
import pytest
from app import marketing_plus as MK, models as M, models_ads as A, next_ads as NA
from app.ads_plus import KEYS as PLUS, NS as PNS
from app.ad_tools import CHECKS
from app.activity import today
from app.db import SessionLocal
from app.leads_next import KEYS as LEADS
from app.routes_leadforms import LeadResponse
from tests.conftest import login
from tests.test_lead_forms import person, setup as form
from tests.test_next_ads import KEYS as NEXT, _setup
from tests.test_trust_safety import cfg
pytestmark = pytest.mark.usefixtures("dated")
STORED = {"webSlotPrices"}      # a price list for later: the admin can fill it in, nothing asks for the switch yet
IST = dt.timezone(dt.timedelta(hours=5, minutes=30)); C, D = "/business/campaigns/na_c", 86_400_000


class X:
    """One switch's test: the campaign na_c is riya's, na_r is another business (of u5), u4 has no business."""
    def __init__(self, client, admin, riya):
        _setup(); self.c, self.admin, self.riya, self.now = client, admin, riya, M.now_ms(); self.wrong = login(client, "u4@demo.vibeloop.app")
        with SessionLocal() as db:
            db.add(A.Advertiser(id="na_r", owner_id="u5", business_name="Rival shop", email="r@e.com", category="food", status="verified")); db.flush()
            db.add(A.Campaign(id="na_rc", advertiser_id="na_r", name="r", placements=["feed"], targeting={}, creative={}, budget=10_000, start_at=0, end_at=self.now + 9_999_999, status="active")); db.flush()
            db.add(A.AdEvent(campaign_id="na_c", user_id="usr_riya", kind="impression", dedupe="al-1", cost=2_000, day=today(self.now), at=self.now - 9))
            db.add(A.AdEvent(campaign_id="na_c", user_id="usr_riya", kind="impression", dedupe="al-2", cost=300, day=today(self.now - D), at=self.now - D))
            db.commit()

    def door(self, method, path, good, who=None, **kw):
        """False when closed (404), True when open and right."""
        r = self.c.request(method, path, headers=who or self.riya, **kw)
        if r.status_code == 404: return False
        assert r.status_code == 200, r.text
        assert good(r.json()), r.text; return True

    def rule(self, why, own, seed=None, q=None):
        """Does the campaign sit out for riya, and for this reason only?"""
        with SessionLocal() as db:
            u = db.get(M.User, "usr_riya"); u.state = "TN"
            for k, v in (seed or {}).items(): db.merge(M.KV(ns=k[0], key=k[1], value=v))
            db.merge(M.KV(ns=NA.OWN, key="na_c", value=own)); db.flush(); db.info["slot_query"] = q
            try: got = NA.keep(db, u, db.get(A.Campaign, "na_c"), self.now)
            finally: db.info.pop("slot_query", None); db.rollback()
        assert got in (None, why), got; return got == why

    def factor(self, want, own, now=None, seed=None):
        with SessionLocal() as db:
            for k, v in (seed or {}).items(): db.merge(M.KV(ns=k[0], key=k[1], value=v))
            db.merge(M.KV(ns=NA.OWN, key="na_c", value=own)); db.flush(); got = NA.boost(db, db.get(M.User, "usr_riya"), db.get(A.Campaign, "na_c"), now or self.now); db.rollback()
        assert round(got, 3) in (1.0, want), got; return round(got, 3) == want

    def own_only(self): return [self.c.put(f"{C}/next", headers=self.wrong, json={})]      # the choice belongs to the campaign's own business


def _rival(x):
    with SessionLocal() as db: db.add(A.AdEvent(campaign_id="na_rc", user_id="usr_riya", kind="impression", dedupe="al-r", cost=0, day=today(x.now))); db.commit()
    try: return x.rule("rival", {"rivals": ["na_r"]})
    finally:
        with SessionLocal() as db: db.query(A.AdEvent).filter_by(dedupe="al-r").delete(); db.commit()


def _salary(x):
    at = lambda day: int(dt.datetime(2026, 12, day, 12, tzinfo=IST).timestamp() * 1000)      # noqa: E731
    assert not x.factor(1.1, {"salaryWeek": True}, at(20)); return x.factor(1.1, {"salaryWeek": True}, at(3))      # the first seven days of a month


def _shelf(x):
    with SessionLocal() as db: db.merge(M.KV(ns=NA.OWN, key="na_c", value={"shelfStore": "st_1"})); db.commit()
    return x.c.get(f"{C}/shelf", headers=x.riya).json()["store"] == "st_1"


def _gift(x):
    with SessionLocal() as db:
        if not db.query(A.AdWalletEntry).filter_by(idem="al-money").count(): db.add(A.AdWalletEntry(advertiser_id="na_a", kind="topup", amount=50_000, idem="al-money")); db.commit()
    return x.door("POST", "/business/ads/gifts", lambda r: r["status"] == "waiting", json={"to": "na_r", "amount": 500})


def _gift_wrong(x):
    gid = x.c.get("/admin/ads/gifts", headers=x.admin).json()["items"][0]["id"]
    return [x.c.post(f"/admin/ads/gifts/{gid}", headers=x.riya, json={"yes": True, "reason": "mine"}), x.c.get("/admin/ads/gifts", headers=x.riya)]      # the giver never decides


def _landing(x):
    if not x.door("PUT", f"{C}/landing-page", lambda r: r["title"] == "Diwali box", json={"title": "Diwali box", "body": "Sweets"}): return x.c.get("/landing/na_c").status_code != 404
    return x.c.get("/landing/na_c").json()["label"] == "Sponsored"


def _seo(x):
    """Two businesses, one checked: only that one is in the list."""
    with SessionLocal() as db:
        for i, v in (("na_a", "verified"), ("na_r", "pending")): db.merge(M.KV(ns="org", key=i, value={"verification": {"status": v}, "legal": {}})); db.merge(M.KV(ns="biz_page", key=i, value={"on": True, "about": "Cakes"}))
        db.commit()
    r = x.c.get("/seo/llms.txt"); m = x.c.get("/seo/business-sitemap.xml"); one = x.c.get("/seo/business/na_a.json")
    if r.status_code == 404: assert m.status_code == one.status_code == 404; return False
    assert "/b/na_a" in r.text and "/b/na_r" not in r.text and "/b/na_a" in m.text and one.json()["name"] == "B"; return True


def _daily(x):
    ok = x.door("PUT", "/business/ads/yesterday/daily", lambda r: r["on"] is True, json={"on": True})
    return x.door("POST", "/business/ads/yesterday/hush", lambda r: "₹3.00, 1 views" in r["text"]) and ok


def _daily_wrong(x):
    r = x.c.post("/business/ads/yesterday/hush", headers=x.wrong).json(); assert "₹0.00, 0 views" in r["text"]; return []      # another person hears about their own ads only


def _packs(x):
    pack = {("npAds", "cfg"): {"packs": [{"id": "south", "name": "South", "states": ["KA"], "langs": []}]}}; return x.rule("pack", {"pack": "south"}, pack)


def camp(path, good): return lambda x: x.door("GET", f"{C}/{path}", good), lambda x: [x.c.get(f"{C}/{path}", headers=x.wrong)]
def mine(path, good): return lambda x: x.door("GET", path, good), lambda x: [x.c.get(path, headers=x.wrong)]


OWN = X.own_only; NOW = lambda x: {"matches": [{"name": "Final", "from": 0, "to": x.now + 99_999}], "matchFactor": 1.2}      # noqa: E731
ADS = {      # switch: (True when it works, the answers a wrong person gets)
    "electionSafe": (lambda x: x.rule("electionQuiet", {}, {("adv_kind", "na_a"): {"kind": "political"}, ("npAds", "cfg"): {"elections": [{"state": "TN", "from": today(x.now), "to": today(x.now)}]}}),
                     lambda x: [x.c.put("/admin/ads/next", headers=x.riya, json={"reason": "test"})]),
    "weatherAds": (lambda x: x.rule("weather", {"weather": "rain"}, {("npAds", "cfg"): {"weather": {"TN": "hot"}}}), OWN),
    "regionalAdPacks": (_packs, OWN),
    "districtAds": (lambda x: x.rule("district", {"districts": ["Nowhere"]}), OWN),
    "budgetGuard": (lambda x: x.rule("budgetGuard", {"guardPct": 10}), OWN),
    "festivalBooster": (lambda x: x.factor(1.4, {"festivalBoost": True}, seed={(CHECKS, f"{today(x.now)}|Test Day"): {"states": []}, ("npAds", "cfg"): {"festivalFactor": 1.4}}), OWN),
    "footfallAds": camp("footfall", lambda r: r["days"] == 7),
    "adKeywords": (lambda x: x.rule("keyword", {"keywords": ["biryani"]}, q="dosa"), OWN),
    "adHealth": camp("health", lambda r: 0 <= r["score"] <= 100),
    "pincodeAds": (lambda x: x.rule("pincode", {"pincodes": ["600001"]}), OWN),
    "matchMode": (lambda x: x.rule("match", {"matchMode": "pause"}, {(PNS, "cfg"): NOW(x)}) and x.factor(1.2, {"matchMode": "boost"}, seed={(PNS, "cfg"): NOW(x)}), OWN),
    "salaryWeek": (_salary, OWN),
    "shelfAds": (_shelf, OWN),
    "stockPause": (lambda x: x.rule("outOfStock", {"stockProduct": "sp_none"}), OWN),
    "rivalBlock": (_rival, OWN),
    "adDailyHush": (_daily, _daily_wrong),
    "adCreditGift": (_gift, _gift_wrong),
    "mkOptimise": (lambda x: x.door("GET", f"{C}/optimise", lambda r: r["factor"] == 1.0) and x.factor(1.1, {"optFactor": 1.1}), lambda x: [x.c.post(f"{C}/optimise/set", headers=x.wrong, json={"targetPaise": 500})]),
    "mkAutoPlaces": camp("auto-places", lambda r: r["keep"] == ["feed"]),
    "mkFunnel": camp("funnel", lambda r: r["steps"][0]["step"] == "Saw the ad"),
    "mkFatigue": camp("fatigue", lambda r: r["tired"] is False),
    "mkAnalytics": mine("/business/measure/analytics", lambda r: r["byDay"] == []),
    "mkMetrics": mine("/business/ads/metrics", lambda r: r["spend"] == 2_300),
    "mkRaji": mine("/business/ads/advice", lambda r: r["from"] == "RAJI"),
    "mkEvents": (lambda x: x.door("PUT", "/business/measure/events", lambda r: r["items"][0]["name"] == "booked_table", json={"items": [{"name": "booked_table", "value": 500}]}),
                 lambda x: [x.c.put("/business/measure/events", headers=x.wrong, json={"items": []})]),
    "mkAttribution": camp("utm?url=https://shop.example.in/x", lambda r: "utm_source=loopvib" in r["url"]),
    "mkRetention": mine("/business/ads/repeat", lambda r: r["repeatBuyers"] == 0),
    "mkLanding": (_landing, lambda x: [x.c.put(f"{C}/landing-page", headers=x.wrong, json={"title": "Not mine"})]),
    "mkSeo": (_seo, lambda x: [x.c.get("/seo/business/na_r.json")]),      # a business nobody checked has no page
}


def test_every_switch_of_the_group_is_in_the_table():
    assert set(ADS) | STORED == {*NEXT, *PLUS, *MK.KEYS} and set(LEAD) == set(LEADS)


@pytest.mark.parametrize("key", sorted(ADS))
def test_an_ads_switch_by_itself(client, admin, riya, key):
    works, wrong = ADS[key]; x = X(client, admin, riya); every = {*NEXT, *PLUS, *MK.KEYS}
    cfg(client, admin, {"features": {k: k != key for k in every}}); assert works(x) is False
    cfg(client, admin, {"features": {k: k == key for k in every}}); assert works(x) is True
    for r in wrong(x): assert r.status_code in (403, 404), r.text


def test_final_labels_by_itself(client, admin, riya):
    """finalLabels: the campaign's report says which days are closed; without it the report is the same, with no such word."""
    x = X(client, admin, riya); at = f"{C}/report"; r = client.get(at, headers=riya).json(); assert r["id"] == "na_c" and "closedBefore" not in r
    cfg(client, admin, {"features": {"finalLabels": True}}); assert client.get(at, headers=riya).json()["closedBefore"] == today(M.now_ms()) and client.get(at, headers=x.wrong).status_code in (403, 404)


# ---------------------------------------------------------------- lead forms: riya's form with one answer of ln_a
def _late(x):
    with SessionLocal() as db: db.get(LeadResponse, x.rid).at = x.now - 5 * 3_600_000; db.commit()
    return x.door("GET", "/business/leads/waiting", lambda r: [i["id"] for i in r["items"]] == [x.rid] and r["items"][0]["waitingHours"] == 5)


def _league(x):
    with SessionLocal() as db: r = db.get(LeadResponse, x.rid); r.status, r.assignee = "converted", "u5"; db.commit()
    return x.door("GET", "/business/leads/league", lambda r: [(i["rank"], i["won"], i["member"][:1]) for i in r["items"]] == [(1, 1, "@")])


def _callback(x):
    slots = x.door("PUT", f"{x.f}/callback", lambda r: r["slots"] == ["Morning"], json={"slots": ["Morning"]})
    return x.door("POST", f"/lead-responses/{x.rid}/callback", lambda r: r["slot"] == "Morning", who=x.asker, json={"slot": "Morning"}) and slots


def _none(path): return lambda x: _empty(x.c.get(path, headers=x.wrong))
def _empty(r): assert r.json()["items"] == []; return []      # another person's list has nothing of riya's


QUOTE = {"items": [{"name": "Plate", "qty": 2, "price": 10_000}], "gstPct": 5}
LEAD = {
    "leadCallback": (_callback, lambda x: [x.c.put(f"{x.f}/callback", headers=x.wrong, json={"slots": []}), x.c.post(f"/lead-responses/{x.rid}/callback", headers=x.wrong, json={"slot": "Morning"})]),
    "leadWaiting": (_late, _none("/business/leads/waiting")),
    "leadQuote": (lambda x: x.door("POST", f"{x.f}/responses/{x.rid}/quote", lambda r: r["total"] == 21_000, json=QUOTE), lambda x: [x.c.post(f"{x.f}/responses/{x.rid}/quote", headers=x.wrong, json=QUOTE)]),
    "leadBoard": (lambda x: x.door("GET", f"{x.f}/board", lambda r: sum(c["count"] for c in r["columns"]) == 1), lambda x: [x.c.get(f"{x.f}/board", headers=x.wrong)]),
    "leadLeague": (_league, _none("/business/leads/league")),
    "leadConsent": (lambda x: x.door("GET", f"{x.f}/responses/{x.rid}/consent", lambda r: r["canMessage"] is True), lambda x: [x.c.get(f"{x.f}/responses/{x.rid}/consent", headers=x.wrong)]),
    "leadFestival": (lambda x: x.door("GET", "/lead-templates/festival", lambda r: any(i["id"] == "pongal" for i in r["items"])), lambda x: [x.c.get("/lead-templates/festival")]),      # words for everybody who is signed in
    "leadCostAlert": (lambda x: x.door("PUT", f"{x.f}/cost-alert", lambda r: (r["leads"], r["maxPaise"]) == (1, 500), json={"maxPaise": 500}), lambda x: [x.c.get(f"{x.f}/cost-alert", headers=x.wrong)]),
}


@pytest.mark.parametrize("key", sorted(LEAD))
def test_a_lead_switch_by_itself(client, admin, riya, key):
    works, wrong = LEAD[key]; x = X(client, admin, riya); f, code = form(client, admin, riya); x.f, x.asker = f"/lead-forms/{f['id']}", person("ln_a")
    client.post(f"/f/{code['web']}", json={"values": {"name": "Asha", "phone": "9876543210", "guests": "40"}, "consent": True, "marketingOptIn": True}, headers=x.asker)
    x.rid = client.get(f"{x.f}/responses", headers=riya).json()[0]["id"]
    cfg(client, admin, {"features": {"leadForms": True, **{k: k != key for k in LEADS}}}); assert works(x) is False
    cfg(client, admin, {"features": {"leadForms": True, **{k: k == key for k in LEADS}}}); assert works(x) is True
    for r in wrong(x): assert r.status_code in (401, 403, 404), r.text
