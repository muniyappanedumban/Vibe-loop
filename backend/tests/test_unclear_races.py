"""Owner decision 47 under pressure: the second person, the provider's webhook and the poll at once. One outcome, money never twice."""
import threading
import pytest
from app import models as M, models_recon as R, ledger as L, payouts as P, routes_recon as RC
from app.db import SessionLocal
from app.providers import razorpay, razorpayx
from app.providers.common import ProviderError
from tests.test_admin_roles import as_role
from tests.test_payout_safety import boom, book, fake, hook, pid, send, st  # noqa: F401  (pid is a fixture)
from tests.test_refund_dispute_lock import FOUND, cfg, fail, lookup, oid, refund_rows, rst, unclear  # noqa: F401  (fixtures)
from tests.turns import blocked
pytestmark = pytest.mark.usefixtures("dated")   # payouts are for known adults (39 sweep); the seed people have no date

@pytest.fixture(autouse=True)
def lock_order_is_checked(monkeypatch):
    from app import locks
    monkeypatch.setattr(locks, "CHECK", True)
def together(*fs):
    """All start at once, each on its own thread. A deadlock or a lost thread fails the test."""
    b, out = threading.Barrier(len(fs)), [None] * len(fs)
    def go(i):
        b.wait(10)
        try: out[i] = fs[i]()
        except Exception as e: out[i] = e
    ts = [threading.Thread(target=go, args=(i,)) for i in range(len(fs))]; [t.start() for t in ts]; [t.join(30) for t in ts]
    assert not any(t.is_alive() for t in ts) and not any(isinstance(x, Exception) for x in out), out; return out
def asked(client, admin, pid, monkeypatch):
    n = fake(monkeypatch, boom(ProviderError("?"))); assert send(client, admin, pid).status_code == 503 and n == [pid] and st(pid)[0] == "processing"
    with SessionLocal() as db: db.get(P.PayoutTransfer, pid).at -= 301_000; db.commit()
    return client.post(f"/admin/payouts/{pid}/paid", json={"reference": "UTR-seen"}, headers=admin).json()["request"]["id"]
def yes(c, rid, h): return lambda: c.post(f"/admin/approvals/requests/{rid}/approve", headers=h).json()["status"]
def paid_rows(pid):
    with SessionLocal() as db: return db.query(L.LedgerEntry).filter_by(kind="payout", status="paid").filter(L.LedgerEntry.idem.contains(pid)).count()

@pytest.mark.parametrize("n", range(4))
def test_payout_second_person_and_paid_webhook(client, admin, riya, pid, monkeypatch, n):
    rid = asked(client, admin, pid, monkeypatch); h = as_role(client, "finance_admin")
    q, w = together(yes(client, rid, h), lambda: hook(client, pid).status_code)
    assert q in ("executed", "failed") and w == 200 and st(pid)[0] == "paid" and book(pid) == (1, 0) and paid_rows(pid) == 1
@pytest.mark.parametrize("n", range(4))
def test_payout_second_person_and_failed_webhook(client, admin, riya, pid, monkeypatch, n):
    """Whoever is first, the provider has the last word: the money is back once."""
    rid = asked(client, admin, pid, monkeypatch); h = as_role(client, "finance_admin")
    q, _ = together(yes(client, rid, h), lambda: hook(client, pid, "payout.failed", "failed").status_code)
    assert q in ("executed", "failed") and st(pid)[0] == "failed" and book(pid) == ((1, 1) if q == "executed" else (0, 0)) and paid_rows(pid) == 0
@pytest.mark.parametrize("first", ["person", "webhook"])
def test_payout_in_both_orders(client, admin, riya, pid, monkeypatch, first):
    rid = asked(client, admin, pid, monkeypatch); a, out = SessionLocal(), []; p = P.locked(a, pid); h = as_role(client, "finance_admin")
    steps = [yes(client, rid, h), lambda: hook(client, pid).status_code]
    if first == "webhook": steps.reverse()
    ts = []
    for s in steps: t = threading.Thread(target=lambda s=s: out.append(s())); t.start(); assert blocked(t, waiting=len(ts) + 1); ts.append(t)   # both wait for the row, in this order
    a.rollback(); a.close(); [t.join(20) for t in ts]
    assert len(out) == 2 and st(pid)[0] == "paid" and book(pid) == (1, 0) and paid_rows(pid) == 1
def test_payout_two_people_approve_at_once(client, admin, riya, pid, monkeypatch):
    rid = asked(client, admin, pid, monkeypatch); h = as_role(client, "finance_admin")
    r = together(*[lambda: client.post(f"/admin/approvals/requests/{rid}/approve", headers=h).status_code] * 2); assert sorted(r) == [200, 409] and book(pid) == (1, 0)

@pytest.mark.parametrize("n", range(4))
@pytest.mark.parametrize("event", ["processed", "failed"])
def test_refund_second_person_and_webhook(client, admin, oid, unclear, monkeypatch, event, n):
    lookup(monkeypatch, FOUND); rid = fail(client, admin, unclear).json()["request"]["id"]; h = as_role(client, "finance_admin")
    def web():
        with SessionLocal() as db: RC.on_refund_event(db, "razorpay", {"refundId": unclear, "ref": "rfnd_9", "status": event}); db.commit()
    q, _ = together(yes(client, rid, h), web)
    assert q in ("executed", "failed") and rst(unclear) == event and refund_rows(oid) == int(event == "processed")
@pytest.mark.parametrize("n", range(3))
@pytest.mark.parametrize("seen", ["processed", "failed"])
def test_refund_second_person_and_poll(client, admin, oid, unclear, monkeypatch, seen, n):
    """The gateway lists it as failed for the person and, in one case, as processed a moment later for the poll."""
    lookup(monkeypatch, FOUND); rid = fail(client, admin, unclear).json()["request"]["id"]; h = as_role(client, "finance_admin")
    def poll():
        with SessionLocal() as db: RC.sync_processing(db)
    if seen == "processed": monkeypatch.setattr(RC, "_clearly_failed", lambda db, r: None); lookup(monkeypatch, {**FOUND, "status": "processed"})
    q, _ = together(yes(client, rid, h), poll)
    assert q in ("executed", "failed") and refund_rows(oid) == int(rst(unclear) == "processed") and rst(unclear) in ((seen,) if seen == "failed" else ("processed", "failed"))
def test_refund_three_at_once(client, admin, oid, unclear, monkeypatch):
    lookup(monkeypatch, FOUND); rid = fail(client, admin, unclear).json()["request"]["id"]; h = as_role(client, "finance_admin")
    def web():
        with SessionLocal() as db: RC.on_refund_event(db, "razorpay", {"refundId": unclear, "ref": "rfnd_9", "status": "processed"}); db.commit()
    def poll():
        with SessionLocal() as db: RC.sync_processing(db)
    together(yes(client, rid, h), web, poll); assert rst(unclear) == "processed" and refund_rows(oid) == 1
