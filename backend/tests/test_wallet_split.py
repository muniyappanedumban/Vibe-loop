"""Bought and promotional credits are kept apart: which is spent first, what expires, what a correction gives back. No database but for the last one."""
import random, time
from types import SimpleNamespace as N
import pytest
from app.wallet import pots

def left(*rows):
    """(id, amount, kind, category, ref, expires) → bought, promotional, {key: (left, expires)}"""
    rs = [N(id=i, amount=a, kind=k, category=c, ref=r, expires_at=e) for i, a, k, c, r, e in (x + (None,) * (6 - len(x)) for x in rows)]; p = pots(rs)
    assert sum(x.left for x in p) == sum(r.amount for r in rs); return sum(x.left for x in p if x.bought), sum(x.left for x in p if not x.bought), {x.key: (x.left, x.expires) for x in p}

B, P, D = ("b", 100, "credit", "bought"), ("p", 50, "credit"), ("d", -70, "debit", "hd")
def test_promotional_is_spent_first(): assert left(B, P, D)[:2] == (80, 0)
def test_what_expires_comes_off_its_own_credit():
    assert left(("a", 100, "credit"), P, ("e", -50, "expire", None, "p"))[2] == {"a": (100, None)}      # before: taken from a, so a's own expiry came out too small
def test_a_correction_gives_back_what_it_was_with_its_expiry():
    assert left(B, ("p", 50, "credit", None, None, 9), D, ("c", 70, "correction", None, "d"))[2] == {"b": (80, None), "c": (20, None), "c#1": (50, 9)}
    assert left(B, P, D, ("c", 20, "correction", None, "d"))[:2] == (100, 0)      # the bought ones come back first
    assert left(("p", 50, "credit", None, None, 9), ("c", 10, "correction", None, "p"))[2] == {"p": (50, 9), "c": (10, 9)}      # added to a credit: goes when the credit goes
def test_every_piece_given_back_expires_by_itself():
    two = (("x", 10, "credit", None, None, 5), ("y", 10, "credit", None, None, 6), ("d", -20, "debit"), ("c", 20, "correction", None, "d")); assert left(*two)[2] == {"c": (10, 6), "c#1": (10, 5)}
    assert left(*two, ("e", -10, "expire", None, "c#1"))[2] == {"c": (10, 6)}
def test_what_had_expired_and_is_given_back_stays(): assert left(("p", 50, "credit", None, None, 9), ("e", -50, "expire", None, "p"), ("c", 50, "correction", None, "e"))[2] == {"c": (50, None)}
def test_undoing_what_was_given_back_takes_the_same_credits():
    assert left(B, P, D, ("c", 20, "correction", None, "d"), ("q", 30, "credit"), ("u", -20, "correction", None, "c"))[:2] == (80, 30)
def test_a_correction_of_a_credit_stays_with_its_source(): assert left(B, P, ("c", -30, "correction", None, "b"))[:2] == (70, 50) and left(B, P, ("c", 10, "correction", None, "b"))[:2] == (110, 50)
def test_chosen_instead_of_a_refund_counts_as_bought(): assert left(("r", 40, "credit", "refund"), P)[:2] == (40, 50)

def test_the_pieces_are_always_the_balance_and_it_is_quick():
    for seed in range(300):
        g = random.Random(seed); rows, bal = [], 0
        for i in range(60):
            k = g.choice(["credit", "credit", "debit", "correction", "expire"]); ref = g.choice(rows)[0] if rows and k in ("correction", "expire") else None; n = g.randint(1, 60) * (1 if k == "credit" or (k == "correction" and g.random() < .5) else -1)
            if bal + n < 0: continue
            bal += n; rows.append((f"r{i}", n, k, g.choice([None, "bought", "refund"]), ref, g.choice([None, 5, 9])))
        left(*rows)
    t = time.perf_counter(); left(*[(f"r{i}", 5 if i % 2 == 0 else -3, "credit" if i % 2 == 0 else "debit") for i in range(20000)]); assert time.perf_counter() - t < 2

@pytest.mark.usefixtures("dated")
def test_expiry_and_staff(client, riya, admin, monkeypatch):
    from app import models as M, wallet as W
    from app.db import SessionLocal
    from tests.test_access_wallet import on
    on(monkeypatch, "wallet"); adj = lambda c: client.post("/admin/wallet/u1/adjust", headers=admin, json={"kind": "credit", "amount": 5, "reason": "goodwill", "idemKey": f"split-{c}-01", "category": c}).status_code   # noqa: E731
    assert adj("bought") == 400 and adj("refund") == 400
    with SessionLocal() as db:
        past = M.now_ms() - 1; W.post(db, "u1", "credit", 10, "x", "t", "sp-1", expires_at=past); W.post(db, "u1", "credit", 20, "x", "t", "sp-2", expires_at=past + 10**9); d = W.post(db, "u1", "debit", -30, "x", "t", "sp-3")
        was = W.balance(db, "u1"); W.post(db, "u1", "correction", 30, "x", "t", "sp-4", ref=d.id); assert W.expire_due(db, "u1") == 10 and W.expire_due(db, "u1") == 0 and W.balance(db, "u1") == was + 20; db.rollback()
