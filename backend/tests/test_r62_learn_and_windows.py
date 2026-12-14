"""R62 (R53/R54, owner approved): sections of the Creator Growth hub and the Ads learning articles are OFF until switched on (master AND
mode); a category with a switch hides its articles everywhere while it is off; and a campaign report can be read per time window with
small reach hidden and rounded so no person can be singled out."""
import pytest
from app.db import SessionLocal
from app import models as M
from tests.test_ad_creatives import fake_provider  # noqa: F401  autouse: the payment link is stubbed, so no test ever reaches a provider

def base(client, admin, feats=None, defaults=None):
    from app.config_resolver import layers
    with SessionLocal() as db: b = dict(layers(db).get("base") or {})
    b["features"] = {**(b.get("features") or {}), **(feats or {})}
    d = dict(b.get("defaults") or {})
    for m, v in (defaults or {}).items(): d[m] = {**(d.get(m) or {}), "sections": {**((d.get(m) or {}).get("sections") or {}), **v}}
    b["defaults"] = d
    assert client.put("/admin/config/base", headers=admin, json=b).status_code == 200

def test_ads_learn_articles_hidden_while_switched_off(client, admin, monkeypatch):
    import app.config_resolver as _CR; [monkeypatch.setitem(_CR.BASE["features"], _k, False) for _k in ("adworks.learn",)]   # R112 put these ON in BASE; this test checks the switch when OFF
    r = client.post("/admin/learn/starter", headers=admin).json(); assert {"ads-first-ad", "ads-how-chosen", "ads-leads"} <= set(r["articles"]) and "ads-learn" in r["categories"]
    assert client.post("/admin/learn/starter", headers=admin).json() == {"categories": [], "articles": []}       # once; never overwrites
    home = client.get("/support/help/home?module=glow&platform=web").json()
    assert not any(c["id"] in ("ads-learn", "ads-guide") for c in home["categories"]) and client.get("/support/help/ads-first-ad?module=glow").status_code == 404
    assert not any(x["slug"].startswith("ads-") for x in client.get("/support/help?module=glow").json()["items"])
    base(client, admin, {"adworks.learn": True})
    home = client.get("/support/help/home?module=glow&platform=web").json()
    assert {c["id"] for c in home["categories"]} >= {"ads-learn", "ads-guide"} and client.get("/support/help/ads-first-ad?module=glow").status_code == 200

def test_the_apps_ads_pages_read_the_ads_guides(client, admin, riya, monkeypatch):
    import app.config_resolver as _CR; monkeypatch.setitem(_CR.BASE["features"], "adworks.learn", False)
    client.post("/admin/learn/starter", headers=admin); base(client, admin, {"adworks.learn": False})
    q = "/learn/guides?module=glow&section=ads-learn"; one = "/learn/guides/ads-first-ad?module=glow"
    assert client.get(q, headers=riya).status_code == 403 and client.get(one, headers=riya).status_code == 403
    base(client, admin, {"adworks.learn": True})
    assert "ads-first-ad" in [g["slug"] for g in client.get(q, headers=riya).json()["items"]]
    assert "ads-reports" in [g["slug"] for g in client.get(q.replace("ads-learn", "ads-guide"), headers=riya).json()["items"]]
    assert client.get(one, headers=riya).json()["body"] and client.get(q.replace("glow", "hush"), headers=riya).status_code == 403

def test_guides_need_the_master_and_the_mode(client, admin, riya):
    with SessionLocal() as db:
        db.add(M.Page(slug="g-video-1", module="glow", kind="guide", title="Shoot in good light", summary="s", body="word " * 450, published=True))
        db.merge(M.KV(ns="help", key="meta:g-video-1", value={"category": "videoGuide"})); db.commit()
    q = "/learn/guides?module=glow&section=videoGuide"
    assert client.get(q, headers=riya).status_code == 403                                                        # OFF by default
    base(client, admin, {"videoGuide": True}); assert client.get(q, headers=riya).status_code == 403             # master alone isn't enough
    base(client, admin, {"videoGuide": True}, {"glow": {"videoGuide": True}})
    items = client.get(q, headers=riya).json()["items"]; assert items == [{"slug": "g-video-1", "title": "Shoot in good light", "summary": "s", "minutes": 3}]
    assert client.get("/learn/guides?module=hush&section=videoGuide", headers=riya).status_code == 403            # Hush not on
    one = client.get("/learn/guides/g-video-1?module=glow", headers=riya).json(); assert one["section"] == "videoGuide" and one["minutes"] == 3
    assert client.get("/learn/guides?module=glow&section=nope", headers=riya).status_code == 404

@pytest.mark.usefixtures("dated")
def test_report_by_window_hides_small_reach(client, admin, riya):
    from tests.test_ad_creatives import setup
    from app import models_ads as A
    a, cp = setup(client, admin, riya); cid = cp["id"]; now = M.now_ms()
    with SessionLocal() as db:
        for i in range(23): db.add(A.AdEvent(campaign_id=cid, user_id=f"v{i}", kind="impression", dedupe=f"i{i}", cost=200, day="2026-12-02", at=now - 60_000))
        for i in range(4): db.add(A.AdEvent(campaign_id=cid, user_id=f"w{i}", kind="impression", dedupe=f"o{i}", cost=200, day="2026-11-20", at=now - 10 * 86_400_000))
        db.add(A.AdEvent(campaign_id=cid, user_id="v1", kind="click", dedupe="c1", cost=500, day="2026-12-02", at=now - 30_000)); db.commit()
    h = client.get(f"/business/campaigns/{cid}/report?window=1h", headers=riya).json()
    assert h["window"] == "1h" and h["impressions"] == 23 and h["reach"] == 20 and h["clicks"] == 1 and h["cpm"] == round(5100 * 1000 / 23) and h["cpc"] == 5100
    assert client.get(f"/business/campaigns/{cid}/report?window=all", headers=riya).json()["reach"] == 25      # 27 people, rounded down to 25
    assert "window" not in client.get(f"/business/campaigns/{cid}/report", headers=riya).json()
    assert client.get(f"/business/campaigns/{cid}/report?window=2h", headers=riya).status_code == 422
