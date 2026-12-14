"""Small-shop ads, steps C and D: who an ad is for (age, women or men, device, language, small areas). Each part is behind its own switch, a person we know
too little about never matches, and an ad with age or gender needs at least 1,000 people."""
import pytest
from app import ad_people as PP, models as M
from app.db import SessionLocal
from tests.conftest import login
from tests.test_ad_hold import run, staff  # noqa: F401
from tests.test_ads_radius_audio_text import place_gate_open, viewer  # noqa: F401
from tests.test_adworks import DAY, business, campaign, fake_provider, fund, on, post  # noqa: F401
from tests.test_shop_ads import change, sw  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")
CHENNAI = [[13.0, 80.2], [13.0, 80.3], [13.1, 80.3], [13.1, 80.2]]
KOVAI = [[10.95, 76.9], [10.95, 77.05], [11.1, 77.05], [11.1, 76.9]]
ALL = ("adsAge", "adsGender", "adsDevice", "adsReadLang", "adsSmallZones")

@pytest.fixture()
def crowd(monkeypatch):
    real = PP.count; monkeypatch.setattr(PP, "count", lambda db, t, stop_at: stop_at if real(db, t, 1) else 0)      # as if each match were a thousand people

def shown(client, h, q="", **head): return client.get(f"/ads/slot?place=feed{q}", headers={**h, **head}).json()["ad"]
def make(client, riya, t, **kw):
    return client.post("/business/campaigns", headers=riya, json={"name": "x", **({"type": "profile_promotion"} if t.get("gender") else {"postId": post(client, riya)}), "budget": 100000, "startAt": M.now_ms() - 1000, "endAt": M.now_ms() + 7 * DAY, "targeting": t, **kw})
def person(h_client, h, **kw):
    uid = h_client.get("/me", headers=h).json()["id"]
    with SessionLocal() as db: u = db.get(M.User, uid); u.profile = {**(u.profile or {}), **kw}; db.commit()
    return uid

def test_off_by_default_and_every_part_refuses(client, admin, riya):
    on(client, admin); business(client, admin, riya)
    for t in ({"age": {"min": 25}}, {"gender": "women"}, {"devices": ["mobile"]}, {"areas": [{"points": CHENNAI}]}):
        r = make(client, riya, t); assert r.status_code == 400 and "turned off" in r.text, r.text
    assert client.get("/me/ads-about", headers=riya).status_code == 404 and client.put("/me/ads-about", headers=riya, json={"gender": "woman"}).status_code == 404

def test_what_a_business_may_choose(client, admin, riya, sw):
    on(client, admin, radius={"enabled": True, "minKm": 1, "maxKm": 20}); business(client, admin, riya); sw(*ALL); area = {"name": "T Nagar", "points": CHENNAI}
    for bad in ({"age": {"min": 17}}, {"age": {"min": 40, "max": 30}}, {"age": {"min": True}}, {"age": {"from": 20}}, {"age": 30}, {"gender": "other"}, {"devices": ["fridge"]}, {"devices": "mobile"},
                {"areas": [area] * 6}, {"areas": [{"points": [[13.0, 80.2], [13.0, 80.2001], [13.0001, 80.2]]}]}, {"areas": [area], "polygon": {"points": KOVAI}}, {"areas": [{**area, "x": 1}]},
                *({"category": c, **k} for c in ("jobs", "property", "loans", " Loans ", "finance_risky") for k in ({"age": {"min": 30}}, {"gender": "men"}))):
        assert make(client, riya, bad).status_code == 400, bad
    ok = make(client, riya, {"age": {"min": 18, "max": 65}, "gender": "", "devices": ["mobile", "mobile"], "areas": [area], "category": "property"}); assert ok.status_code == 200, ok.text
    t = ok.json()["targeting"]; assert "age" not in t and "gender" not in t and t["devices"] == ["mobile"] and t["areas"][0]["name"] == "T Nagar"
    assert client.post("/business/audiences", headers=riya, json={"name": "Women here", "targeting": {"gender": "women"}}).status_code == 200      # a saved audience is checked the same way, and again when an ad uses it
    assert client.post("/business/audiences", headers=riya, json={"name": "Women jobs", "targeting": {"gender": "women", "category": "jobs"}}).status_code == 400

