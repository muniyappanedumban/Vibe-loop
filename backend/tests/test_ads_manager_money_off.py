"""Payments closed (NO_PAYMENTS: money and ads are forced off) and the Ads Manager ON: a business signs up, prepares and previews campaigns; nothing is paid, sent or shown."""
import pytest
from sqlalchemy import func, select
from app import models as M, models_ads as A
from app.db import SessionLocal
pytestmark = pytest.mark.usefixtures("dated")
DAY = 86_400_000
SHOP = {"businessName": "Nila Cafe", "email": "n@x.example", "category": "food"}


@pytest.fixture
def closed(client, monkeypatch):
    from app import config
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setenv("NO_PAYMENTS", "1")
    def switch(**f):
        for k, v in f.items(): monkeypatch.setitem(BASE["features"], k, v)
    switch(adsManager=True, adsManagerApp=True, ads=True, money=True); return switch      # as the staging preset writes them


def test_sign_up_drafts_and_previews_work_and_nothing_is_paid(client, riya, closed):
    f = client.get("/app-config", headers=riya).json()["features"]; assert f["adsManagerApp"] is True and f["ads"] is False and f["money"] is False
    h = {**riya, "X-Module": "ads"}; r = client.post("/business/account", json=SHOP, headers=h); assert r.status_code == 200, r.text
    assert client.get("/business/account", headers=h).json()["businessName"] == "Nila Cafe"
    pid = client.post("/posts", json={"kind": "thought", "text": "Filter coffee"}, headers=riya).json()["id"]; now = M.now_ms()
    b = {"name": "Coffee week", "postId": pid, "budget": 300000, "startAt": now, "endAt": now + 3 * DAY}
    c = client.post("/business/campaigns", json=b, headers=h); assert c.status_code == 200 and c.json()["status"] == "draft", c.text
    q = client.post("/business/campaigns/quote", json={k: b[k] for k in ("budget", "startAt", "endAt")}, headers=h); assert q.status_code == 200, q.text
    e = client.post("/business/campaigns/estimate", json={"targeting": {}}, headers=h); assert e.status_code == 200, e.text
    s = client.post(f"/business/campaigns/{c.json()['id']}/submit", headers=h); assert s.status_code == 403 and "draft is kept" in s.json()["detail"]
    p = client.post("/business/wallet/topup", json={"amount": 100000}, headers=h); assert p.status_code == 403 and "Payments are not open yet" in p.json()["detail"] and "Nothing was charged" in p.json()["detail"]
    assert client.get("/business/campaigns", headers=h).status_code == 200
    with SessionLocal() as db:      # still a draft; no order, no ad money, no ad shown
        assert db.get(A.Campaign, c.json()["id"]).status == "draft" and not db.scalar(select(func.count()).select_from(M.Order).where(M.Order.kind == "ad_topup", M.Order.user_id == "usr_riya"))
        assert not db.scalar(select(func.count()).select_from(A.AdWalletEntry))
    assert client.get("/ads/slot?place=feed", headers=riya).status_code == 403


def test_the_ads_manager_switches_still_decide(client, riya, closed):
    for off in ({"adsManagerApp": False}, {"adsManagerApp": True, "adsManager": False}):
        closed(**off); assert client.post("/business/account", json=SHOP, headers=riya).status_code == 403, off


def test_with_payments_open_the_admins_ads_stop_holds(client, riya, closed, monkeypatch):
    """A13: "ads" off by the admin stops every advertiser write, also while the Ads Manager section is ON."""
    monkeypatch.delenv("NO_PAYMENTS"); closed(ads=False)
    r = client.post("/business/account", json=SHOP, headers=riya); assert r.status_code == 403 and "switched off" in r.json()["detail"]
