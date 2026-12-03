"""EM-19-024 action-level permissions: delete / approve / export are implied by area write (no change for existing roles)
and can be withheld per role by listing actions or <area>.limited."""
from app import models as M
from app.db import SessionLocal
from app.perms import expand_actions
from tests.conftest import login

def test_expand_is_backward_compatible():
    assert {"users.delete", "users.approve", "users.export"} <= expand_actions({"users.read", "users.write"})
    lim = expand_actions({"users.read", "users.write", "users.limited"})
    assert "users.delete" not in lim and "users.limited" not in lim and "users.write" in lim
    assert expand_actions({"users.write", "users.export"}) & {"users.delete", "users.approve"} == set()
    assert "audit.export" not in expand_actions({"audit.read"})

def test_limited_role_blocks_delete_and_export(client, admin):
    h = login(client, "u1@demo.vibeloop.app")
    with SessionLocal() as db:
        db.get(M.User, client.get("/me", headers=h).json()["id"]).role = "security_admin"; db.commit()
    r = client.get("/admin/roles", headers=admin).json(); assert "users.delete" in r["actions"]["permissions"]
    base = [p for p in r["matrix"]["security_admin"] if not p.endswith((".delete", ".approve", ".export"))]
    assert client.put("/admin/roles/security_admin", headers=admin, json={"perms": base + ["privacy.limited"]}).status_code == 200
    mine = client.get("/admin/me/permissions", headers=h).json()["perms"]
    assert "privacy.export" not in mine and "privacy.read" in mine
    assert client.get("/admin/privacy/users/usr_riya/export", headers=h).status_code == 403
    assert client.put("/admin/roles/security_admin", headers=admin, json={"perms": base + ["privacy.export"]}).status_code == 200
    assert client.get("/admin/privacy/users/usr_riya/export", headers=h).status_code != 403

def test_section14_roles(client, admin):
    """translator manages language packs only; campaign_reviewer reviews only; read_only reads but not audit/security/finance."""
    from app.perms import DEFAULT_MATRIX, expand_actions
    t, cr, ro = (expand_actions(set(DEFAULT_MATRIX[r])) for r in ("translator", "campaign_reviewer", "read_only"))
    assert "languages.write" in t and not any(p.startswith(("config.", "finance.", "users.")) for p in t)
    assert "adreview.write" in cr and "marketing.write" not in cr and not any(p.startswith("finance.") for p in cr)
    assert all(p.endswith(".read") for p in ro) and not any(p.split(".")[0] in ("audit", "security", "finance") for p in ro)
    h = login(client, "u3@demo.vibeloop.app")
    with SessionLocal() as db: db.get(M.User, client.get("/me", headers=h).json()["id"]).role = "campaign_reviewer"; db.commit()
    assert client.get("/admin/money/settings", headers=h).status_code == 403                     # no finance
    assert client.post("/admin/campaigns/nope/review", headers=h, json={"action": "approve"}).status_code in (404, 422)   # allowed to try a review

def test_finance_roles_and_money_step_up(client, admin):
    from app.perms import DEFAULT_MATRIX, expand_actions
    from tests.test_stepup import stale
    from tests.test_trust_safety import cfg
    g = {r: expand_actions(set(DEFAULT_MATRIX[r])) for r in ("finance_viewer", "pricing_editor", "finance_approver", "refund_operator", "payout_approver", "ads_operator")}
    assert all(p.endswith(".read") for p in g["finance_viewer"])
    assert "pricing.write" in g["pricing_editor"] and "pricing.approve" not in g["pricing_editor"]
    assert {"pricing.approve", "refunds.approve", "payouts.approve"} <= g["finance_approver"]
    assert "refunds.write" in g["refund_operator"] and "refunds.approve" not in g["refund_operator"]
    assert "payouts.approve" in g["payout_approver"] and not any(p.startswith("pricing.") and not p.endswith(".read") for p in g["payout_approver"])
    assert "marketing.write" in g["ads_operator"] and "marketing.approve" not in g["ads_operator"] and not any(p.startswith("finance.") for p in g["ads_operator"])
    cfg(client, admin, {"security": {"stepUp": True}})
    r = client.put("/admin/money/settings", headers=stale(admin), json={"money": True})        # money change, old sign-in
    assert r.status_code == 401 and r.json()["detail"]["scope"] == "payment"
    assert client.get("/admin/money/settings", headers=stale(admin)).status_code == 200          # reading is fine

def test_finance_read_still_reads_split_money_areas():
    from app.perms import DEFAULT_MATRIX, expand_actions
    for role in ("analyst", "compliance_officer", "ads_manager"):
        g = expand_actions(set(DEFAULT_MATRIX[role]))
        assert {"pricing.read", "refunds.read", "payouts.read"} <= g and "payouts.write" not in g

def test_who_reviews_ads_can_open_the_lists_and_nothing_else(client, admin):
    from app import models_ads as A
    from tests.test_admin_roles import as_role
    with SessionLocal() as db:
        db.add(A.Advertiser(id="rv_a", owner_id="usr_riya", business_name="B", email="b@e.com", category="food", status="verified")); db.flush()
        db.add(A.Campaign(id="rv_c", advertiser_id="rv_a", name="c", placements=["feed"], targeting={}, creative={}, budget=10_000, start_at=0, end_at=M.now_ms() + 9_999_999, status="pending")); db.commit()
    for role, money in (("campaign_reviewer", False), ("ads_manager", True), ("moderator", True), ("analyst", True)):
        h = as_role(client, role); r = client.get("/admin/ad-campaigns", headers=h); assert r.status_code == 200, role
        assert ("budget" in next(x for x in r.json() if x["id"] == "rv_c")) is money, role
        assert client.get("/admin/ads/creatives", headers=h).status_code == 200, role
    for role in ("campaign_reviewer", "ads_manager"):
        h = as_role(client, role); assert [client.get(p, headers=h).status_code for p in ("/admin/reports", "/admin/ads/brand-safety")] == [403, 403]      # no other part of moderation
    assert client.get("/admin/ad-campaigns", headers=as_role(client, "translator")).status_code == 403