def test_fewer_than_a_thousand_people_is_refused_twice(client, admin, riya, sw, monkeypatch):
    on(client, admin); business(client, admin, riya); fund(client, riya, 300000); sw(*ALL); c = make(client, riya, {"gender": "women", "category": "beauty"}).json()["id"]
    r = client.post(f"/business/campaigns/{c}/submit", headers=riya); assert r.status_code == 400 and "1,000 people" in r.text
    with monkeypatch.context() as m: m.setattr(PP, "count", lambda db, t, n: n); assert client.post(f"/business/campaigns/{c}/submit", headers=riya).status_code == 200
    assert staff(client, admin, c, "approve").status_code == 400                       # people left since
    e = client.post("/business/campaigns/estimate", headers=riya, json={"targeting": {"gender": "women"}}).json(); assert e["estimate"] is None and "1,000" in e["atLeast"]

def test_age_and_gender_reach_only_adults_who_told_us_and_agreed(client, admin, riya, run, sw, crowd):
    sw(*ALL); v = viewer(client, admin); person(client, v, birthDate="1995-01-01"); about = lambda g: client.put("/me/ads-about", headers=v, json={"gender": g}); assert about("woman").status_code == 200
    c = run(type="profile_promotion", postId=None, targeting={"category": "beauty", "gender": "women", "age": {"min": 25, "max": 40}})["id"]
    ad = shown(client, v); assert ad["campaignId"] == c and any("you told us" in x for x in ad["why"]) and any("age" in x for x in ad["why"])
    for g in ("man", "other", "unsaid"): about(g); assert shown(client, v) is None, g
    about("woman"); change(c, targeting={"gender": "women", "age": {"min": 41, "max": 65}}); assert shown(client, v) is None
    change(c, targeting={"age": {"min": 25, "max": 40}}); assert shown(client, v)
    sw(*ALL, value=False); change(c, targeting={"gender": "women"}); assert shown(client, v)      # an approved ad keeps its limits, also with the switch OFF
    about("unsaid"); assert shown(client, v) is None
    change(c, targeting={"age": {"min": 25, "max": 40}}); client.put("/me/ad-preferences", headers=v, json={"personalized": False}); assert shown(client, v) is None
    person(client, v, birthDate="2012-01-01"); assert shown(client, v) is None and client.put("/me/ads-about", headers=v, json={"gender": "woman"}).status_code == 403

def test_the_ad_choices_page_says_what_ads_use(client, admin, riya):
    client.put("/admin/ads/policy", json={"personalization": False}, headers=admin); x = client.get("/me/ad-preferences", headers=riya).json()["explain"]
    assert "off for everybody" in x and "your age" not in x and "languages" in x      # the admin has them off: only what is still used is said
    client.put("/admin/ads/policy", json={"personalization": True}, headers=admin)
    x = client.get("/me/ad-preferences", headers=riya).json()["explain"]; assert all(w in x for w in ("your age", "woman or a man", "approximate area", "languages", "device"))

def test_device_and_language(client, admin, run, sw):
    sw(*ALL); v = viewer(client, admin); c = run(targeting={"devices": ["tablet", "android"]})["id"]; person(client, v, lang="en")
    assert shown(client, v) is None and shown(client, v, "&form=tablet") is None and shown(client, v, "&form=mobile", **{"X-Platform": "android"}) is None
    assert shown(client, v, "&form=tablet", **{"X-Platform": "android"})["campaignId"] == c and client.get("/ads/slot?place=feed&form=fridge", headers=v).status_code == 422
    change(c, targeting={"langs": ["ta"]}); assert shown(client, v) is None
    client.put("/me/ads-about", headers=v, json={"readLangs": ["ta"]}); assert "You use or read Tamil" in shown(client, v)["why"]
    sw("adsReadLang", value=False); assert shown(client, v) is None

def test_small_areas(client, admin, run, sw):
    sw(*ALL); on(client, admin, radius={"enabled": True, "minKm": 1, "maxKm": 20}); v = viewer(client, admin); c = run(targeting={"areas": [{"points": CHENNAI}, {"points": KOVAI}]})["id"]
    assert [bool(shown(client, v, q)) for q in ("&lat=13.05&lng=80.25", "&lat=11.02&lng=76.96", "&lat=12.97&lng=77.59", "")] == [True, True, False, False]
    uid = person(client, v, birthDate="2012-01-01"); assert shown(client, v, "&lat=13.05&lng=80.25") is None and uid and c

