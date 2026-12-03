"""Bought and promotional credits are kept apart: which is spent first, what expires, what a correction gives back. No database."""
from types import SimpleNamespace as N
from app.wallet import pots

def left(*rows):
    """(id, amount, kind, category, ref) → what is left per source, and per credit"""
    rs = [N(id=i, amount=a, kind=k, category=c, ref=r) for i, a, k, c, r in rows]; p = pots(rs); assert sum(x[1] for x in p) == sum(r.amount for r in rs)
    return sum(x[1] for x in p if x[2]), sum(x[1] for x in p if not x[2]), {x[0].id: x[1] for x in p}

B, P = ("b", 100, "credit", "bought", None), ("p", 50, "credit", None, None)
def test_promotional_is_spent_first(): assert left(B, P, ("d", -70, "debit", "hd", None))[:2] == (80, 0)
def test_what_expires_comes_off_its_own_credit():
    assert left(("a", 100, "credit", None, None), P, ("e", -50, "expire", None, "p"))[2] == {"a": 100, "p": 0}      # before: taken from a, so a's own expiry came out too small
def test_a_correction_gives_back_what_it_was():
    assert left(B, P, ("d", -70, "debit", "hd", None), ("c", 70, "correction", None, "d"))[:2] == (100, 50)
    assert left(B, P, ("d", -70, "debit", "hd", None), ("c", 20, "correction", None, "d"))[:2] == (100, 0)      # 20 of the bought ones come back first
def test_a_correction_of_a_credit_stays_with_its_source():
    assert left(B, P, ("c", -30, "correction", None, "b"))[:2] == (70, 50) and left(B, P, ("c", 10, "correction", None, "b"))[:2] == (110, 50)
def test_chosen_instead_of_a_refund_counts_as_bought(): assert left(("r", 40, "credit", "refund", None), P)[:2] == (40, 50)
