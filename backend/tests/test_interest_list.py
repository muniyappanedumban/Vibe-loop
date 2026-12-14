"""Staff edit the interests people choose from (test_interests.py): ads match only the ones of the first list."""
from types import SimpleNamespace as NS
from app import ads_auction as AU, interests as I, models as M, routes_advertisers as RA
from app.db import SessionLocal

def test_ads_never_match_an_interest_that_staff_added(client, monkeypatch):
    u = M.User(id="x", social={"interests": ["Food", "Diabetes"]}); assert I.for_ads(u) == {"food"}
    monkeypatch.setattr(AU, "personalized", lambda u, db: True); monkeypatch.setattr(AU, "reporters", lambda db, c: 0)
    q = lambda *t: AU.quality(None, NS(targeting={"interests": list(t)}), u, 0, {"ctrPrior": 1, "reportMinPeople": 5})   # noqa: E731
    assert q("Diabetes") == q("Chess") < q("Food")
    for m in ("_no_sale", "hidden_ads"): monkeypatch.setattr(RA, m, lambda *a: ())
    monkeypatch.setattr(RA.CRV, "servable", lambda *a: True); monkeypatch.setattr(RA.MEAS, "allowed", lambda *a: True)
    c = lambda *t: NS(id="c", creative={}, placements=["feed"], start_at=0, end_at=9, targeting={"interests": list(t)}, spent=0, budget=9, daily_cap=0, pricing="cpc")   # noqa: E731
    with SessionLocal() as db: assert RA.eligible(db, u, c("Food"), "feed", 1) is True and RA.eligible(db, u, c("Diabetes"), "feed", 1) is False      # nobody, not everybody
