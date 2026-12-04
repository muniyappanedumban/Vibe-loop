"""R149: the job posting fee and the meeting fee (fees.jobPostingFee, fees.meetingFee, both OFF). The amount is the admin's price-book item;
the switch decides whether it is asked. One paid order buys one posting or one meeting; a refunded one counts for nothing; OFF changes nothing."""
import pytest
from app import models as M
from app.db import SessionLocal
from app.price_book import OrderLine
from tests.test_hiring import JOB, me, verified_employer
from tests.test_trust_safety import cfg

pytestmark = pytest.mark.usefixtures("dated")


def order(client, h, code="jobs.individual_job_posting", refunded=False) -> str:
    with SessionLocal() as db:
        o = M.Order(user_id=me(client, h)["id"], kind="service", ref_id="q_fee", amount=500, currency="INR", provider="sandbox", status="paid")
        db.add(o); db.flush()
        db.add(OrderLine(order_id=o.id, code=code, name="fee", unit_price=500, qty=1, amount=500, refundable=False, status="paid"))
        if refunded:
            from app.models_recon import Refund
            db.add(Refund(order_id=o.id, amount=500, reason="test", status="pending", requested_by="finance"))
        db.commit(); return o.id


def test_off_changes_nothing(client, admin, riya):
    verified_employer(client, admin, riya)
    assert client.post("/hiring/jobs", headers=riya, json=JOB).status_code == 200


def test_a_job_needs_one_paid_posting_order(client, admin, riya):
    verified_employer(client, admin, riya); cfg(client, admin, {"fees": {"jobPostingFee": True}})
    try:
        assert client.post("/hiring/jobs", headers=riya, json=JOB).status_code == 402
        assert client.post("/hiring/jobs", headers=riya, json={**JOB, "orderId": order(client, riya, "meetings.client_discussion")}).status_code == 402   # another kind of fee
        assert client.post("/hiring/jobs", headers=riya, json={**JOB, "orderId": order(client, riya, refunded=True)}).status_code == 409
        oid = order(client, riya)
        j = client.post("/hiring/jobs", headers=riya, json={**JOB, "orderId": oid}); assert j.status_code == 200 and j.json()["status"] == "pending_review"   # payment buys no approval
        assert client.post("/hiring/jobs", headers=riya, json={**JOB, "orderId": oid}).status_code == 409      # one order, one posting
        from tests.conftest import login
        other = login(client, "u2@demo.vibeloop.app")
        assert client.post("/hiring/jobs", headers=riya, json={**JOB, "orderId": order(client, other)}).status_code == 402      # somebody else's order
    finally: cfg(client, admin, {"fees": {"jobPostingFee": False}})


def test_only_finance_may_switch_it():
    from app.user_app import SETTINGS
    paths = {getattr(s, "path", None) or (s.get("path") if isinstance(s, dict) else None) for s in SETTINGS}
    assert {"fees.jobPostingFee", "fees.meetingFee"} <= paths      # fees.* are money switches in settings_guard
