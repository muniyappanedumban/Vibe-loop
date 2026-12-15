"""Ads money (release 23): earned against cost, spend jumps, event sign-up, limits on one advertiser, staff totals. All OFF."""
import pytest
from app import ads_money as AM, models as M, models_ads as A
from app.config_resolver import BASE
from app.db import SessionLocal
from app.routes_ad_creatives import AdCreative
from app.routes_ad_measure import AdConversion
from app.routes_advertisers import DAY, day
from tests.conftest import login
from tests.test_ad_creatives import setup, go_live, fake_provider  # noqa: F401
from tests.test_ad_parts import _on, _see, live  # noqa: F401

pytestmark = pytest.mark.usefixtures("dated")


def test_all_off(client, admin, riya, live):
    cid, crid = live
    for k in ("adsEarnings", "adsSpendAlert", "adsEventJoin", "adsAccountLimits", "adsTotals"): assert BASE["features"][k] is False
    for h, url in ((riya, f"/business/campaigns/{cid}/earnings"), (admin, "/admin/ads/spend-jumps"), (admin, "/admin/ads/totals"), (admin, "/admin/advertisers/x/limits"), (riya, f"/ads/creatives/{crid}/event-join")):
        assert client.get(url, headers=h).status_code == 404, url
    with SessionLocal() as db: assert AM.spend_jumps(db) == 0


def _sale(db, adv, cid, uid, value, how="click"): db.add(AdConversion(advertiser_id=adv, event="purchase", event_id=f"o{uid}{how}", value=value, source="api", user_id=uid, campaign_id=cid if how != "none" else None, attribution=how))


def test_earned_is_only_what_was_reported_and_hidden_for_few(client, riya, live, monkeypatch):
    cid, _ = live; _on(monkeypatch, "adsEarnings"); url = f"/business/campaigns/{cid}/earnings"
    r = client.get(url, headers=riya).json(); assert r["state"] == "none" and r["sales"] is None and r["perRupee"] is None
    assert client.get(url, headers=login(client, "u5@demo.vibeloop.app")).status_code == 404
    with SessionLocal() as db: c = db.get(A.Campaign, cid); adv = c.advertiser_id; c.spent = 10_000; _sale(db, adv, cid, "a0", 5_000); db.commit()
    r = client.get(url, headers=riya).json(); assert r["state"] == "few" and r["value"] is None and r["cost"] == 10_000
    with SessionLocal() as db:
        for i in range(1, 60): _sale(db, adv, cid, f"a{i}", 5_000)
        _sale(db, adv, cid, "zz", 900_000, "none"); db.add(A.AdWalletEntry(advertiser_id=adv, kind="refund", amount=5_000, campaign_id=cid, idem="rf1")); db.commit()
    r = client.get(url, headers=riya).json(); assert (r["state"], r["sales"], r["value"], r["cost"], r["perRupee"]) == ("known", 60, 300_000, 5_000, 60.0)


def test_a_jump_is_told_once_a_day_and_a_first_day_never(client, admin, riya, live, monkeypatch):
    cid, _ = live; _on(monkeypatch, "adsSpendAlert")
    with SessionLocal() as db:
        adv = db.get(A.Campaign, cid).advertiser_id; spend = lambda n, k, at: db.add(A.AdWalletEntry(advertiser_id=adv, kind="spend", amount=-n, campaign_id=cid, idem=k, at=at))      # noqa: E731
        spend(80_000, "t1", M.now_ms()); db.commit(); assert AM.spend_jumps(db) == 0      # nothing in the seven days before
        spend(70_000, "y1", M.now_ms() - 2 * DAY); db.commit(); assert AM.spend_jumps(db) == 1 and AM.spend_jumps(db) == 0
        assert db.query(M.Notice).filter(M.Notice.title == "Your ad spending is much higher today").count() == 1
    r = client.get("/admin/ads/spend-jumps", headers=admin).json(); assert r["items"][0]["today"] == 80_000 and r["items"][0]["usual"] == 10_000 and r["rule"]["times"] == 3
    assert r["odd"] == []
    with SessionLocal() as db: db.add_all([A.AdEvent(campaign_id=cid, user_id="u4", kind="invalid" if i % 2 else "click", dedupe=f"odd{i}", cost=0, day=day()) for i in range(40)]); db.commit()
    o = client.get("/admin/ads/spend-jumps", headers=admin).json()["odd"]; assert [(x["userId"], x["events"], x["refused"]) for x in o] == [("u4", 40, 20)]
    assert client.put("/admin/ads/spend-jumps", headers=riya, json={"times": 5, "minPaise": 0}).status_code == 403
    assert client.put("/admin/ads/spend-jumps", headers=admin, json={"times": 5, "minPaise": 0}).json() == {"times": 5, "minPaise": 0}


