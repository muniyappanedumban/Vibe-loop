from sqlalchemy import select
"""R177: a running campaign's budget change. Off = 404. Owner raises within the wallet; a raise above the wallet is refused;
a change below what is spent is refused; a big raise waits for a second person; the change is logged and told to the business."""
import pytest
from app import models as M
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_ad_creatives import setup, go_live, fake_provider  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")


def _active(client, admin, riya):
    a, cp = setup(client, admin, riya); go_live(client, admin, riya, cp)
    with SessionLocal() as db:
        c = db.get(__import__("app.models_ads", fromlist=["Campaign"]).Campaign, cp["id"])
        c.status = "active"; c.spent = 0; db.commit()
    return cp


def test_off_by_default_and_registered(client, admin, riya):
    assert BASE["features"]["adsBudgetChange"] is False
    cp = _active(client, admin, riya)
    assert client.put(f"/business/campaigns/{cp['id']}/budget", headers=riya, json={"budget": 50000, "reason": "more reach"}).status_code == 404


def test_owner_lowers_raises_within_wallet_and_refusals(client, admin, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "adsBudgetChange", True); cache.clear()
    cp = _active(client, admin, riya)
    url = f"/business/campaigns/{cp['id']}/budget"
    assert client.put(url, headers=riya, json={"budget": 0, "reason": "x"}).status_code == 422                                # below the minimum
    assert client.put(url, headers=riya, json={"budget": 100000000, "reason": "more than the wallet"}).status_code == 402        # more than the wallet
    with SessionLocal() as db:
        c = db.get(__import__("app.models_ads", fromlist=["Campaign"]).Campaign, cp["id"]); c.spent = 150000; db.commit()
    assert client.put(url, headers=riya, json={"budget": 100000, "reason": "below what is spent"}).status_code == 409      # below what is spent
    with SessionLocal() as db:
        c = db.get(__import__("app.models_ads", fromlist=["Campaign"]).Campaign, cp["id"]); c.spent = 0; db.commit()
    cut = client.put(url, headers=riya, json={"budget": 200000, "reason": "smaller test"})
    assert cut.status_code == 200, cut.text
    with SessionLocal() as db:
        notes = db.query(M.Notice).filter(M.Notice.kind == "business", M.Notice.title.like("Budget changed:%")).all()
        assert notes and any("smaller test" in n.body for n in notes)                                                             # told to the business
        from app.models import Audit
        assert db.query(Audit).filter(Audit.action == "campaign.budget").count() >= 1                                              # logged


def _member(client, riya, role):
    from tests.test_org import me
    from tests.conftest import login
    h = login(client, "u1@demo.vibeloop.app")
    o = client.post("/org/members", headers=riya, json={"handle": me(client, h)["handle"], "role": role}).json()
    client.post(f"/org/invites/{o['orgId']}/accept", headers=h)
    return h


def test_only_the_owner_raises_a_team_member_can_lower(client, admin, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "adsBudgetChange", True); cache.clear()
    cp = _active(client, admin, riya)
    h = _member(client, riya, "campaign_manager")
    url = f"/business/campaigns/{cp['id']}/budget"
    assert client.put(url, headers=h, json={"budget": 400000, "reason": "team raise"}).status_code == 403      # raise: owner only
    with SessionLocal() as db:
        from app.models_ads import Campaign
        assert db.get(Campaign, cp["id"]).budget == 300000                                                       # refused raise changed nothing
    assert client.put(url, headers=h, json={"budget": 200000, "reason": "team lowers"}).status_code == 200      # lower: campaigns.write


def test_a_big_raise_waits_for_a_second_person_and_runs_the_checks_again(client, admin, riya, monkeypatch):
    from tests.test_makerchecker import finance_staff
    monkeypatch.setitem(BASE["features"], "adsBudgetChange", True); cache.clear()
    cp = _active(client, admin, riya)
    pol = client.put("/admin/ads/policy", headers=admin, json={"budgetSecondPersonAbove": 100}); assert pol.status_code == 200, pol.text
    url = f"/business/campaigns/{cp['id']}/budget"
    r = client.put(url, headers=riya, json={"budget": 400000, "reason": "more reach please"})
    assert r.status_code == 202, r.text
    with SessionLocal() as db:
        from app.models_ads import Campaign
        assert db.get(Campaign, cp["id"]).budget == 300000                                                       # nothing changed yet
    two = finance_staff(client)
    rid = r.json()["request"]["id"]
    assert client.post(f"/admin/approvals/requests/{rid}/approve", headers=two, json={}).json()["status"] == "executed"
    with SessionLocal() as db:
        from app.models_ads import Campaign
        assert db.get(Campaign, cp["id"]).budget == 400000


