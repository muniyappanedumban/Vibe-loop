"""features.adNumbersFloor: an advertiser can't read what very few people did. The staff's pages and the switch being OFF: exact."""
import pytest
from app import ad_numbers as NUM, config_resolver as R, models as M, models_ads as A
from app.cache import cache
from app.db import SessionLocal
pytestmark = pytest.mark.usefixtures("dated")
SEEN = ("report", "measurement", "results")

@pytest.fixture
def camp(client, monkeypatch):
    with SessionLocal() as db:
        db.add(A.Advertiser(id="nf_a", owner_id="usr_riya", business_name="B", email="b@e.com", category="food", status="verified")); db.flush()
        db.add(A.Campaign(id="nf_c", advertiser_id="nf_a", name="c", placements=["feed"], targeting={}, creative={}, budget=10_000, spent=600, start_at=0, end_at=M.now_ms() + 9_999_999,
                          status="active", pricing="cpm", impressions=7, clicks=5)); db.commit()
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0)
    monkeypatch.setitem(R.BASE["features"], "adworks.audienceReport", True)      # open only together with the floor
    def switch(on=True): monkeypatch.setitem(R.BASE["features"], "adNumbersFloor", on); cache.clear()
    yield switch
    cache.clear()

def seen(n, day, kind="impression"):
    with SessionLocal() as db:
        for i in range(n): db.add(A.AdEvent(campaign_id="nf_c", user_id=f"nf{i}", kind=kind, session="s", dedupe=f"{kind}{day}{i}", cost=3, day=day, at=M.now_ms()))
        db.commit()

def test_few_people(client, riya, admin, camp):
    seen(7, "20260301"); seen(5, "20260301", "click")
    get = lambda p, h=riya: client.get(p, headers=h).json()  # noqa: E731
    assert get("/business/campaigns/nf_c/report")["reach"] == 7 and get("/business/campaigns")[0]["clicks"] == 5      # OFF: as before
    camp()
    for d in SEEN:
        r = get(f"/business/campaigns/nf_c/{d}"); assert r["reach"] is r["impressions"] is r["clicks"] is None, d
    r = get("/business/campaigns/nf_c/report"); assert r["byDay"] == [] and r["reachNote"] == NUM.FEW and r["spent"] == 600 and all(v == [] for v in r["breakdowns"].values())
    w = get("/business/campaigns/nf_c/report?window=1h"); assert w["reach"] is w["clicks"] is w["impressions"] is w["cpc"] is None
    assert get("/business/campaigns")[0]["clicks"] is None and get("/business/campaigns/nf_c/audience")["reach"] == "<50"
    assert client.get("/business/campaigns/nf_c/report.csv", headers=riya).status_code == 200
    assert get("/admin/campaigns/nf_c/report", admin)["reach"] == 7 and next(c for c in get("/admin/ad-campaigns", admin) if c["id"] == "nf_c")["clicks"] == 5

def test_the_marketing_tools_keep_the_same_rule(client, riya, camp, monkeypatch):
    """Funnel, times seen, places, health, visits to the shop, target cost and the account's totals: with few people none of them says what they did."""
    for k in ("mkFunnel", "mkFatigue", "mkAutoPlaces", "mkOptimise", "mkMetrics", "mkAttribution", "adHealth", "footfallAds"): monkeypatch.setitem(R.BASE["features"], k, True)
    seen(7, "20260301"); seen(5, "20260301", "click"); cache.clear()
    def get(p):
        r = client.get(p, headers=riya); assert r.status_code == 200, (p, r.text); return r.json()
    c = "/business/campaigns/nf_c/"
    assert [s["people"] for s in get(c + "funnel")["steps"]][:2] == [7, 5] and get(c + "footfall")["clicked"] == 5 and get("/business/ads/metrics")["clicks"] == 5      # OFF: as before
    camp()
    assert [s["people"] for s in get(c + "funnel")["steps"]] == [None] * 5 and all(x["people"] is x["tapRate"] is None for x in get(c + "fatigue")["byTimesSeen"])
    assert get(c + "footfall")["clicked"] is get(c + "health")["clicks"] is get(c + "optimise")["results"] is get(c + "auto-places")["places"][0]["impressions"] is None
    m = get("/business/ads/metrics"); assert m["clicks"] is m["impressions"] is m["ctr"] is m["cpc"] is None
    seen(68, "20260302"); assert get(c + "funnel")["steps"][0]["people"] == 60 and get("/business/ads/metrics")["impressions"] == 75

def test_a_hidden_day_is_not_in_the_total(client, riya, camp):
    camp(); seen(7, "20260301"); seen(68, "20260302"); seen(9, "20260302", "click")
    r = client.get("/business/campaigns/nf_c/report", headers=riya).json()
    assert [d["day"] for d in r["byDay"]] == ["20260302"] and (r["reach"], r["impressions"], r["clicks"]) == (60, 68, 9)
    assert client.get("/business/campaigns", headers=riya).json()[0]["impressions"] == 68
    w = client.get("/business/campaigns/nf_c/report?window=all", headers=riya).json(); assert w["impressions"] == 70 and w["clicks"] == 0

def test_a_test_of_two(client, riya, camp):
    from app import routes_ad_measure as ME
    camp(); seen(68, "20260302"); seen(9, "20260302", "click")
    with SessionLocal() as db: x = ME.exp_json(db, ME.AdExperiment(advertiser_id="nf_a", name="t", campaign_ids=["nf_c", "nf_c"], metric="click"))
    assert all((a["reach"], a["conversions"], a["rate"]) == (60, None, 0.0) for a in x["arms"]) and x["confidence"] is None

def test_the_post_s_own_page_does_not_say_it(client, riya, camp):
    """The advertised post's statistics, and the advertiser's growth page: the same few people."""
    from app import post_insights as I
    with SessionLocal() as db:
        db.add(M.Post(id="nf_p", author_id="usr_riya", text="x", kind="text", at=M.now_ms() - 60_000)); db.get(A.Campaign, "nf_c").post_id = "nf_p"
        for i in range(70): db.add(M.User(id=f"nf{i}", email=f"nf{i}@x.in", handle=f"@nf{i}", name="n", role="creator", hue=1, password_hash="x"))
        db.commit()
    def both():
        with SessionLocal() as db:
            o, pd, few = I._viewers(db, db.get(M.User, "usr_riya"), ["nf_p"]); g = I._growth(db, db.get(M.User, "usr_riya"), 7)["organicVsPaid"]
            return I._count(db, pd), few, g["paid"], g["total"]
    seen(20, "20260301"); assert both() == (20, False, 20, 20)      # OFF: as before
    camp(); assert both() == (0, True, NUM.FEW, 0)
    seen(60, "20260302"); assert both() == (60, False, 60, 60)