def test_a_job_ad_never_joins_an_age(client, admin, riya, sw):
    on(client, admin); business(client, admin, riya); sw(*ALL); c = make(client, riya, {"age": {"min": 25, "max": 40}}).json()["id"]
    r = client.post(f"/business/campaigns/{c}/creatives", headers=riya, json={"format": "job_ad", "title": "Cook", "cta": "See the job", "jobId": "j", "media": []}); assert r.status_code in (400, 403, 404)

def test_the_answer_is_the_persons_own(client, admin, riya, sw):
    sw("adsGender", "adsReadLang"); g = client.get("/me/ads-about", headers=riya).json(); assert g["ask"] is True and g["gender"] is None
    assert client.put("/me/ads-about", headers=riya, json={"gender": "dog"}).status_code == 422
    g = client.put("/me/ads-about", headers=riya, json={"gender": "woman", "readLangs": ["ta", "ta", "en"]}).json(); assert (g["ask"], g["gender"], g["readLangs"]) == (False, "woman", ["ta", "en"])
    uid = client.get("/me", headers=riya).json()["id"]; other = login(client, "u4@demo.vibeloop.app")
    assert "readLangs" not in client.get(f"/users/{uid}", headers=other).text
    from app import erase_extra as E, export_kv as X
    assert "ad_about" in X.GIVEN
    with SessionLocal() as db: E.run(db, uid); db.commit(); assert db.get(M.KV, (PP.NS, uid)) is None

def test_a_promoted_post_is_never_only_for_women(client, admin, riya, sw, monkeypatch):
    monkeypatch.setattr(PP, "count", lambda db, t, n: n); on(client, admin); business(client, admin, riya); fund(client, riya, 300000); sw(*ALL); t = {"gender": "women", "category": "beauty"}
    for kw in ({"type": "sponsored_post", "postId": post(client, riya)}, {"objective": "followers"}):
        c = make(client, riya, t, **kw); assert c.status_code == 200, c.text; r = client.post(f"/business/campaigns/{c.json()['id']}/submit", headers=riya); assert r.status_code == 400 and "carry names" in r.text

def test_the_count_near_a_place_is_as_strict_as_the_ad(client, admin, sw, monkeypatch):
    """Consent, a fresh point inside the shape, and the place part being on; the languages a person reads count too."""
    sw(*ALL); v = viewer(client, admin); uid = person(client, v, birthDate="1995-01-01", lang="en"); now = M.now_ms(); t = {"areas": [{"name": "a", "points": CHENNAI}]}
    def put(ns, val):
        with SessionLocal() as db: db.merge(M.KV(ns=ns, key=uid, value=val)); db.commit()
    def n(x=t, stop=1000):
        with SessionLocal() as db: return PP.count(db, x, stop)
    sw("location_consent"); put("loc_consent", {"choice": "approx"}); put("ad_loc", {"lat": 13.05, "lng": 80.25, "at": now}); assert n() == 1
    assert n({"radius": {"lat": 13.05, "lng": 80.25, "km": 2}}) == 1 and n({"radius": {"lat": 13.05, "lng": 80.25, "km": 5, "minKm": 3}}) == 0 and n({"polygon": {"points": KOVAI}}) == 0 and n({**t, "gender": "women"}) == 0
    client.put("/me/ads-about", headers=v, json={"gender": "woman", "readLangs": ["ta"]}); assert n({**t, "gender": "women", "langs": ["ta"]}) == 1 and n({"langs": ["ta"]}) == 1 and n({"langs": ["hi"]}) == 0 and n({"langs": ["en"]}) >= 1
    sw("adsReadLang", value=False); assert n({"langs": ["ta"]}) == 0
    put("loc_consent", {"choice": "none"}); assert n() == 0
    put("loc_consent", {"choice": "approx"}); put("ad_loc", {"lat": 13.05, "lng": 80.25, "at": now - 400 * 86_400_000}); assert n() == 0
    put("ad_loc", {"lat": 13.05, "lng": 80.25, "at": now}); sw("location_consent", value=False); assert n() == 0
