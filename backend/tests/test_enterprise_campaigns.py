"""One company campaign becomes ordinary ones: the parts add up, all or none are sent, nobody reaches past their part, and an approval is for exactly what was asked."""
import pytest
from sqlalchemy import select
from app import models as M, models_ads as A
from app.db import SessionLocal
from app.enterprise_models import EntApproval, EntBranch, EntCampaign, EntCampaignItem, EntScope
from tests.test_enterprise import brand, member, on as _on      # noqa: F401
from tests.test_enterprise_budgets import co, limits      # noqa: F401
pytestmark = pytest.mark.usefixtures("dated"); on = _on

@pytest.fixture
def camp(client, admin, co, monkeypatch):
    from app import enterprise_budgets as EB, routes_advertisers as RA
    from app.config_resolver import BASE
    from app.enterprise_models import EntCompany
    monkeypatch.setitem(RA.RADIUS_DEFAULTS, "enabled", True)
    for k in ("entCampaigns", "payments"): monkeypatch.setitem(BASE["features"], k, True)
    monkeypatch.setattr(RA, "spending_open", lambda db, u: None)      # live money stays shut in tests too; its own gate is tested with the ads
    with SessionLocal() as db:
        x = db.get(EntCompany, co); x.features = {**x.features, "ads": True, "campaigns": True, "glow": True, "budgets": True, "hush": False}
        db.get(A.Advertiser, co).status = "verified"; db.commit()
    limits(client, admin, co, monthlySpend=50_000_000, approvalAbove=50_000_000); return co

def branch(cid, b, code, zone="", **k):
    with SessionLocal() as db: r = EntBranch(company_id=cid, brand_id=b, code=code, name=f"Shop {code}", zone=zone, **k); db.add(r); db.commit(); return r.id

def plan(budget=100_000, split="brand", shares=None, **scope):
    n = M.now_ms(); s = {"all": False, "brandIds": [], "branchIds": [], "zones": [], **scope}
    return {"name": "Monsoon", "scope": s, "split": split, "budget": budget, "shares": shares, "plan": {"startAt": n, "endAt": n + 7 * 86_400_000, "creative": {"headline": "Fresh"}}}

def scoped(cid, uid, **k):
    with SessionLocal() as db:
        db.execute(EntScope.__table__.delete().where(EntScope.company_id == cid, EntScope.user_id == uid))
        db.add(EntScope(company_id=cid, user_id=uid, **{"brand_ids": [], "branch_ids": [], "zones": [], **k})); db.commit()

def made(cid):
    with SessionLocal() as db: return list(db.scalars(select(A.Campaign).where(A.Campaign.advertiser_id == cid).order_by(A.Campaign.name)))


def test_by_brand_the_parts_add_up_and_wait_for_review(client, riya, camp):
    ids = [brand(camp, n) for n in ("Aa Foods", "Bb Foods", "Cc Foods")]
    r = client.post("/ent/campaigns", json=plan(300_001, all=True), headers=riya); assert r.status_code == 200, r.text
    i = r.json()["id"]; assert made(camp) == []      # a plan is not a campaign yet
    s = client.post(f"/ent/campaigns/{i}/send", headers=riya); assert s.status_code == 200, s.text
    assert s.json()["status"] == "sent" and client.post(f"/ent/campaigns/{i}/send", headers=riya).status_code == 409
    m = made(camp); assert [c.budget for c in m] == [100_001, 100_000, 100_000] and {c.status for c in m} == {"pending"} and [c.creative["brandId"] for c in m] == ids
    assert client.put(f"/ent/campaigns/{i}", json=plan(all=True), headers=riya).status_code == 409
    rep = client.get(f"/ent/campaigns/{i}/report?by=brand", headers=riya).json(); assert len(rep["rows"]) == 3 and sum(x["budget"] for x in rep["rows"]) == 300_001
    out = client.post(f"/ent/campaigns/{i}/stop", headers=riya).json(); assert out["status"] == "stopped" and {p["status"] for p in out["parts"]} == {"cancelled"}


