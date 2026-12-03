"""Who may see and decide payment disputes, and what the page gets."""
import pytest
from app.db import SessionLocal
from app import disputes as D
from tests.test_admin_roles import as_role
from tests.test_ledger import money_on, _order, _pay

U = "/admin/money/disputes"
@pytest.fixture()
def did(client, admin):
    money_on(client, admin, holdDays=7); o = _order(amount=10000); _pay(o)
    with SessionLocal() as db: d = D.open_dispute(db, "razorpay", "dp_1", o, 4000, "card", "t"); db.commit(); return d["id"], o
def status(i):
    with SessionLocal() as db: return D._get(db, i).value["status"]

@pytest.mark.parametrize("role,read,write", [("finance_admin", True, True), ("owner", True, True), ("support_agent", False, False), ("creator", False, False)])
def test_reading_and_deciding_need_finance(client, admin, did, role, read, write):
    h = admin if role == "owner" else as_role(client, role); i, _ = did
    for u in (U, f"{U}/{i}"): assert (client.get(u, headers=h).status_code == 200) is read, u
    r = client.post(f"{U}/{i}/resolve", json={"outcome": "won", "note": "bank letter"}, headers=h)
    assert (r.status_code == 200) is write and status(i) == ("won" if write else "open")
def test_someone_who_may_only_read_cannot_decide_or_link(client, did):
    h = as_role(client, "analyst"); i, o = did; r = client.get(f"{U}/{i}", headers=h).status_code
    from app.perms import user_perms
    from app import models as M
    with SessionLocal() as db: p = user_perms(db, db.get(M.User, "u5"))
    assert "finance.write" not in p and r == (200 if "finance.read" in p else 403)
    assert client.post(f"{U}/{i}/resolve", json={"outcome": "won", "note": "bank letter"}, headers=h).status_code == 403 and client.post(f"{U}/{i}/link", json={"orderId": o}, headers=h).status_code == 403 and status(i) == "open"
def test_signed_out_gets_nothing(client, did):
    i, _ = did; assert client.get(U).status_code == 401 and client.get(f"{U}/{i}").status_code == 401 and client.post(f"{U}/{i}/resolve", json={"outcome": "won", "note": "bank letter"}).status_code == 401 and status(i) == "open"
def test_one_dispute_with_its_order_and_creator(client, admin, did):
    i, o = did; d = client.get(f"{U}/{i}", headers=admin).json()
    assert d["order"]["id"] == o and d["order"]["amount"] == 10000 and d["amount"] == 4000 and d["creator"]["id"] == "u4" and d["hold"]["reason"] == f"chargeback {i}"
def test_an_unmatched_one_has_neither(client, admin):
    with SessionLocal() as db: i = D.open_dispute(db, "cashfree", "x", None, 0, "", "t")["id"]; db.commit()
    d = client.get(f"{U}/{i}", headers=admin).json(); assert d["order"] is None and d["creator"] is None and d["hold"] is None and d["status"] == "unmatched"
def test_an_unknown_one_is_404(client, admin): assert client.get(f"{U}/razorpay:nope", headers=admin).status_code == 404

def unmatched(outcome=None, amount=4000, ref="x1"):
    with SessionLocal() as db:
        d = D.open_dispute(db, "razorpay", ref, None, amount, "", "t"); r = D._get(db, d["id"]); r.value = {**r.value, **({"outcome": outcome} if outcome else {})}; db.commit(); return d["id"]
def set_order(o, st):
    from app import models as M
    with SessionLocal() as db: db.get(M.Order, o).status = st; db.commit()
def order_status(o):
    from app import models as M
    with SessionLocal() as db: return db.get(M.Order, o).status
@pytest.mark.parametrize("outcome", [None, "lost"])
@pytest.mark.parametrize("st,code", [("paid", 200), ("refunded", 200), ("created", 409), ("unknown", 409), ("failed", 409), ("expired", 409), ("voided", 409)])
def test_only_a_paid_or_refunded_order_can_be_linked(client, admin, did, outcome, st, code):
    o = _order(amount=10000); _pay(o); set_order(o, st); i = unmatched(outcome); r = client.post(f"{U}/{i}/link", json={"orderId": o}, headers=admin)
    assert r.status_code == code and status(i) == (("lost" if outcome else "open") if code == 200 else "unmatched") and (code == 200 or order_status(o) == st)
@pytest.mark.parametrize("stored,seen,code", [("lost", "lost", 200), ("lost", None, 409), (None, "lost", 409), (None, None, 200), ("won", "lost", 409)])
def test_the_link_is_made_only_on_what_was_seen(client, admin, did, stored, seen, code):
    o = _order(amount=10000); _pay(o); i = unmatched(stored); assert client.post(f"{U}/{i}/link", json={"orderId": o, "seenOutcome": seen}, headers=admin).status_code == code and (status(i) == "unmatched") is (code == 409)
