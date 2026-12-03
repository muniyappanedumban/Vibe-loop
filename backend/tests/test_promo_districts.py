"""A promotion's districts were accepted and then not saved, so one meant for a single district was shown everywhere."""
from app.db import SessionLocal
from app import models as M
from app import promotions as P


def test_districts_are_saved_and_kept_by_a_recheck(client):
    z = {"strict": True, "districts": ["TN:coimbatore"], "excludeDistricts": ["TN:salem"]}
    b = P.PromotionIn(brandId="b", title="Near you", format="card", surfaces=["home"], zone=z)
    with SessionLocal() as db: a = db.query(M.User).first()
    p = P.Promotion(); P._apply(p, b, a)
    assert p.zone["districts"] == ["TN:coimbatore"] and p.zone["excludeDistricts"] == ["TN:salem"]
    assert P._as_input(p).zone.districts == ["TN:coimbatore"]
    assert P._zone_ok(p.zone, set(), "IN", "TN", "", "TN:coimbatore") and not P._zone_ok(p.zone, set(), "IN", "TN", "", "TN:madurai")
