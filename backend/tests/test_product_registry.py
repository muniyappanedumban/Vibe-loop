"""R170 ProductRegistry on the Our apps registry: ownership kept apart from ad authorisation, maker-checker for every change, an
immediate quick stop, and what the ad engine reads (app_family.product / products)."""
from app.db import SessionLocal
from tests.test_app_family import approve_all, second_staff

PLAY = "https://play.google.com/store/apps/details?id=in.vibeloop.shop"
def rec(**product): return {"name": "Shop", "enabled": False, "android": {"url": PLAY}, "where": {"scope": "global"}, "reason": "product record",
                            "product": {"ownership": "platform", "androidPackage": "in.vibeloop.shop", "campaignTypes": ["app_installs"], "zones": ["z_bengaluru"], **product}}


def test_a_product_needs_a_second_person_and_ownership_is_not_permission(client, admin):
    from app import routes_app_family as F
    assert client.put("/admin/app-family/apps/shop", headers=admin, json=rec(status="active")).status_code == 200
    with SessionLocal() as db: p0 = F.product(db, "shop"); assert p0 is None or p0["status"] == "inactive"      # pending: nothing is active before approval
    approve_all(client, second_staff(client))
    with SessionLocal() as db:
        p = F.product(db, "shop")
        assert p["ownership"] == "platform" and p["status"] == "active" and p["adAuthorised"] is False and p["zones"] == ["z_bengaluru"] and p["links"]["android"] == PLAY
        assert F.products(db) == []                                                            # registered and owned, but not authorised for ads
        assert [x["id"] for x in F.products(db, authorised_only=False, ownership="platform")][:1]


def test_authorised_runs_and_the_quick_stop_needs_nobody_else(client, admin):
    from app import routes_app_family as F
    client.put("/admin/app-family/apps/nxaride", headers=admin, json={**rec(status="active", adAuthorised=True), "name": "NXA Ride"}); approve_all(client, second_staff(client))
    with SessionLocal() as db: assert "nxaride" in [x["id"] for x in F.products(db)]
    assert client.post("/admin/app-family/apps/nxaride/pause", headers=admin, json={"reason": "stop now"}).json() == {"id": "nxaride", "paused": True}
    with SessionLocal() as db: assert "nxaride" not in [x["id"] for x in F.products(db)] and F.product(db, "nxaride")["paused"] is True
    assert client.post("/admin/app-family/apps/shopkartx/pause", headers=admin, json={"reason": "x stop"}).status_code == 404


def test_bad_values_are_refused(client, admin):
    assert client.put("/admin/app-family/apps/extone", headers=admin, json=rec(ownership="mine")).status_code == 422
    assert client.put("/admin/app-family/apps/extone", headers=admin, json=rec(androidPackage="not a package")).status_code == 422
    assert client.put("/admin/app-family/apps/extone", headers=admin, json=rec(iosAppId="abc")).status_code == 422
    assert client.put("/admin/app-family/apps/extone", headers=admin, json=rec(campaignTypes=["spam"])).status_code == 422


def test_ad_rights_always_need_a_second_person(client, admin):
    """vibeloop2 review: with the second person switched off for Our Apps, a change to adAuthorised / ownership / advertiserId still waits."""
    from app import models as M
    from app.routes_app_family import NS
    with SessionLocal() as db: db.merge(M.KV(ns=NS, key="policy", value={"secondPerson": False})); db.commit()
    plain = client.put("/admin/app-family/apps/shop", headers=admin, json=rec(status="active")).json()
    assert plain["needsSecond"] is False                                                           # an ordinary change: the owner's switch decides
    assert client.post(f"/admin/app-family/changes/{plain['id']}/approve", headers=admin, json={"note": "mine"}).status_code == 200
    auth = client.put("/admin/app-family/apps/shop", headers=admin, json=rec(status="active", adAuthorised=True)).json()
    owner = client.put("/admin/app-family/apps/shop", headers=admin, json=rec(status="active", ownership="partner")).json()
    for ch in (auth, owner):
        assert ch["needsSecond"] is True
        assert client.post(f"/admin/app-family/changes/{ch['id']}/approve", headers=admin, json={"note": "mine"}).status_code == 403
