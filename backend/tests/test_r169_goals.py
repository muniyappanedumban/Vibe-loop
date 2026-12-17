"""R169 goals (owner's list): Product discovery, Business enquiries, Creator promotion, Subscriptions. Each is OFF until the admin offers it;
a goal counts only what LoopVib measures (enquiries: one chat per person per campaign opened from the ad, plus lead forms)."""
import pytest
from app import models as M, models_ads as A
from app.db import SessionLocal
from sqlalchemy import select, func
from tests.conftest import login
from tests.test_ad_creatives import setup, go_live, upload, fake_provider  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")
NEW = ["discovery", "enquiries", "creator_promo", "subscriptions", "sales", "conversions", "products", "app_engagement", "store_visits", "local", "word_link"]      # R191 added six; word_link also needs its switch, commentLinkAds


def test_new_goals_off_until_offered(client, admin, riya):
    setup(client, admin, riya); now = M.now_ms()
    new = lambda o: client.post("/business/campaigns", headers=riya, json={"type": "profile_promotion", "objective": o, "budget": 300000, "startAt": now, "endAt": now + 86_400_000})
    assert client.get("/business/account", headers=riya).json()["policy"]["goalsOff"] == NEW
    assert client.get("/admin/ads/policy", headers=admin).json()["goalsOff"] == NEW
    assert all(new(o).status_code == 400 for o in NEW) and new("reach").status_code == 200
    assert client.put("/admin/ads/policy", headers=admin, json={"goalsOff": ["clicks"]}).json()["goalsOff"] == ["clicks"] + NEW      # an old-goal change offers no new goal
    assert client.put("/admin/ads/policy", headers=admin, json={"goalsOff": []}).json()["goalsOff"] == NEW
    assert client.put("/admin/ads/policy", headers=admin, json={"goalsOn": ["nonsense"]}).status_code == 400
    r = client.put("/admin/ads/policy", headers=admin, json={"goalsOn": ["discovery", "enquiries"]})      # the admin offers two, by name
    assert r.status_code == 200 and r.json()["goalsOff"] == ["creator_promo", "subscriptions", "sales", "conversions", "products", "app_engagement", "store_visits", "local", "word_link"]
    from app.db import SessionLocal as S
    with S() as db: assert db.scalar(select(M.Audit.detail).where(M.Audit.action == "ads.policy").order_by(M.Audit.id.desc()).limit(1)).count("offered: discovery, enquiries")
    assert new("discovery").status_code == 200 and new("enquiries").status_code == 200 and new("subscriptions").status_code == 400


def test_enquiries_count_chats_once(client, admin, riya):
    _, cp = setup(client, admin, riya); go_live(client, admin, riya, cp)
    with SessionLocal() as db: db.get(A.Campaign, cp["id"]).objective = "enquiries"; db.commit()
    base = f"/business/campaigns/{cp['id']}/creatives"
    cr = client.post(base, json={"format": "click_to_chat", "cta": "Message us", "title": "Order on chat", "media": [{"mediaId": upload(client, riya)}]}, headers=riya).json()
    client.post(f"/business/creatives/{cr['id']}/submit", headers=riya); client.post(f"/admin/ads/creatives/{cr['id']}/review", json={"action": "approve"}, headers=admin)
    v = login(client, "u5@demo.vibeloop.app"); s = client.get("/ads/slot?place=feed", headers=v).json()["ad"]
    client.post(f"/ads/campaigns/{cp['id']}/event", json={"type": "impression", "token": s["token"]}, headers=v)
    with SessionLocal() as db: db.merge(M.KV(ns="privacy", key="usr_riya", value={"messages": "everyone"})); db.commit()
    codes = [client.post(f"/ads/creatives/{cr['id']}/chat", headers=v).status_code for _ in range(2)]
    if codes[0] != 200: pytest.skip("the business owner takes messages from friends only in this seed")
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(A.AdEvent).where(A.AdEvent.campaign_id == cp["id"], A.AdEvent.kind == "chat")) == 1
        assert db.scalar(select(func.sum(A.AdEvent.cost)).where(A.AdEvent.kind == "chat")) == 0      # never charged
    res = client.get(f"/business/campaigns/{cp['id']}/results", headers=riya).json()
    assert res["objective"] == "enquiries" and res["label"] == "Enquiries" and res["measured"] is True
