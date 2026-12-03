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


def test_serving_many_due_campaigns_never_deadlocks_with_a_paid_view(client, admin, riya):
    """vibeloop2: serving loops over due campaigns in one request. A paid view holds campaign c3 and then wants the advertiser; serving must not
    hold that advertiser (from c1's start) while it waits for c3. Each fixed start commits on its own, so this finishes without a deadlock."""
    import time
    from app.routes_advertisers import start_if_due
    setup(client, admin)
    a = advertiser(client, admin, riya, topup=1_000_000)
    now = M.now_ms()
    with SessionLocal() as db:
        for i in (1, 3):
            db.add(A.Campaign(id=f"cmp_dl{i}", advertiser_id=a["id"], name=f"D{i}", pricing="fixed", budget=200000, status="approved", start_at=now - 1000, end_at=now + 86_400_000))
        db.commit()
    held = threading.Event(); errs = []

    def paid_view():      # ad_event's order: the campaign, then (a moment later) the advertiser
        try:
            with SessionLocal() as db:
                db.get(A.Campaign, "cmp_dl3", with_for_update=True); held.set(); time.sleep(1.0)
                db.get(A.Advertiser, a["id"], with_for_update=True); db.commit()
        except Exception as e: errs.append(e)

    def serve():
        try:
            held.wait(5)
            with SessionLocal() as db:
                for cid in ("cmp_dl1", "cmp_dl3"):
                    if start_if_due(db, db.get(A.Campaign, cid), M.now_ms()): db.commit()   # as campaign_for_slot / auction_preview do
        except Exception as e: errs.append(e)
    ts = [threading.Thread(target=paid_view), threading.Thread(target=serve)]
    [t.start() for t in ts]; [t.join(30) for t in ts]
    assert not errs, errs                          # PostgreSQL would abort one with "deadlock detected"
    with SessionLocal() as db: assert {db.get(A.Campaign, f"cmp_dl{i}").status for i in (1, 3)} == {"active"}


def test_serving_loops_commit_after_every_start():
    """The deadlock rule lives in the callers now: each serving loop commits after every start_if_due."""
    import inspect
    from app import routes_advertisers as RA
    assert "if start_if_due(db, c, now): db.commit()" in inspect.getsource(RA.campaign_for_slot)
    assert "start_if_due(" not in inspect.getsource(RA.auction_preview)      # looking starts and charges nothing
