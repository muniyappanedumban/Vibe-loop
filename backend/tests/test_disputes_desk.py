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
    assert client.post(f"{U}/{i}/resolve", json={"outcome": "won"}, headers=h).status_code == 403 and client.post(f"{U}/{i}/link", json={"orderId": o}, headers=h).status_code == 403 and status(i) == "open"
def test_signed_out_gets_nothing(client, did):
    i, _ = did; assert client.get(U).status_code == 401 and client.get(f"{U}/{i}").status_code == 401 and client.post(f"{U}/{i}/resolve", json={"outcome": "won"}).status_code == 401 and status(i) == "open"
def test_one_dispute_with_its_order_and_creator(client, admin, did):
    i, o = did; d = client.get(f"{U}/{i}", headers=admin).json()
    assert d["order"]["id"] == o and d["order"]["amount"] == 10000 and d["amount"] == 4000 and d["creator"]["id"] == "u4" and d["hold"]["reason"] == f"chargeback {i}"
def test_an_unmatched_one_has_neither(client, admin):
    with SessionLocal() as db: i = D.open_dispute(db, "cashfree", "x", None, 0, "", "t")["id"]; db.commit()
    d = client.get(f"{U}/{i}", headers=admin).json(); assert d["order"] is None and d["creator"] is None and d["hold"] is None and d["status"] == "unmatched"
def test_an_unknown_one_is_404(client, admin): assert client.get(f"{U}/razorpay:nope", headers=admin).status_code == 404
