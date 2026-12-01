import pytest
"""#348 badge types: off by default, admin switch, 18+, one open request, staff decides (payment never buys
approval), 'unable'/withdraw refunds a paid review, review SKUs proposed/off, no self-review."""
from app.db import SessionLocal
from app import models as M, badges as B, price_book as PB
pytestmark = pytest.mark.usefixtures("dated")   # adult-only gates ask a known age; the seed has none on purpose


def test_badge_flow(client, admin, riya):
    assert client.get("/badges/types").json() == []
    assert client.post("/me/badges/creator/apply", json={}, headers=riya).status_code == 403
    assert client.put("/admin/badges/types/creator", json={"enabled": True}, headers=riya).status_code == 403
    assert client.put("/admin/badges/types/creator", json={"enabled": True, "label": "Creator"}, headers=admin).json()["enabled"]
    t = client.get("/badges/types").json(); assert t[0]["type"] == "creator" and t[0]["paid"] is False
    assert client.post("/me/badges/creator/apply", json={"note": "I make reels"}, headers=riya).json()["status"] == "pending"
    assert client.post("/me/badges/creator/apply", json={}, headers=riya).status_code == 409
    reqs = client.get("/admin/badges/requests", headers=admin).json(); r = next(x for x in reqs if x["type"] == "creator")
    assert client.post(f"/admin/badges/requests/creator/{r['user']}", json={"decision": "approve", "reason": "ok"}, headers=riya).status_code == 403
    assert client.post(f"/admin/badges/requests/creator/{r['user']}", json={"decision": "approve", "reason": "real creator"}, headers=admin).json()["status"] == "approved"
    me = client.get("/me/badges", headers=riya).json(); assert "creator" in me["badges"] and me["verified"]
    assert client.post("/me/badges/creator/apply", json={}, headers=riya).status_code == 409
    assert client.post(f"/admin/badges/creator/{r['user']}/revoke", json={"reason": "bad"}, headers=admin).status_code == 422
    assert client.post(f"/admin/badges/creator/{r['user']}/revoke", json={"reason": "impersonation found"}, headers=riya).status_code == 403
    assert client.post(f"/admin/badges/creator/{r['user']}/revoke", json={"reason": "impersonation found"}, headers=admin).json()["status"] == "revoked"
    me = client.get("/me/badges", headers=riya).json(); assert "creator" not in me["badges"] and not me["verified"]
    assert client.post(f"/admin/badges/creator/{r['user']}/revoke", json={"reason": "again please"}, headers=admin).status_code == 409
    client.put("/admin/badges/types/creator", json={"enabled": False}, headers=admin)
    db = SessionLocal(); u = db.get(M.User, r["user"]); p = dict(u.profile); p.pop("badges", None); u.profile = p; u.badge = False; db.commit(); db.close()


def test_teen_refused_and_withdraw(client, admin, riya):
    client.put("/admin/badges/types/business", json={"enabled": True}, headers=admin)
    try:
        db = SessionLocal(); u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "teen": True}; db.commit(); db.close()
        assert client.post("/me/badges/business/apply", json={}, headers=riya).status_code == 403
        db = SessionLocal(); u = db.get(M.User, "usr_riya"); u.profile = {k: v for k, v in u.profile.items() if k != "teen"}; db.commit(); db.close()
        assert client.post("/me/badges/business/apply", json={}, headers=riya).status_code == 200
        assert client.post("/me/badges/business/withdraw", headers=riya).json()["status"] == "withdrawn"
        assert client.post("/me/badges/business/withdraw", headers=riya).status_code == 409
    finally:
        client.put("/admin/badges/types/business", json={"enabled": False}, headers=admin)


def test_review_skus_off_and_fee_skus():
    codes = {PB.code_of(s, n) for s, _, n, *_ in PB.SEED}
    assert {B.sku(t) for t in B.TYPES} <= codes and PB.status_of("badges") == "proposed"
    assert {"ads.campaign_platform_fee", "ads.agency_seat_setup", "ads.agency_managed_campaign_fee",
            "ads.assisted_campaign_setup", "ads.creative_design_service", "ads.ads_consulting_session"} <= codes
    import pytest
    from fastapi import HTTPException
    with pytest.raises(HTTPException): PB.check_live("badges", B.sku("creator"), 4900, True)
