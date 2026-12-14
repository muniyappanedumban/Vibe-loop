"""Vibe Reach §03 / §21 / A14: advertiser team roles on every /business/* request, tenant isolation, no privilege
escalation, step-up for money changes."""
from app import models as M
from tests.conftest import login
from tests.test_org import biz, LEGAL, me
from tests.test_trust_safety import cfg
from tests.test_stepup import stale
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # who buys and sells here is an adult; the seed's people have no date

def team(client, admin, riya, role, email="u1@demo.vibeloop.app"):
    biz(client, admin, riya); client.put("/org/legal", headers=riya, json=LEGAL)
    h = login(client, email)
    o = client.post("/org/members", headers=riya, json={"handle": me(client, h)["handle"], "role": role}).json()
    client.post(f"/org/invites/{o['orgId']}/accept", headers=h)
    return h, o["orgId"]

def campaign(client, h, owner=None):
    pid = client.post("/posts", json={"kind": "thought", "text": "ad"}, headers=owner or h).json()["id"]   # the brand's own post
    now = M.now_ms()
    return client.post("/business/campaigns", json={"name": "Chai", "postId": pid, "budget": 60000, "startAt": now + 1000, "endAt": now + 86_400_000}, headers=h)

def test_creative_editor_and_read_only(client, admin, riya):
    ed, _ = team(client, admin, riya, "creative_editor")
    c = campaign(client, riya).json()
    assert client.get("/business/campaigns", headers=ed).status_code == 200                       # sees the brand's campaigns
    assert campaign(client, ed, owner=riya).status_code == 403                                               # can't create campaigns
    assert client.post(f"/business/campaigns/{c['id']}/pause", headers=ed).status_code == 403
    assert client.post("/business/wallet/topup", headers=ed, json={"amount": 100000}).status_code == 403   # no money
    assert client.get("/business/billing", headers=ed).status_code == 403
    assert client.get(f"/business/campaigns/{c['id']}/creatives", headers=ed).status_code == 200

def test_campaign_manager_and_billing_manager(client, admin, riya):
    cm, oid = team(client, admin, riya, "campaign_manager")
    assert campaign(client, cm, owner=riya).status_code == 200
    assert client.get("/business/billing", headers=cm).status_code == 403
    bm = login(client, "u2@demo.vibeloop.app")
    client.post("/org/members", headers=riya, json={"handle": me(client, bm)["handle"], "role": "billing_manager"})
    client.post(f"/org/invites/{oid}/accept", headers=bm)
    assert client.get("/business/billing", headers=bm).status_code == 200
    assert campaign(client, bm, owner=riya).status_code == 403

def test_no_privilege_escalation_and_tenant_isolation(client, admin, riya):
    ro, oid = team(client, admin, riya, "read_only")
    assert client.put(f"/org/members/{me(client, ro)['id']}", headers=ro, json={"role": "admin"}).status_code == 403   # can't promote self
    assert client.post("/org/members", headers=ro, json={"handle": "@someone", "role": "admin"}).status_code == 403
    c = campaign(client, riya).json()
    outsider = login(client, "u3@demo.vibeloop.app")                                           # no workspace at all
    assert client.get("/business/campaigns", headers=outsider).status_code == 404
    assert client.get(f"/business/campaigns/{c['id']}/report", headers=outsider).status_code == 404   # other brand's id → nothing
    assert client.post(f"/business/campaigns/{c['id']}/cancel", headers=outsider).status_code == 404

def test_money_needs_step_up(client, admin, riya):
    bm, _ = team(client, admin, riya, "billing_manager")
    cfg(client, admin, {"security": {"stepUp": True}})
    client.put("/admin/money/settings", json={"money": True, "ads": True, "reason": "test setup"}, headers=admin)   # saving the base settings put money back to off, and a top-up is refused then
    r = client.post("/business/wallet/topup", headers=stale(bm), json={"amount": 100000})
    assert r.status_code == 401 and r.json()["detail"]["scope"] == "payment"
    assert client.post("/business/wallet/topup", headers=bm, json={"amount": 100000}).status_code != 401   # fresh sign-in passes the check

def test_explicit_helper(client, admin, riya):
    from app.db import SessionLocal
    from app.biz_access import biz_can, require_biz
    lo, oid = team(client, admin, riya, "lead_operator"); ro = login(client, "u2@demo.vibeloop.app")
    client.post("/org/members", headers=riya, json={"handle": me(client, ro)["handle"], "role": "read_only"}); client.post(f"/org/invites/{oid}/accept", headers=ro)
    with SessionLocal() as db:
        U = lambda h: db.get(M.User, me(client, h)["id"])
        assert biz_can(db, U(lo), oid, "leads.export") and not biz_can(db, U(ro), oid, "leads.export") and biz_can(db, U(riya), oid, "leads.export")
        assert not biz_can(db, U(lo), "adv_other", "leads.export")
        import pytest
        with pytest.raises(Exception) as e: require_biz(db, U(ro), oid, "leads.export")
        assert getattr(e.value, "status_code", 0) == 403

def test_brand_rules():
    from app.biz_access import need_for, GRANTS
    assert need_for("GET", "/business/brands") == "brands.read"
    for m, p in (("POST", "/business/brands"), ("PUT", "/business/brands/br_1"), ("POST", "/business/brands/br_1/archive")): assert need_for(m, p) == "brands.write"
    assert need_for("DELETE", "/business/brands/br_1") == "owner"                       # not listed → owner/admin only
    writers = {r for r, g in GRANTS.items() if "brands.write" in g}; readers = {r for r, g in GRANTS.items() if "brands.read" in g}
    assert writers == {"owner", "admin", "campaign_manager", "manager", "marketing_manager"} and readers == set(GRANTS)      # marketing manager: R169 §9 (partnerHubRoles)

def test_each_role_reads_what_its_pages_need(client, admin, riya):
    """The Ads Manager's menu follows `can`. Payments and the tax ID are only for roles that may see billing."""
    from app.biz_access import GRANTS, need_for
    assert need_for("GET", "/business/audiences") == "campaigns.read" and need_for("GET", "/business/creatives") == "creatives.read"
    assert need_for("POST", "/business/audiences") == need_for("DELETE", "/business/audiences/aud_1") == "campaigns.write"
    cm, oid = team(client, admin, riya, "campaign_manager")
    for p in ("/business/audiences", "/business/creatives"): assert client.get(p, headers=cm).status_code == 200, p
    from app.db import SessionLocal
    from app import models_ads as A
    with SessionLocal() as db:
        a = db.get(A.Advertiser, oid); a.tax_id = "ABCDE1234F"; db.add(A.AdWalletEntry(advertiser_id=oid, kind="topup", amount=500, idem="t-role-menu", at=M.now_ms())); db.commit()
    mine = client.get("/business/account", headers=riya).json(); theirs = client.get("/business/account", headers=cm).json()
    assert mine["taxId"] == "ABCDE1234F" and mine["walletHistory"] and set(mine["can"]) == GRANTS["owner"]
    assert theirs["taxId"] == "" and theirs["walletHistory"] == [] and set(theirs["can"]) == GRANTS["campaign_manager"]
    ed = login(client, "u2@demo.vibeloop.app")
    client.post("/org/members", headers=riya, json={"handle": me(client, ed)["handle"], "role": "creative_editor"}); client.post(f"/org/invites/{oid}/accept", headers=ed)
    assert client.post("/business/audiences", headers=ed, json={"name": "Near me", "targeting": {}}).status_code == 403
