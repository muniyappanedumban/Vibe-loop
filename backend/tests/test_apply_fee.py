"""Applicant fee on a lead form (vibeloop1, 13 Dec): pay first through the normal, server-verified order flow (test mode), then answer;
the fee goes back when the owner turns the application down or closes the form. Default free; never for job applications (#303)."""
import pytest
from sqlalchemy import select
from app import models as M, models_recon as RR
from app.db import SessionLocal
from app.routes_money import mark_paid
from tests.test_lead_forms import person, setup
from tests.test_lead_billing import WHY, answer
from tests.test_ledger import money_on
pytestmark = pytest.mark.usefixtures("dated")


@pytest.fixture
def fee_on(client, admin, monkeypatch):
    """Call after setup(): with money on, the base config that setup() writes is locked."""
    from app import sandbox
    monkeypatch.setattr(sandbox, "enabled", lambda: True)
    def go():
        money_on(client, admin)
        assert client.put("/admin/leads/settings", headers=admin, json={"billing": {"applyFeeOn": True, "applyFeePaise": 4900}, **WHY}).status_code == 200
    return go


def _pay(client, code, i):
    r = client.post(f"/f/{code}/fee", headers=person(f"resp_b{i}"), json={}); assert r.status_code == 200, r.text
    with SessionLocal() as db:
        o = db.scalar(select(M.Order).where(M.Order.user_id == f"resp_b{i}", M.Order.kind == "apply_fee").order_by(M.Order.at.desc()))
        assert o.amount == 4900 and o.currency == "INR"
        mark_paid(db, o.id, o.provider); db.commit(); return o.id


def _refunds(oid):
    with SessionLocal() as db: return [(r.amount, r.reason) for r in db.scalars(select(RR.Refund).where(RR.Refund.order_id == oid))]


def test_default_is_free(client, admin, riya):
    f, code = setup(client, admin, riya)
    assert answer(client, code["web"], 1).status_code == 200
    assert client.post(f"/f/{code['web']}/fee", headers=person("resp_b2"), json={}).status_code == 409


def test_pay_then_answer_once_and_idempotent(client, admin, riya, fee_on):
    f, code = setup(client, admin, riya); fee_on()
    assert answer(client, code["web"], 1).status_code == 402                       # not paid yet: nothing stored
    assert client.get(f"/f/{code['web']}", headers=person("resp_b1")).json()["myFee"] == {"paid": False, "refund": None}
    h = {**person("resp_b1"), "Idempotency-Key": "applyfee-test-0001"}
    a = client.post(f"/f/{code['web']}/fee", headers=h, json={}).json()
    assert client.post(f"/f/{code['web']}/fee", headers=h, json={}).json()["orderId"] == a["orderId"]   # same key: the same order, never a second
    assert client.post(f"/f/{code['web']}/fee", headers=person("resp_b1"), json={}).json()["orderId"] == a["orderId"]   # no key (the app): still the open one
    oid = _pay(client, code["web"], 1)
    assert client.post(f"/f/{code['web']}/fee", headers=person("resp_b1"), json={}).status_code == 409   # already paid
    assert answer(client, code["web"], 1).status_code == 200
    with SessionLocal() as db: assert db.get(M.Order, oid).status == "paid"


def test_turned_down_gets_the_fee_back_once(client, admin, riya, fee_on):
    f, code = setup(client, admin, riya); fee_on()
    oid = _pay(client, code["web"], 3); rid = answer(client, code["web"], 3).json()["id"]
    assert client.patch(f"/lead-forms/{f['id']}/responses/{rid}", headers=riya, json={"status": "no_interest"}).status_code == 200
    client.patch(f"/lead-forms/{f['id']}/responses/{rid}", headers=riya, json={"status": "invalid"})
    assert [a for a, _ in _refunds(oid)] == [4900]                                  # once, whatever happens next
    mine = client.get(f"/f/{code['web']}", headers=person("resp_b3")).json()["myFee"]
    assert mine["paid"] is True and mine["refund"] == {"status": "requested", "amount": 4900}


def test_closing_returns_fees_not_taken_up(client, admin, riya, fee_on):
    f, code = setup(client, admin, riya); fee_on()
    paid_only = _pay(client, code["web"], 4)                                        # paid, never answered
    waiting = _pay(client, code["web"], 5); answer(client, code["web"], 5)          # answered, still new
    taken = _pay(client, code["web"], 6); rid = answer(client, code["web"], 6).json()["id"]
    client.patch(f"/lead-forms/{f['id']}/responses/{rid}", headers=riya, json={"status": "converted"})
    assert client.post(f"/lead-forms/{f['id']}/close", headers=riya).status_code == 200
    assert [a for a, _ in _refunds(paid_only)] == [4900] and [a for a, _ in _refunds(waiting)] == [4900] and _refunds(taken) == []


def test_hiring_form_never_charges(client, admin, riya, fee_on):
    f, code = setup(client, admin, riya, template="hiring"); fee_on()
    assert client.post(f"/f/{code['web']}/fee", headers=person("resp_b7"), json={}).status_code == 409
    assert answer(client, code["web"], 7).status_code == 200
