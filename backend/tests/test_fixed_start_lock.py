"""(/business/ routes via test_ad_billing helpers.) A fixed-price campaign is charged at start under the advertiser's lock: two campaigns of one advertiser starting at once, with money for
only one, never both start (the wallet never goes below zero)."""
import threading
from app.db import SessionLocal
from app import models as M, models_ads as A
from tests.test_ad_billing import setup, advertiser, fake_provider  # noqa: F401
import pytest
pytestmark = pytest.mark.usefixtures("dated")


def test_two_fixed_starts_at_once_only_one_is_charged(client, admin, riya):
    from app.routes_advertisers import start_if_due, wallet
    setup(client, admin)
    a = advertiser(client, admin, riya, topup=300000)               # ₹3000: enough for ONE ₹2000 campaign
    now = M.now_ms()
    with SessionLocal() as db:
        for i in (1, 2):
            db.add(A.Campaign(id=f"cmp_fx{i}", advertiser_id=a["id"], name=f"F{i}", pricing="fixed", budget=200000, status="approved", start_at=now - 1000, end_at=now + 86_400_000))
        db.commit()
    gate = threading.Barrier(2); errs = []

    def go(cid):
        try:
            with SessionLocal() as db:
                c = db.get(A.Campaign, cid); gate.wait(); start_if_due(db, c, M.now_ms()); db.commit()
        except Exception as e: errs.append(e)
    ts = [threading.Thread(target=go, args=(f"cmp_fx{i}",)) for i in (1, 2)]
    [t.start() for t in ts]; [t.join(30) for t in ts]
    assert not errs, errs
    with SessionLocal() as db:
        st = sorted(db.get(A.Campaign, f"cmp_fx{i}").status for i in (1, 2))
        assert st == ["active", "paused"], st
        assert wallet(db, a["id"]) == 100000
