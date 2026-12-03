"""Queues read oldest first never skip a row saved in the same millisecond as the last one of a page (three lists did: 3 Dec 2026)."""
import pytest
from app import models as M, ad_outcomes as AO
from app.db import SessionLocal
from app.routes_leadforms import LeadForm
from app.trust_models import TrustCheck
pytestmark = pytest.mark.usefixtures("dated")
AT = 1_700_000_000_000

def walk(get):
    """Every id, in pages of 2, following `next`."""
    out, after = [], None
    for _ in range(9):
        r = get({"limit": 2, **({"after": after} if after else {})}); out += [x["id"] for x in r["items"]]; after = r["next"]
        if not after: return out
    raise AssertionError("it never ends")

def test_three_queues(client, admin, riya):
    from tests.test_ad_creatives import setup
    from tests.test_ad_outcomes import outcomes_on
    a, cp = setup(client, admin, riya); outcomes_on(client, admin); ids = {"f": [f"lf_pg{i}" for i in range(5)], "k": [f"tk_pg{i}" for i in range(5)], "e": [f"abe_pg{i}" for i in range(5)]}
    with SessionLocal() as db:
        for i in range(5):
            db.add(LeadForm(id=ids["f"][i], owner_id="usr_riya", name="n", purpose="p", spec={}, status="held", at=AT))
            db.add(TrustCheck(id=ids["k"][i], user_id="usr_riya", kind="maker", docs=[], at=AT))
            db.add(AO.AdBillingEvent(id=ids["e"][i], advertiser_id=a["id"], campaign_id=cp["id"], kind="lead", ref=str(i), dedup_key=f"lead:{i}", amount=1, at=AT))
        db.commit()
    get = lambda url, who: lambda p: client.get(url, params=p, headers=who).json()  # noqa: E731
    assert walk(get("/admin/lead-forms/review", admin)) == ids["f"]
    assert walk(get("/admin/trust/queue", admin)) == ids["k"]
    assert walk(get(f"/business/campaigns/{cp['id']}/billing-events", riya)) == ids["e"]
    assert client.get("/admin/trust/queue?after=x", headers=admin).status_code == 400
