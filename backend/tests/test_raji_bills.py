"""RAJI finds a person's own bills (raji_bills.py): the words, the sum, and that it only opens pages."""
import datetime as dt
import pytest
from app import raji_bills as B, realtime
DAY = dt.date(2026, 12, 17); AT = 1_797_400_000_000
ROWS = [{"id": "a", "what": "Tea Corner", "kind": "shop", "state": "paid", "amount": 25050, "at": AT, "test": False, "hasBill": True}, {"id": "b", "what": "Plan", "kind": "subscription", "state": "refunded", "amount": 19900, "at": AT - 1, "test": False, "hasBill": True}, {"id": "back:r1", "what": "Plan", "kind": "subscription", "state": "refunded", "amount": 19900, "at": AT, "test": False, "hasBill": False}, {"id": "ride:x", "what": "Ride", "kind": "ride", "state": "paid", "amount": None, "at": AT, "test": False, "hasBill": True},
        {"id": "c", "what": "Tea Corner", "kind": "shop", "state": "failed", "amount": 99900, "at": AT - 2, "test": False, "hasBill": False}, {"id": "d", "what": "Tea Corner", "kind": "shop", "state": "paid", "amount": 88800, "at": AT - 3, "test": True, "hasBill": True}]

@pytest.fixture(autouse=True)
def _on(monkeypatch): monkeypatch.setattr(realtime, "feature", lambda db, u, k, side=None: True); monkeypatch.setattr(B, "rows", lambda db, u, m: ROWS); return monkeypatch
def ask(q): return B.bill_answer(None, None, q, DAY)

def test_the_sum_counts_only_what_was_paid():
    r = ask("How much did I pay this month?"); assert "₹449.50" in r["say"] and "₹199 came back" in r["say"] and r["params"] == {"month": "2026-12"}      # not the failed one, not the test
    assert "₹250.50 for tea corner" in ask("how much did I pay for tea corner this month")["say"] and "no payment for zzz" in ask("how much did I spend on zzz")["say"]

def test_one_bill_is_opened():
    for q in ("show my bill for Tea Corner", "Find my tea corner bill", "where is my receipt from the tea corner?"): assert (r := ask(q))["open"] == "Transaction" and r["params"] == {"id": "a"}, q
    assert ask("show my bills from last month")["open"] == "Transactions" and ask("show my bill for xyz")["say"].startswith("I can't find")

def test_sending_is_only_a_page_to_tap():
    r = ask("send my tea corner bill to Meena"); assert r["open"] == "BillSend" and r["params"] == {"id": "a", "q": "Meena"} and "I don't send it myself" in r["say"]

def test_other_questions_are_left_alone(monkeypatch):
    for q in ("what is the weather", "pay my electricity bill", "send hello to Meena", "Bill is my friend", "how much is 5 + 5"): assert ask(q) is None, q
    monkeypatch.setattr(B, "rows", lambda db, u, m: None); assert ask("show my bill for tea") is None

def test_months(): assert B.when("last month", DAY)[0] == "2026-11" and B.when("in March", DAY)[0] == "2026-03" and B.when("in december", DAY)[0] == "2026-12" and B.when("in March", dt.date(2026, 1, 5))[0] == "2025-03" and B.when("in June 2024", DAY)[0] == "2024-06"


def test_due_soon_monthly_only():
    from app.raji_bills import due_soon
    D = 86_400_000; now = 100 * D
    rs = [{"what": "EB bill TNEB", "state": "paid", "at": now - 60 * D}, {"what": "EB bill TNEB", "state": "paid", "at": now - 30 * D},
          {"what": "Tea shop", "state": "paid", "at": now - 2 * D}, {"what": "Gym", "state": "paid", "at": now - 70 * D}, {"what": "Gym", "state": "paid", "at": now - 10 * D}]
    d = due_soon(rs, now)
    assert [x["what"] for x in d] == ["eb bill tneb"] and abs(d[0]["about"] - now) <= D


def test_due_route_when_on(client, riya, monkeypatch):
    from app import rji_ai
    monkeypatch.setattr(rji_ai, "on_for", lambda db, u: True)
    r = client.get("/raji/bills/due", headers=riya); assert r.status_code == 200 and "due" in r.json()