def test_coming_to_an_event_counts_once_and_names_nobody(client, riya, live, monkeypatch):
    cid, crid = live; v = login(client, "u5@demo.vibeloop.app"); url = f"/ads/creatives/{crid}/event-join"; _on(monkeypatch, "adsEventJoin")
    assert client.post(url, headers=v, json={"join": True}).status_code == 404      # a picture ad is no event
    assert _see(client, v, cid)["counted"]
    with SessionLocal() as db:
        cr = db.get(AdCreative, crid); cr.format = "event"; cr.lead_form = {"event": {"name": "Dosa fair", "place": "Erode", "startAt": M.now_ms() + DAY}}; db.get(A.Campaign, cid).objective = "events"; db.commit()
    assert client.get(url, headers=login(client, "u4@demo.vibeloop.app")).status_code == 404      # never saw it
    for join, n in ((True, 1), (True, 1), (False, 0), (True, 1)):
        assert client.post(url, headers=v, json={"join": join}).json() == {"joined": join} and client.get(url, headers=v).json() == {"joined": join}
        r = client.get(f"/business/campaigns/{cid}/results", headers=riya).json(); assert r["measured"] and r["count"] == n and "u5" not in str(r)
    with SessionLocal() as db:
        assert db.query(AdConversion).filter(AdConversion.campaign_id == cid).count() == 1
        cr = db.get(AdCreative, crid); cr.lead_form = {"event": {"name": "Dosa fair", "place": "Erode", "startAt": M.now_ms() - 1}}; db.commit()
    assert client.post(url, headers=v, json={"join": True}).status_code in (404, 409)


def test_limits_stop_campaigns_topups_and_the_wallet(client, admin, riya, live, monkeypatch):
    cid, _ = live
    with SessionLocal() as db: adv = db.get(A.Campaign, cid).advertiser_id
    url = f"/admin/advertisers/{adv}/limits"; _on(monkeypatch, "adsAccountLimits")
    assert client.put(url, headers=riya, json={"campaigns": True, "reason": "because"}).status_code == 403
    assert client.put(url, headers=admin, json={"campaigns": True, "topups": True, "wallet": True, "reason": "papers are missing"}).json()["wallet"] is True
    assert client.post("/business/wallet/topup", headers=riya, json={"amount": 100_000}).status_code == 403
    client.post(f"/business/campaigns/{cid}/pause", headers=riya); assert client.post(f"/business/campaigns/{cid}/resume", headers=riya).status_code == 403
    with SessionLocal() as db:
        from app.routes_ad_billing import can_spend, spendable
        assert spendable(db, adv) == 0 and can_spend(db, adv, 100, M.now_ms(), cid) == 0
        n = db.query(M.Notice).filter(M.Notice.title == "A limit was set on your business account").one(); assert "papers" not in n.body
    client.put(url, headers=admin, json={"reason": "papers came in"})
    with SessionLocal() as db: assert spendable(db, adv) > 0


def test_totals_are_counted_events_and_the_file_is_safe(client, admin, live, monkeypatch):
    cid, _ = live; _on(monkeypatch, "adsTotals"); assert _see(client, login(client, "u5@demo.vibeloop.app"), cid)["counted"]
    with SessionLocal() as db: db.get(A.Campaign, cid).name = "=cmd()"; spent = db.get(A.Campaign, cid).spent; db.add(A.AdEvent(campaign_id=cid, user_id="u4", kind="invalid", session="duplicate", dedupe="iv", cost=0, day=day())); db.commit()
    r = client.get("/admin/ads/totals?days=1", headers=admin).json(); c = r["campaigns"][0]
    assert c["id"] == cid and c["impressions"] == 1 and c["invalid"] == 1 and c["spent"] == spent and r["advertisers"][0]["campaigns"] == 1 and r["from"] == r["to"] == day()
    f = client.get("/admin/ads/totals.csv?days=1", headers=admin); assert f.status_code == 200 and "'=cmd()" in f.text


def test_largest_budget_and_fewest_days(client, admin, riya, live, monkeypatch):
    from app import routes_advertisers as RA
    with SessionLocal() as db: p = RA.policy(db)
    assert p["maxBudgetRs"] == 0 and p["minDays"] == 0      # no limit until the admin sets one
    b = {"name": "Short", "type": "profile_promotion", "objective": "clicks", "creative": {"url": "https://dosa.example.com"}, "budget": 200_000, "startAt": M.now_ms() + DAY, "endAt": M.now_ms() + 2 * DAY, "placements": ["feed"]}
    assert client.put("/admin/ads/policy", headers=admin, json={"maxBudgetRs": 1000}).status_code == 200
    r = client.post("/business/campaigns", headers=riya, json=b); assert r.status_code == 400 and "largest budget" in r.text
    client.put("/admin/ads/policy", headers=admin, json={"maxBudgetRs": 0, "minDays": 3}); r = client.post("/business/campaigns", headers=riya, json=b); assert r.status_code == 400 and "at least 3 days" in r.text
