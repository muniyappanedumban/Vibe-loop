"""Super Admin governance (features.adminGovernance, OFF): the owner's role and verb map against perms, the waiting list, health, refused ad views."""
from app.db import SessionLocal
from app.governance import SPEC, role_map
from tests.test_shop_ads import sw  # noqa: F401

def test_off_by_default(client, admin):
    for p in ("waiting", "roles", "health", "refused-ads"): assert client.get(f"/admin/governance/{p}", headers=admin).status_code == 404

def test_the_verb_map_matches_perms():
    with SessionLocal() as db: m = role_map(db)
    v = lambda r, area: set(m[r]["areas"].get(area, []))  # noqa: E731
    assert set(SPEC) >= {"Super Admin", "Customer", "Vendor", "Driver", "Advertiser"}
    for who in ("Customer", "Vendor", "Driver", "Advertiser"): assert m[who]["areas"] == {}                       # no admin verb at all
    assert {"view", "create", "edit", "approve", "reject", "suspend", "export"} <= v("Super Admin", "users") and "configure" in v("Super Admin", "config")
    assert "refund" in v("Finance Approver", "refunds") and "refund" not in v("Refund Operator", "refunds") and "edit" in v("Refund Operator", "refunds")   # prepares, never signs off
    assert "refund" not in v("Support Agent", "refunds") and v("Support Agent", "users") == {"view"}
    assert v("Read-only", "users") == {"view"} and not any({"create", "edit", "approve"} & set(x) for x in m["Read-only"]["areas"].values())
    assert v("Auditor", "audit") == {"view"} and not any(set(x) - {"view"} for x in m["Auditor"]["areas"].values())
    assert "approve" in v("Campaign Reviewer", "adreview") and "edit" not in v("Campaign Reviewer", "marketing")
    assert "configure" in v("Operations Admin", "config") and "configure" not in v("Moderator", "config")
    assert "suspend" in v("Security Admin", "users") and "suspend" not in v("Analyst", "users")

def test_lists_answer_and_respect_permissions(client, admin, riya, sw):
    sw("adminGovernance")
    assert client.get("/admin/governance/roles", headers=riya).status_code == 403
    r = client.get("/admin/governance/roles", headers=admin).json(); assert r["roles"]["Customer"]["areas"] == {} and len(r["verbs"]) == 9
    w = client.get("/admin/governance/waiting", headers=admin).json(); assert {"rows", "total"} <= set(w) and any(x["kind"] == "open reports" for x in w["rows"])
    h = client.get("/admin/governance/health", headers=admin).json(); assert {m["key"] for m in h["modules"]} >= {"hush", "glow", "adsApp"}
    assert "campaigns" in client.get("/admin/governance/refused-ads", headers=admin).json()
