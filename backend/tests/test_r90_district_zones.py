"""R90: zones by district (geo_india ids), include and exclude; the viewer's district comes from their PIN or profile."""
from app.promotions import _zone_ok, Zone
from app import ad_zones as Z
import pytest


def test_district_include_exclude():
    z = {"districts": ["TN:coimbatore"], "strict": True}
    assert _zone_ok(z, set(), "IN", "TN", "", "TN:coimbatore") and not _zone_ok(z, set(), "IN", "TN", "", "TN:chennai")
    assert not _zone_ok(z, set(), "IN", "", "", "")                                  # strict, unknown → never
    assert not _zone_ok({"states": ["TN"], "excludeDistricts": ["TN:chennai"]}, set(), "IN", "TN", "", "TN:chennai")
    assert _zone_ok({"states": ["TN"], "excludeDistricts": ["TN:chennai"]}, set(), "IN", "TN", "", "TN:madurai")


def test_validation_and_clean_keeps_district_only_zones():
    with pytest.raises(Exception): Zone(districts=["coimbatore"])
    assert Z.clean({"zone": {"districts": ["TN:coimbatore"]}})["zone"]["districts"] == ["TN:coimbatore"]


def test_district_from_pin(client):
    from app.db import SessionLocal
    from app import models as M
    from app.geo_india import ensure_seed, GeoPin
    from app.promotions import district_of
    with SessionLocal() as db:
        ensure_seed(db); g = db.query(GeoPin).first()
        if not g: return
        u = M.User(id="usr_dz", email="dz@x.co", handle="@dz", name="dz", password_hash="!", role="creator", profile={"pin": g.pin}, settings={})
        db.add(u); db.flush()
        assert district_of(u) == g.district_id
        db.rollback()
