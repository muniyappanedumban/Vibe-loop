"""R96 (owner: everything admin-controlled): vibeloop5's limits are admin keys with the old values as defaults, and the admin value is what applies."""
from app.db import SessionLocal
from app.user_app import setting, BY_PATH

OLD = {"limits.supportReopenDays": 7, "limits.shopTagsMax": 5, "limits.bookingHoldMin": 30, "limits.adsMaxBrands": 20, "limits.campaignMaxAudience": 200000, "limits.adLeadRetentionDays": 90}


def test_defaults_are_the_old_constants(client):
    with SessionLocal() as db:
        for k, v in OLD.items(): assert k in BY_PATH and setting(db, k) == v, k


def test_admin_value_applies_and_lead_retention_never_passes_90(client, admin):
    b = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    r = client.put("/admin/config/base", json={**b, "limits": {**(b.get("limits") or {}), "adsMaxBrands": 3, "adLeadRetentionDays": 30, "supportReopenDays": 2}}, headers=admin)
    assert r.status_code == 200, r.text
    from app.routes_ad_creatives import lead_days
    with SessionLocal() as db:
        assert setting(db, "limits.adsMaxBrands") == 3 and setting(db, "limits.supportReopenDays") == 2 and lead_days(db) == 30
    assert client.put("/admin/config/base", json={**b, "limits": {**(b.get("limits") or {}), "adLeadRetentionDays": 365}}, headers=admin).status_code in (400, 422)   # past the legal maximum