def test_two_raises_on_one_wallet_do_not_both_pass(client, admin, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "adsBudgetChange", True); cache.clear()
    cp = _active(client, admin, riya)
    from app import models_ads as MA
    from app.routes_advertisers import wallet
    with SessionLocal() as db:
        W = None
        adv_id = db.get(MA.Campaign, cp["id"]).advertiser_id
        W = wallet(db, adv_id)
        src = db.get(MA.Campaign, cp["id"])
        data = {col.name: getattr(src, col.name) for col in MA.Campaign.__table__.columns if col.name != "id"}
        data.update(name="Second", budget=100000, spent=0, status="active")
        db.add(MA.Campaign(id=M.nid("cmp"), **data)); db.commit()
        second = db.scalars(select(MA.Campaign).where(MA.Campaign.advertiser_id == adv_id, MA.Campaign.name == "Second")).first().id
    if W <= 400000: pytest.skip("this seed's wallet is too small for the two-raise case")   # the first raise must clear the current 300000
    first = client.put(f"/business/campaigns/{cp['id']}/budget", headers=riya, json={"budget": W - 100000, "reason": "first raise here"})
    assert first.status_code == 200, first.text
    second_raise = client.put(f"/business/campaigns/{second}/budget", headers=riya, json={"budget": W - 100000, "reason": "second raise here"})
    assert second_raise.status_code == 402, second_raise.text      # the wallet is already committed by the first raise


def test_money_set_aside_stops_a_second_campaign_on_the_same_money(client, admin, riya, monkeypatch):
    from app import models_ads as MA
    from app.routes_advertisers import wallet
    cp = _active(client, admin, riya); bill = lambda: client.get("/business/billing", headers=riya).json()  # noqa: E731
    with SessionLocal() as db:
        src = db.get(MA.Campaign, cp["id"]); W = wallet(db, src.advertiser_id); src.budget, src.pricing, src.spent = W, "fixed", 0
        data = {k.name: getattr(src, k.name) for k in MA.Campaign.__table__.columns if k.name != "id"}
        db.add(MA.Campaign(id="cmp_second", **{**data, "name": "Second", "budget": 10000, "status": "draft"})); db.commit()
    send = lambda: client.post("/business/campaigns/cmp_second/submit", headers=riya)  # noqa: E731
    assert "setAside" not in bill()
    monkeypatch.setitem(BASE["features"], "adsSetAside", True); cache.clear()
    b = bill(); assert b["setAside"] == W and b["freeForNew"] == 0 and b["wallet"] == W      # counted, not taken out
    r = send(); assert r.status_code == 402 and "set aside" in r.json()["detail"]
    with SessionLocal() as db: db.get(MA.Campaign, cp["id"]).spent = 10000; db.commit()      # what is spent is no longer set aside
    assert bill()["setAside"] == W - 10000
    assert send().status_code == 200, send().text


def test_hidden_ads_are_listed_and_come_back(client, admin, riya, monkeypatch):
    cp = _active(client, admin, riya); url = "/me/ad-preferences/hidden"
    assert client.post(f"/ads/{cp['id']}/hide", headers=riya).status_code == 200 and client.get(url, headers=riya).status_code == 404      # OFF
    monkeypatch.setitem(BASE["features"], "adsHiddenList", True); cache.clear()
    x = client.get(url, headers=riya).json()["items"]; assert [i["id"] for i in x] == [cp["id"]] and x[0]["business"] and set(x[0]) == {"id", "title", "business"}
    client.delete(f"/ads/{cp['id']}/hide", headers=riya); assert client.get(url, headers=riya).json()["items"] == []