def test_by_branch_each_is_aimed_at_its_own_place(client, riya, camp):
    b = brand(camp, "Aa Foods"); x = branch(camp, b, "N1", "North", lat=13.1, lng=80.2, radius_m=3000); y = branch(camp, b, "S1", "South", city="Madurai"); z = branch(camp, b, "S2", "South", status="closed")
    assert client.post("/ent/campaigns/check", json=plan(split="branch", branchIds=[x, z]), headers=riya).status_code == 404
    c = client.post("/ent/campaigns/check", json=plan(split="branch", all=True), headers=riya).json(); assert c["errors"] == 0 and len(c["parts"]) == 2
    i = client.post("/ent/campaigns", json=plan(110_000, split="branch", shares={x: 60_000, y: 50_000}, all=True), headers=riya).json()["id"]
    assert client.post("/ent/campaigns", json=plan(split="branch", shares={x: 60_000, y: 50_000}, all=True), headers=riya).status_code == 400
    r = client.post(f"/ent/campaigns/{i}/send", headers=riya); assert r.status_code == 200, r.text
    m = {c.name[-2:]: c for c in made(camp)}; assert m["N1"].budget == 60_000 and m["N1"].targeting["radius"]["km"] == 3 and m["S1"].targeting["cities"] == ["Madurai"]
    with SessionLocal() as db: assert {(k.branch_id, k.zone) for k in db.scalars(select(EntCampaignItem).where(EntCampaignItem.ent_id == i))} == {(x, "North"), (y, "South")}


def test_too_little_money_sends_none(client, admin, riya, camp):
    brand(camp, "Aa Foods"); brand(camp, "Bb Foods"); i = client.post("/ent/campaigns", json=plan(20_000_000, all=True), headers=riya).json()["id"]
    assert client.post(f"/ent/campaigns/{i}/send", headers=riya).status_code == 402 and made(camp) == []
    assert client.get(f"/ent/campaigns/{i}", headers=riya).json()["status"] == "draft"


def test_one_persons_part_is_never_widened(client, riya, camp):
    a, b = brand(camp, "Aa Foods"), brand(camp, "Bb Foods"); n = branch(camp, a, "N1", "North", city="Chennai"); branch(camp, a, "S1", "South", city="Madurai")
    h, uid = member(client, riya, "u3@demo.vibeloop.app", "manager"); scoped(camp, uid, zones=["North"])
    assert client.post("/ent/campaigns", json=plan(all=True, split="branch"), headers=h).status_code == 403
    assert client.post("/ent/campaigns", json=plan(brandIds=[a], split="branch"), headers=h).status_code == 403      # brand A has a shop in the South too
    assert client.post("/ent/campaigns", json=plan(brandIds=[b]), headers=h).status_code == 404
    mine = client.post("/ent/campaigns", json=plan(zones=["North"], split="branch"), headers=h); assert mine.status_code == 200, mine.text
    theirs = client.post("/ent/campaigns", json=plan(all=True), headers=riya).json()["id"]
    for m, p in (("GET", ""), ("POST", "/send"), ("POST", "/stop"), ("GET", "/report")): assert client.request(m, f"/ent/campaigns/{theirs}{p}", headers=h).status_code == 404
    assert [c["id"] for c in client.get("/ent/campaigns", headers=h).json()["items"]] == [mine.json()["id"]]
    scoped(camp, uid); assert client.get("/ent/campaigns", headers=h).json()["items"] == []


def test_an_approval_is_for_what_was_asked(client, admin, riya, camp):
    limits(client, admin, camp, approvalAbove=0); brand(camp, "Aa Foods"); h, uid = member(client, riya, "u3@demo.vibeloop.app", "admin")
    i = client.post("/ent/campaigns", json=plan(all=True), headers=riya).json()["id"]; s = client.post(f"/ent/campaigns/{i}/send", headers=riya).json()
    assert s["status"] == "waiting" and made(camp) == [] and client.post(f"/ent/campaigns/{i}/send", headers=riya).status_code == 409
    assert client.post(f"/ent/approvals/{s['approvalId']}", json={"approve": True}, headers=riya).status_code == 403
    client.put(f"/ent/campaigns/{i}", json=plan(200_000, all=True), headers=riya)      # changed while it waited
    assert client.post(f"/ent/approvals/{s['approvalId']}", json={"approve": True}, headers=h).status_code == 409 and made(camp) == []
    s = client.post(f"/ent/campaigns/{i}/send", headers=riya).json(); assert client.post(f"/ent/approvals/{s['approvalId']}", json={"approve": False, "note": "Too much"}, headers=h).json()["status"] == "refused"
    assert client.get(f"/ent/campaigns/{i}", headers=riya).json()["status"] == "draft"      # refused: it can be asked again
    s = client.post(f"/ent/campaigns/{i}/send", headers=riya).json(); r = client.post(f"/ent/approvals/{s['approvalId']}", json={"approve": True}, headers=h); assert r.json()["status"] == "approved", r.text
    assert [c.budget for c in made(camp)] == [200_000] and client.get(f"/ent/campaigns/{i}", headers=riya).json()["status"] == "sent"


