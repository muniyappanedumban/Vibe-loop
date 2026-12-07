"""R94 $4: the nightly money reconciliation (routes_recon.scheduled_run, called by recon_loop) finds a planted mismatch,
saves it as a 'scheduled' run, tells the owner, runs once a day only, and leaves a clean order alone. No gateway is asked
(syncRefunds off) and no live payment is made: the orders and the refund are rows written straight into the test database."""
import datetime as dt
from sqlalchemy import select
from app import models as M, models_recon as R
from app.db import SessionLocal
from app.routes_recon import scheduled_run
from tests.test_recon import _order


def _settings(**kw):
    with SessionLocal() as db:
        db.merge(M.KV(ns="money", key="recon", value={"enabled": True, "hourUtc": dt.datetime.now(dt.timezone.utc).hour, "syncRefunds": False, **kw})); db.commit()


def test_nightly_run_finds_and_reports_a_planted_mismatch(client, admin):
    clean = _order(amount=20000, fee=1600)
    over = _order(amount=10000)      # planted: 15000 refunded against a 10000 order
    half = _order(amount=30000, status="refunded")      # planted: marked refunded, only 5000 of 30000 went back
    with SessionLocal() as db:
        db.add(R.Refund(order_id=over, amount=15000, status="processed", requested_by="test", provider_ref="rf_test_1"))
        db.add(R.Refund(order_id=half, amount=5000, status="processed", requested_by="test", provider_ref="rf_test_2"))
        owners = [u.id for u in db.scalars(select(M.User).where(M.User.role == "owner"))]
        before = {u: db.scalar(select(M.Notice.id).where(M.Notice.user_id == u, M.Notice.title.like("Nightly reconciliation:%")).limit(1)) for u in owners}
        db.commit()
    assert owners, "the seed has an owner to tell"

    _settings(enabled=False)
    with SessionLocal() as db: assert scheduled_run(db) is None      # switched off: nothing runs

    _settings()
    with SessionLocal() as db: out = scheduled_run(db)
    assert out and out["summary"]["errors"] >= 2

    with SessionLocal() as db:
        run = db.get(R.ReconRun, out["id"])
        assert run.kind == "scheduled" and run.by == "scheduler"
        found = {(i["kind"], i["orderId"]) for i in run.issues}
        assert ("over_refunded", over) in found and ("refund_status_mismatch", half) in found
        assert not any(o == clean for _, o in found)      # a clean order is not reported
        assert run.summary["refundSync"] is None      # no gateway was asked
        for u in owners:      # each owner is told, once, with the number of errors
            n = db.scalars(select(M.Notice).where(M.Notice.user_id == u, M.Notice.title == f"Nightly reconciliation: {out['summary']['errors']} errors")).all()
            assert len(n) == 1 and before[u] is None

    with SessionLocal() as db: assert scheduled_run(db) is None      # already ran today: not again
    with SessionLocal() as db:
        assert len(db.scalars(select(R.ReconRun).where(R.ReconRun.kind == "scheduled")).all()) == 1
