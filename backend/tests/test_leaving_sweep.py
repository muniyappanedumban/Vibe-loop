"""tests/leaving_sweep.py run as a case: about 115 s for the first round on SQLite."""
from tests import leaving_sweep as L

def nobody_leaving_or_erased_comes_out(S):
    r = L.run(S); print("GETs", r["routes"], "covered", len(r["ordinary"]), "suspended shown", len(r["suspended"]))
    assert len(r["ordinary"]) >= L.COVERED, (len(r["ordinary"]), r["uncovered"])
    assert r["stranger"] == [], r["stranger"]      # a stranger: nowhere at all
    assert set(r["leaving"]) <= set(L.SHOWN), sorted(set(r["leaving"]) - set(L.SHOWN))
    assert set(r["erased"]) <= set(L.SHOWN) | L.ERASED and not set(r["strangerErased"]) - L.ERASED, (sorted(set(r["erased"]) - set(L.SHOWN)), r["strangerErased"])
CASES = [nobody_leaving_or_erased_comes_out]
def test_rule(client):
    from app.db import SessionLocal
    nobody_leaving_or_erased_comes_out(SessionLocal)