def test_off_and_hush_not_allowed(client, riya, camp, monkeypatch):
    from app.config_resolver import BASE
    brand(camp, "Aa Foods"); p = plan(all=True); p["plan"]["placements"] = ["hush_inbox"]; assert client.post("/ent/campaigns", json=p, headers=riya).status_code == 403
    monkeypatch.setitem(BASE["features"], "entCampaigns", False); assert client.get("/ent/campaigns", headers=riya).status_code == 404 and client.post("/ent/campaigns", json=plan(all=True), headers=riya).status_code == 404


def direct(b, budget):
    n = M.now_ms(); return {"name": "By the ordinary page", "type": "profile_promotion", "objective": "reach", "creative": {"headline": "Hi", "brandId": b}, "budget": budget, "startAt": n, "endAt": n + 7 * 86_400_000, "targeting": {}, "placements": ["feed"]}


def test_the_ordinary_pages_keep_the_companys_limit(client, admin, riya, camp):
    """Small ones add up over a day, the same money is never counted twice, and more than the limit needs the panel."""
    b = brand(camp, "Aa Foods"); limits(client, admin, camp, approvalAbove=100_000); P = "/business/campaigns"
    r = client.post(P, json={**direct(b, 60_000), "creative": {"headline": "Hi"}}, headers=riya); assert r.status_code == 400 and "brand" in r.json()["detail"]      # a brand, always
    i, j = [client.post(P, json=direct(b, 60_000), headers=riya).json()["id"] for _ in range(2)]
    assert client.post(f"{P}/{i}/submit", headers=riya).status_code == 200; r = client.post(f"{P}/{j}/submit", headers=riya); assert r.status_code == 403 and "second person" in r.json()["detail"]
    with SessionLocal() as db: assert db.get(A.Campaign, j).status == "draft"; db.get(A.Campaign, i).status = "changes"; db.commit()
    assert client.post(f"{P}/{i}/submit", headers=riya).status_code == 200      # sent back and sent again: counted once


def test_an_approved_part_goes_again_for_the_same_money_and_brand_only(client, admin, riya, camp):
    limits(client, admin, camp, approvalAbove=0); a, b = brand(camp, "Aa Foods"), brand(camp, "Bb Foods"); h, _ = member(client, riya, "u3@demo.vibeloop.app", "admin"); P = "/business/campaigns"
    i = client.post("/ent/campaigns", json=plan(100_001, brandIds=[a, b]), headers=riya).json()["id"]; s = client.post(f"/ent/campaigns/{i}/send", headers=riya).json(); client.post(f"/ent/approvals/{s['approvalId']}", json={"approve": True}, headers=h)
    with SessionLocal() as db:
        k = db.scalar(select(EntCampaignItem.campaign_id).where(EntCampaignItem.ent_id == i, EntCampaignItem.brand_id == a)); c = db.get(A.Campaign, k); c.status = "changes"; n = c.budget; db.commit()
    assert client.put(f"{P}/{k}", json=direct(b, n), headers=riya).status_code == 409 and client.put(f"{P}/{k}", json=direct(a, n), headers=riya).status_code == 200
    assert client.post(f"{P}/{k}/submit", headers=riya).status_code == 200
    with SessionLocal() as db: db.get(A.Campaign, k).status = "changes"; db.commit()
    assert client.put(f"{P}/{k}", json=direct(a, n + 100), headers=riya).status_code == 200 and client.post(f"{P}/{k}/submit", headers=riya).status_code == 403