@pytest.mark.parametrize("stored,flag,code", [("lost", False, 409), ("lost", True, 200), (None, False, 200), (None, True, 200)])
def test_won_against_the_bank_needs_the_flag_and_is_audited(client, admin, did, stored, flag, code):
    from app import models as M
    i, _ = did
    with SessionLocal() as db: r = D._get(db, i); r.value = {**r.value, **({"outcome": stored} if stored else {})}; db.commit()
    r = client.post(f"{U}/{i}/resolve", json={"outcome": "won", "note": "bank letter", "bankSaidLost": flag}, headers=admin); assert r.status_code == code and status(i) == ("won" if code == 200 else "open")
    with SessionLocal() as db: assert db.query(M.Audit).filter_by(action="dispute.won_against_bank").count() == int(code == 200 and stored == "lost")
@pytest.mark.parametrize("ref,code", [("dp_9", 200), ("a.b:c-d", 200), ("a/b", 422), ("a b", 422), ("../x", 422)])
def test_a_manual_reference_fits_into_an_address(client, admin, did, ref, code): assert client.post(U, json={"orderId": did[1], "amount": 100, "providerRef": ref, "reason": "card"}, headers=admin).status_code == code
@pytest.mark.parametrize("first,then,told", [(0, 4000, 0), (4000, 6000, 0), (6000, 6000, 2), (10000, 4000, 2)])
def test_more_back_than_the_order_is_capped_and_reported(client, admin, did, first, then, told):
    from app import models as M, ledger as L
    i, o = did
    with SessionLocal() as db:
        r = D._get(db, i); r.value = {**r.value, "amount": then}
        if first: L.record_refund(db, db.get(M.Order, o), "rf_x", first)
        db.commit()
    assert client.post(f"{U}/{i}/resolve", json={"outcome": "lost", "note": "bank letter"}, headers=admin).status_code == 200
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "order.unknown_alert", M.Audit.detail.startswith(o)).count() == told
def test_lost_on_a_refunded_order_is_reported(client, admin, did):
    from app import models as M
    i, o = did; set_order(o, "refunded"); client.post(f"{U}/{i}/resolve", json={"outcome": "lost", "note": "bank letter"}, headers=admin)
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "order.unknown_alert", M.Audit.detail.startswith(o)).count() == 1

@pytest.mark.parametrize("body,code", [({}, 422), ({"note": ""}, 422), ({"note": "ab"}, 422), ({"note": "bank letter"}, 200)])
def test_deciding_needs_a_reason(client, admin, did, body, code): assert client.post(f"{U}/{did[0]}/resolve", json={"outcome": "won", **body}, headers=admin).status_code == code and status(did[0]) == ("won" if code == 200 else "open")
def gateway(phase, o, ref="dp_g"):
    with SessionLocal() as db: D.from_webhook(db, "razorpay", {"event": f"payment.dispute.{phase}", "payload": {"dispute": {"entity": {"id": ref, "amount": 4000}}, "payment": {"entity": {"notes": {"orderId": o}}}}}); db.commit()
def told(o):
    from app import models as M
    with SessionLocal() as db: return db.query(M.Audit).filter(M.Audit.action == "order.unknown_alert", M.Audit.detail.startswith(o)).count()
@pytest.mark.parametrize("st,n,end", [("paid", 0, "lost"), ("created", 2, "open"), ("unknown", 2, "open"), ("failed", 2, "open"), ("expired", 2, "open")])
def test_the_gateway_disputing_an_unpaid_order_books_nothing_and_tells(client, admin, did, st, n, end):
    from app import ledger as L, models as M
    o = _order(amount=10000)
    if st == "paid": _pay(o)
    else: set_order(o, st)
    gateway("created", o); gateway("lost", o); gateway("lost", o); assert status("razorpay:dp_g") == end and told(o) == n and order_status(o) == ("chargeback" if st == "paid" else st)
    with SessionLocal() as db: assert bool(db.query(L.LedgerEntry).filter_by(order_id=o, kind="refund").count()) is (st == "paid")
    if st != "paid": assert client.post(f"{U}/razorpay:dp_g/resolve", json={"outcome": "lost", "note": "bank letter"}, headers=admin).status_code == 409 and client.post(f"{U}/razorpay:dp_g/resolve", json={"outcome": "won", "note": "bank letter", "bankSaidLost": True}, headers=admin).status_code == 200
