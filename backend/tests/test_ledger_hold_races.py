"""Rows coming due, holds, disputes and payout requests take turns per creator; nothing is paid twice, freed while held, or left held for ever."""
import threading, time
import pytest
from app import models as M, ledger as L, disputes as D
from app.db import SessionLocal
from tests.test_payouts_kyc import KYC, request_payout, setup
from tests.test_ledger import money_on, _order, _pay
pytestmark = pytest.mark.usefixtures("dated")   # payouts are for known adults (39 sweep); the seed people have no date

@pytest.fixture(autouse=True)
def lock_order_is_checked(monkeypatch):
    from app import locks
    monkeypatch.setattr(locks, "CHECK", True)

C = "usr_riya"; PAST, FUTURE = -1000, 86_400_000
def row(status="pending", at=PAST, net=5000, cid=C, kind="tip"):
    with SessionLocal() as db:
        e = L.LedgerEntry(account="creator", creator_id=cid, kind=kind, gross=net, net=net, status=status, available_at=M.now_ms() + at, idem=M.nid("t")); db.add(e); db.commit(); return e.id
def st(i):
    with SessionLocal() as db: return db.get(L.LedgerEntry, i).status
def hold(on, cid=C, reason="staff"):
    with SessionLocal() as db: L.set_hold(db, cid, on, reason, "t"); db.commit()
def is_held(cid=C):
    with SessionLocal() as db: return L.held(db, cid)
def release(cid=C):
    with SessionLocal() as db: n = L.release_due(db, cid); db.commit(); return n
def behind(first, second):
    """`first` runs and stays uncommitted; `second` starts on its own connection; then `first` commits. Returns (second waited, its result)."""
    out, a = [], SessionLocal(); first(a); a.flush()
    def go():
        with SessionLocal() as b:
            try: out.append(second(b)); b.commit()
            except Exception as e: out.append(e)
    t = threading.Thread(target=go); t.start(); t.join(0.7); waited = t.is_alive(); a.commit(); a.close(); t.join(10); assert not t.is_alive(); return waited, out[0]
def on(db): L.set_hold(db, C, True, "staff", "t")
def off(db): L.set_hold(db, C, False, "", "t")
def due(db): return L.release_due(db, C)


# ---------- rows coming due against a hold, each order ----------
def test_due_alone_and_not_due(client):
    a, b = row(), row(at=FUTURE); assert release() == 1 and (st(a), st(b)) == ("available", "pending")
def test_due_under_a_hold(client): hold(True); i = row(); assert release() == 0 and st(i) == "held"
def test_hold_first_then_due(client): i = row(); assert behind(on, due) == (True, 0) and st(i) == "held"
def test_due_first_then_hold(client): i = row(); assert behind(due, on)[0] and st(i) == "held"
def test_hold_ending_first_then_due(client): hold(True); i = row(); assert behind(off, due)[0] and st(i) == "available"
def test_due_first_then_hold_ending(client): hold(True); i = row(); assert behind(due, off)[0] and st(i) == "available"
def test_two_releases_count_a_row_once(client): row(); assert behind(due, due) == (True, 0)
def test_an_earlier_read_is_never_written_back(client):
    """What the old code did: rows read, a hold commits, the rows are saved as available."""
    i = row()
    with SessionLocal() as db: e = db.get(L.LedgerEntry, i); hold(True); L.release_due(db, C); db.commit(); assert e.status == "held"
    assert st(i) == "held"
def test_another_creator_never_waits(client): i = row(cid="u4"); assert behind(on, lambda b: L.release_due(b, "u4")) == (False, 1) and st(i) == "available"
def test_nothing_due_takes_no_lock(client): row(at=FUTURE); assert behind(on, due) == (False, 0)

def test_release_for_everybody_leaves_a_busy_creator_for_later(client):
    a, b = row(), row(cid="u4"); w, n = behind(lambda db: L.creator_lock(db, C), lambda db: L.release_due(db)); assert not w and (st(a), st(b)) == ("pending", "available")
    with SessionLocal() as db: assert L.release_due(db) >= 1; db.commit()
    assert st(a) == "available"

@pytest.mark.parametrize("status", ["available", "pending", "held"])
@pytest.mark.parametrize("at,end", [(PAST, "available"), (FUTURE, "pending")])
def test_hold_on_and_off_gives_every_row_back(client, status, at, end): i = row(status, at); hold(True); assert st(i) == "held"; hold(False); assert st(i) == end
def test_payout_rows_are_never_touched(client):
    a, b = row("requested", kind="payout", net=-100), row("paid", kind="payout", net=-100); hold(True); release(); hold(False); release(); assert (st(a), st(b)) == ("requested", "paid")
@pytest.mark.parametrize("at,end", [(PAST, "available"), (FUTURE, "pending")])
def test_a_row_left_held_without_a_hold_comes_free(client, at, end): i = row("held", at); release(); assert st(i) == end
def test_a_row_held_under_a_hold_does_not(client): i = row("pending", FUTURE); hold(True); release(); assert st(i) == "held"


# ---------- every caller of release_due ----------
CALLERS = [("riya", "/me/earnings"), ("riya", "/money/me"), ("admin", "/admin/ledger/summary"), ("admin", "/admin/books/liability"), ("admin", f"/admin/ledger/creators/{C}")]
def get(client, hdr, url): return client.get(url, headers=hdr)
@pytest.mark.parametrize("who,url", CALLERS)
def test_callers_under_a_hold_free_nothing_and_without_one_do(client, admin, riya, who, url):
    h, saved = {"riya": riya, "admin": admin}[who], url != "/money/me"   # /money/me shows the moved rows but saves nothing
    money_on(client, admin); hold(True); i = row(); assert get(client, h, url).status_code == 200 and st(i) == ("held" if saved else "pending")
    hold(False); j = row(); r = get(client, h, url); assert r.status_code == 200 and st(j) == ("available" if saved else "pending")
    if not saved: assert r.json()["income"]["balance"]["available"] >= 10000
def test_people_opening_earnings_while_a_hold_goes_on_and_off(client, admin, riya):
    money_on(client, admin); ids = [row() for _ in range(5)]; stop = threading.Event(); bad = []
    def look():
        while not stop.is_set():
            for h, u in ((riya, "/me/earnings"), (admin, "/admin/books/liability")):
                r = client.get(u, headers=h); r.status_code == 200 or bad.append(r.status_code)
    ts = [threading.Thread(target=look) for _ in range(3)]; [t.start() for t in ts]
    for _ in range(8): hold(True); hold(False); ids.append(row())
    hold(True); stop.set(); [t.join(20) for t in ts]; release()
    assert not bad and {st(i) for i in ids} == {"held"}; hold(False); assert {st(i) for i in ids} == {"available"}


# ---------- payout requests ----------
@pytest.fixture()
def cash(client, admin, riya):
    setup(client, admin); client.put("/me/kyc", json=KYC, headers=riya); client.post(f"/admin/kyc/{C}", json={"status": "verified"}, headers=admin)   # ₹1,000 available
def token(c, h, rupees): return c.post("/approvals", headers=h, json={"action": "payout", "payload": f"{rupees:g}"}).json()["token"]
def ask(c, h, rupees, tok): return c.post("/payouts", headers=h, json={"amount": rupees, "approvalToken": tok})
def asked():
    with SessionLocal() as db: return -sum(e.net for e in db.query(L.LedgerEntry).filter_by(creator_id=C, kind="payout", status="requested"))
def during(client, riya, before):
    """The request is stopped between its checks and its save (inside the lock); `before` then runs on another connection."""
    from app import main
    out, real = [], main.consume_approval; inside, go = threading.Event(), threading.Event()
    def slow(*a, **k): inside.set(); go.wait(5); return real(*a, **k)
    tok = token(client, riya, 800); main.consume_approval = slow
    try:
        t = threading.Thread(target=lambda: out.append(ask(client, riya, 800, tok).status_code)); t.start(); assert inside.wait(5); main.consume_approval = real
        o = threading.Thread(target=before); o.start(); o.join(0.7); waited = o.is_alive(); go.set(); t.join(10); o.join(10)
    finally: main.consume_approval = real
    return waited, out[0]

def test_one_request_works(client, riya, cash): assert ask(client, riya, 800, token(client, riya, 800)).status_code == 200 and asked() == 80000
def test_two_requests_at_once_cannot_spend_the_same_money(client, riya, cash):
    two, r = token(client, riya, 700), []
    assert during(client, riya, lambda: r.append(ask(client, riya, 700, two).status_code)) == (True, 200) and r == [400] and asked() == 80000
def test_two_requests_that_fit_both_work(client, riya, cash):
    two, r = token(client, riya, 200), []
    assert during(client, riya, lambda: r.append(ask(client, riya, 200, two).status_code)) == (True, 200) and r == [200] and asked() == 100000
def test_a_hold_waits_for_the_request_before_it(client, riya, cash): assert during(client, riya, lambda: hold(True)) == (True, 200) and is_held() and asked() == 80000
def test_a_request_waits_for_the_hold_before_it(client, riya, cash):
    tok = token(client, riya, 800); w, r = behind(on, lambda b: ask(client, riya, 800, tok).status_code); assert w and r == 403 and asked() == 0
def test_a_request_after_the_hold_ended_works(client, riya, cash):
    hold(True); tok = token(client, riya, 800); w, r = behind(off, lambda b: ask(client, riya, 800, tok).status_code); assert w and r == 200
def test_one_token_used_twice_at_once_works_once(client, riya, cash):
    tok = token(client, riya, 400); out = []; ts = [threading.Thread(target=lambda: out.append(ask(client, riya, 400, tok).status_code)) for _ in range(3)]
    [t.start() for t in ts]; [t.join(10) for t in ts]; assert sorted(out) == [200, 403, 403] and asked() == 40000


# ---------- disputes ----------
@pytest.fixture()
def sale(client, admin): money_on(client, admin, holdDays=7); o = _order(amount=10000); _pay(o); return o
def dispute(c, admin, oid, ref="dp_1"): return c.post("/admin/money/disputes", json={"orderId": oid, "amount": 10000, "providerRef": ref, "reason": "card dispute"}, headers=admin).json()["id"]
def end(c, admin, d, outcome="won"): r = c.post(f"/admin/money/disputes/{d}/resolve", json={"outcome": outcome, "note": "bank letter"}, headers=admin); assert r.status_code == 200; return r
def reason(cid="u4"):
    with SessionLocal() as db: h = db.get(L.PayoutHold, cid); return h.reason if h else None

@pytest.mark.parametrize("outcome", ["won", "lost"])
def test_a_dispute_marks_the_rows_and_gives_them_back(client, admin, sale, outcome):
    a, b = row("available", cid="u4"), row(cid="u4", at=FUTURE); d = dispute(client, admin, sale); assert (st(a), st(b)) == ("held", "held") and is_held("u4")
    end(client, admin, d, outcome); assert (st(a), st(b)) == ("available", "pending") and not is_held("u4")
def test_a_row_that_came_due_during_a_dispute_is_not_stuck(client, admin, sale):
    d = dispute(client, admin, sale); i = row(cid="u4"); release("u4"); assert st(i) == "held"; end(client, admin, d); assert st(i) == "available"
@pytest.mark.parametrize("first", [0, 1])
def test_two_disputes_hold_until_both_are_closed(client, admin, sale, first):
    o2 = _order(amount=10000); _pay(o2); ds = [dispute(client, admin, sale), dispute(client, admin, o2, "dp_2")]
    end(client, admin, ds[first]); assert is_held("u4") and reason() == f"chargeback {ds[1 - first]}"; end(client, admin, ds[1 - first]); assert not is_held("u4")
def test_two_disputes_at_once_both_open(client, admin, sale):
    o2 = _order(amount=10000); _pay(o2); f = lambda o, r: lambda db: D.open_dispute(db, "razorpay", r, o, 10000, "x", "t")  # noqa: E731
    w, r = behind(f(sale, "a"), f(o2, "b")); assert w and r["status"] == "open" and is_held("u4")
def test_the_same_dispute_delivered_twice_at_once_is_one(client, sale):
    f = lambda db: D.open_dispute(db, "razorpay", "a", sale, 10000, "x", "t")  # noqa: E731
    w, r = behind(f, f); assert w and r["id"] == "razorpay:a"
    with SessionLocal() as db: assert db.query(M.KV).filter_by(ns=D.NS).count() == 1
@pytest.mark.parametrize("own", ["order", "no order", "no creator"])
def test_the_same_first_event_delivered_twice_at_once_is_one_whatever_it_belongs_to(client, sale, own):
    if own == "no creator":
        with SessionLocal() as db: db.get(M.Order, sale).creator_id = None; db.commit()
    f = lambda db: D.open_dispute(db, "razorpay", "tw", None if own == "no order" else sale, 10000, "x", "t")  # noqa: E731
    w, r = behind(f, f); assert w and r["id"] == "razorpay:tw" and r["status"] == ("unmatched" if own == "no order" else "open")
    with SessionLocal() as db: assert db.query(M.KV).filter_by(ns=D.NS, key="razorpay:tw").count() == 1
def made(a, oid): a.add(M.KV(ns=D.NS, key="razorpay:dp_w", value={"id": "razorpay:dp_w", "provider": "razorpay", "providerRef": "dp_w", "orderId": oid, "amount": 10000, "status": "open", "reason": "x", "at": 1, "history": []}))
@pytest.mark.parametrize("says", ["no order", "the same order"])
def test_the_second_delivery_finds_it_linked(client, sale, says):
    """It was opened, and linked, while this delivery waited."""
    a = SessionLocal(); D._begin(a, "razorpay:dp_w", None); out = []
    t = threading.Thread(target=lambda: out.append(hook(ev("lost", None if says == "no order" else sale)))); t.start(); t.join(0.7); assert t.is_alive()
    made(a, sale); a.commit(); a.close(); t.join(10); assert not t.is_alive() and dp()["status"] == "lost" and back(sale) == (10000, "chargeback")
@pytest.mark.parametrize("smaller", [True, False])
def test_found_linked_to_another_order_it_holds_none_of_the_first(client, sale, smaller):
    """The event says A; staff linked it to B. Somebody who holds B and then wants A is never waited for in a circle."""
    from app import pay_orders as PO
    from sqlalchemy import text
    o2 = _order(amount=10000); _pay(o2); A, B = (max(sale, o2), min(sale, o2)) if smaller else (min(sale, o2), max(sale, o2))
    a = SessionLocal(); D._begin(a, "razorpay:dp_w", None); b = SessionLocal(); b.execute(text("set local lock_timeout = '2s'")); PO.locked(b, B)
    t = threading.Thread(target=lambda: hook(ev("lost", A))); t.start(); t.join(0.7); assert t.is_alive()
    made(a, B); a.commit(); a.close(); t.join(0.7); assert t.is_alive()   # it waits for B now
    b.info.pop("money_locks", None); b.get(M.Order, A, with_for_update=True); b.commit(); b.close()   # A is free
    t.join(10); assert not t.is_alive() and dp()["status"] == "lost" and back(B) == (10000, "chargeback") and back(A) == (0, "paid")
def test_it_refuses_to_start_with_a_lock_it_could_not_let_go(client, sale):
    from app import pay_orders as PO
    with SessionLocal() as db:
        PO.locked(db, sale)
        with pytest.raises(RuntimeError): D.open_dispute(db, "razorpay", "dp_w", sale, 100, "x", "t")
    with SessionLocal() as db: assert D.open_dispute(db, "razorpay", "dp_w", sale, 100, "x", "t")["status"] == "open"
@pytest.mark.parametrize("phase,want", [("lost", (10000, "chargeback")), ("won", (0, "paid"))])
def test_a_first_event_that_is_the_outcome_twice_at_once(client, sale, phase, want):
    r = together(lambda: hook(ev(phase, sale)), lambda: hook(ev(phase, sale))); assert not any(isinstance(x, Exception) for x in r) and dp()["status"] == phase and back(sale) == want and not is_held("u4")
@pytest.mark.parametrize("when", ["before", "during"])
@pytest.mark.parametrize("why", ["staff", "risk:f1 x"])
def test_a_persons_or_the_risk_hold_outlives_the_dispute(client, admin, sale, when, why):
    if when == "before": hold(True, "u4", why)
    d = dispute(client, admin, sale)
    if when == "during": hold(True, "u4", why)
    end(client, admin, d); assert reason() == why
def test_a_risk_hold_that_ends_leaves_an_open_dispute_held(client, admin, sale):
    from app.routes_risk import _end_hold
    hold(True, "u4", "risk:f1 x"); d = dispute(client, admin, sale)
    with SessionLocal() as db: _end_hold(db, "u4", "t"); db.commit()
    assert reason() == f"chargeback {d}"; end(client, admin, d); assert not is_held("u4")
def test_a_risk_hold_that_ends_without_a_dispute_is_gone(client, sale):
    from app.routes_risk import _end_hold
    hold(True, "u4", "risk:f1 x")
    with SessionLocal() as db: _end_hold(db, "u4", "t"); db.commit()
    assert not is_held("u4")


# ---------- what somebody else decided is never undone ----------
def test_a_repeated_opened_event_does_not_reopen_a_closed_dispute(client, admin, sale):
    ev = {"event": "payment.dispute.created", "payload": {"dispute": {"entity": {"id": "dp_1", "amount": 10000}}, "payment": {"entity": {"notes": {"orderId": sale}}}}}
    did = dispute(client, admin, sale); b = SessionLocal(); had = D._get(b, did); assert had.value["status"] == "open"; end(client, admin, did); D.from_webhook(b, "razorpay", ev); b.commit(); b.close()
    with SessionLocal() as db: assert D._get(db, did).value["status"] == "won"
    assert not is_held("u4")
def test_a_first_opened_event_is_stored(client, sale):
    ev = {"event": "payment.dispute.created", "payload": {"dispute": {"entity": {"id": "dp_9", "amount": 10000}}, "payment": {"entity": {"notes": {"orderId": sale}}}}}
    with SessionLocal() as db: D.from_webhook(db, "razorpay", ev); db.commit(); assert D._get(db, "razorpay:dp_9").value["status"] == "open"
def test_two_people_linking_one_dispute_one_wins(client, admin, sale):
    o2 = _order(amount=10000, creator="usr_riya"); _pay(o2)
    with SessionLocal() as db: did = D.open_dispute(db, "razorpay", "dp_u", None, 10000, "x", "t")["id"]; db.commit()
    out = []; ts = [threading.Thread(target=lambda o=o: out.append(client.post(f"/admin/money/disputes/{did}/link", json={"orderId": o}, headers=admin).status_code)) for o in (sale, o2)]
    [t.start() for t in ts]; [t.join(10) for t in ts]; assert sorted(out) == [200, 409] and is_held("u4") != is_held(C)


# ---------- lock order: order row, creator, KV or token; nothing here may wait in a circle ----------
def together(*fs):
    out, go = [], threading.Barrier(len(fs)); res = [None] * len(fs)
    def run(i):
        go.wait(5)
        try: res[i] = fs[i]()
        except Exception as e: res[i] = e
    ts = [threading.Thread(target=run, args=(i,)) for i in range(len(fs))]; [t.start() for t in ts]; [t.join(20) for t in ts]
    assert not any(t.is_alive() for t in ts) and not any(isinstance(r, Exception) for r in res), res; return res

@pytest.mark.parametrize("turn", range(4))
def test_request_decide_hold_and_release_at_once(client, admin, riya, cash, turn):
    pid = ask(client, riya, 100, token(client, riya, 100)).json()["id"]; tok = token(client, riya, 300)
    at = client.post("/admin/approvals", headers=admin, json={"action": "payout", "payload": f"decide:{pid}:approved"}).json()["token"]
    row(); r = together(lambda: ask(client, riya, 300, tok).status_code, lambda: (lambda x: (x.status_code, x.json().get("detail", "")))(client.post(f"/admin/payouts/{pid}/decide", headers=admin, json={"decision": "approved", "approvalToken": at})),
                        lambda: hold(True), lambda: client.get("/admin/books/liability", headers=admin).status_code)
    code, why = r[1]
    assert r[0] in (200, 403) and code in (200, 409) and r[3] == 200 and is_held()   # 409: the hold came first, so the payout waits (owner decision 42, ledger.payable)
    assert code == 200 or str(why).startswith("It waits: payouts are on hold"), why   # no other 409 passes (vibeloop3)
    with SessionLocal() as db: assert db.get(M.Payout, pid).status == ("approved" if code == 200 else "pending_review")
    after_decide_beside_a_hold(client, admin, pid, at, code)
def decide(client, admin, pid, at): return client.post(f"/admin/payouts/{pid}/decide", headers=admin, json={"decision": "approved", "approvalToken": at})
def of_payout(pid):
    """What an approval would have written: the payout, its ledger row, the audit, the person's notice, whether a transfer exists."""
    from app.payouts import PayoutTransfer
    with SessionLocal() as db:
        p = db.get(M.Payout, pid)
        return {"status": p.status, "by": p.reviewed_by, "row": [(e.status, e.net) for e in db.query(L.LedgerEntry).filter_by(creator_id=C, kind="payout").order_by(L.LedgerEntry.id) if e.net == -10000],
                "audits": db.query(M.Audit).filter(M.Audit.action == "payout.approved", M.Audit.detail == pid).count(), "told": db.query(M.Notice).filter(M.Notice.user_id == C, M.Notice.title == "Payout approved").count(),
                "transfer": db.get(PayoutTransfer, pid) is not None}
WAITING = {"status": "pending_review", "by": None, "row": [("requested", -10000)], "audits": 0, "told": 0, "transfer": False}
def after_decide_beside_a_hold(client, admin, pid, at, code):
    """Owner decision 42: while a hold is on, a payout is neither approved nor sent. 409: nothing was written and the approval isn't used up. 200: approved before the hold, and it isn't sent while the hold is on."""
    was = of_payout(pid)
    if code == 409:
        assert was == WAITING
        again = decide(client, admin, pid, at); assert again.status_code == 409 and "It waits" in again.json()["detail"] and of_payout(pid) == WAITING
        hold(False); assert decide(client, admin, pid, at).status_code == 200      # the same approval still stands
    else:
        assert was == {**WAITING, "status": "approved", "by": was["by"], "audits": 1, "told": 1} and was["by"]
        s = client.post(f"/admin/payouts/{pid}/send", headers=admin, json={"provider": "sandbox"}); assert s.status_code == 409 and "It waits" in s.json()["detail"] and of_payout(pid) == was
def asked_and_approval(client, admin, riya):
    pid = ask(client, riya, 100, token(client, riya, 100)).json()["id"]
    return pid, client.post("/admin/approvals", headers=admin, json={"action": "payout", "payload": f"decide:{pid}:approved"}).json()["token"]
def test_the_hold_first_then_the_approval_waits(client, admin, riya, cash):
    pid, at = asked_and_approval(client, admin, riya); hold(True); r = decide(client, admin, pid, at)
    assert r.status_code == 409 and "It waits" in r.json()["detail"]; after_decide_beside_a_hold(client, admin, pid, at, 409)
def test_the_approval_first_then_it_is_not_sent(client, admin, riya, cash):
    pid, at = asked_and_approval(client, admin, riya); assert decide(client, admin, pid, at).status_code == 200
    hold(True); after_decide_beside_a_hold(client, admin, pid, at, 200)
    assert decide(client, admin, pid, at).status_code == 409      # decided is decided
@pytest.mark.parametrize("turn", range(4))
def test_lost_dispute_new_dispute_refund_and_payout_at_once(client, admin, riya, cash, turn):
    from app import routes_recon as RC; from app.models_recon import Refund
    os_ = [_order(amount=10000, creator=C) for _ in range(3)]; [_pay(o) for o in os_]
    d = dispute(client, admin, os_[0]); rid = client.post("/admin/money/refunds", json={"orderId": os_[1], "reason": "x"}, headers=admin).json()["id"]; hold(False); tok = token(client, riya, 300)
    def refund():
        with SessionLocal() as db: RC.finalize(db, db.get(Refund, rid), "processed", "rf", "t"); db.commit()
    r = together(lambda: end(client, admin, d, "lost").status_code, lambda: dispute(client, admin, os_[2], "dp_2"), refund, lambda: ask(client, riya, 300, tok).status_code)
    assert r[0] == 200 and r[3] in (200, 403) and is_held()
@pytest.mark.parametrize("ok", [True, False])
def test_publish_still_uses_its_token_once(client, riya, ok):
    from app.security import consume_approval
    tok = client.post("/approvals", headers=riya, json={"action": "publish", "payload": "l:public"}).json()["token"]
    f = lambda db: consume_approval(db, db.get(M.User, C), tok, "publish", "l:public" if ok else "l:other").action  # noqa: E731
    if ok: w, r = behind(f, f); assert w and getattr(r, "status_code", 0) == 403
    else:
        with SessionLocal() as db, pytest.raises(Exception) as e: f(db)
        assert e.value.status_code == 403

def test_a_change_not_yet_saved_survives_the_refresh(client):
    """release_due writes what is pending first; a change made on an object afterwards is left alone."""
    i = row()
    with SessionLocal() as db: e = db.get(L.LedgerEntry, i); e.note = "mine"; L.release_due(db, C); e.settlement_id = "S"; L._forget_status(db); db.commit()
    with SessionLocal() as db: e = db.get(L.LedgerEntry, i); assert (e.note, e.settlement_id, e.status) == ("mine", "S", "available")


# ---------- decided before the order is known; amounts ----------
def ev(phase, oid=None, amount=10000, ref="dp_w"): return {"event": f"payment.dispute.{phase}", "payload": {"dispute": {"entity": {"id": ref, "amount": amount}}, "payment": {"entity": {"notes": {"orderId": oid} if oid else {}}}}}
def hook(*e):
    for x in e:
        with SessionLocal() as db: D.from_webhook(db, "razorpay", x); db.commit()
def dp(ref="dp_w"):
    with SessionLocal() as db: return dict(D._get(db, f"razorpay:{ref}").value)
def link(c, admin, oid): return c.post("/admin/money/disputes/razorpay:dp_w/link", json={"orderId": oid}, headers=admin)
def back(oid):
    with SessionLocal() as db: return -sum(e.gross for e in db.query(L.LedgerEntry).filter_by(order_id=oid, kind="refund", account="platform")), db.get(M.Order, oid).status
def alerted(oid):
    with SessionLocal() as db: return db.query(M.Audit).filter(M.Audit.action == "order.unknown_alert", M.Audit.detail.startswith(oid)).count()

@pytest.mark.parametrize("opened", [True, False])
@pytest.mark.parametrize("phase,want", [("lost", (10000, "chargeback")), ("won", (0, "paid"))])
def test_an_outcome_before_the_link_is_carried_out_at_the_link(client, admin, sale, opened, phase, want):
    if opened: hook(ev("created"))
    hook(ev(phase)); assert dp()["status"] == "unmatched" and dp()["outcome"] == phase and back(sale) == (0, "paid")
    assert link(client, admin, sale).json()["status"] == phase and back(sale) == want and not is_held("u4")
    assert link(client, admin, sale).status_code == 409 and back(sale) == want
def test_without_an_outcome_the_link_only_opens(client, admin, sale): hook(ev("created")); assert link(client, admin, sale).json()["status"] == "open" and is_held("u4") and back(sale) == (0, "paid")
def test_owners_are_told_once_that_an_outcome_waits(client, sale):
    hook(ev("created"), ev("lost"), ev("lost"))
    with SessionLocal() as db: assert db.query(M.Audit).filter_by(action="dispute.outcome_waits").count() == 1 and db.query(M.Notice).filter_by(title="A payment dispute needs its order").count() >= 1
def test_the_last_outcome_counts(client, admin, sale): hook(ev("lost"), ev("won")); assert link(client, admin, sale).json()["status"] == "won" and back(sale) == (0, "paid")
@pytest.mark.parametrize("lost,booked,n", [(10000, 10000, 0), (4000, 4000, 1), (0, 6000, 0), (99999, 10000, 1), (6000, 6000, 0)])
def test_a_lost_dispute_is_booked_with_the_gateways_amount(client, sale, lost, booked, n):
    first = 10000 if lost == 10000 else 6000; hook(ev("created", sale, first), ev("lost", sale, lost)); assert back(sale) == (booked, "chargeback") and alerted(sale) == n
@pytest.mark.parametrize("lost,booked,n", [(4000, 4000, 0), (99999, 10000, 1), (0, 6000, 0)])
def test_the_same_when_linked_later(client, admin, sale, lost, booked, n):
    hook(ev("created", None, 6000), ev("lost", None, lost)); link(client, admin, sale); assert back(sale) == (booked, "chargeback") and alerted(sale) == n
def test_an_unknown_order_id_is_unmatched_not_guessed(client, sale): hook(ev("created", "ord_nope"), ev("lost", "ord_nope")); assert dp()["status"] == "unmatched" and back(sale) == (0, "paid")
def test_a_lost_event_waits_for_the_link_and_is_then_carried_out(client, admin, sale):
    hook(ev("created")); r = []
    def first(db): r.append(D._get(db, "razorpay:dp_w")); from app import pay_orders as PO; PO.locked(db, sale); k = db.get(M.KV, (D.NS, "razorpay:dp_w"), with_for_update=True, populate_existing=True); k.value = {**k.value, "orderId": sale, "status": "open"}
    w, x = behind(first, lambda b: D.from_webhook(b, "razorpay", ev("lost"))); assert w and x["status"] == "lost" and back(sale) == (10000, "chargeback")
@pytest.mark.parametrize("turn", range(4))
def test_link_and_lost_event_at_once_end_the_same(client, admin, sale, turn):
    hook(ev("created")); r = together(lambda: link(client, admin, sale).status_code, lambda: hook(ev("lost"))); assert r[0] == 200 and dp()["status"] == "lost" and back(sale) == (10000, "chargeback") and not is_held("u4")

@pytest.mark.parametrize("phase,want", [("lost", (10000, "chargeback")), ("won", (0, "paid"))])
def test_an_outcome_that_is_the_first_we_hear_is_stored(client, sale, phase, want): hook(ev(phase, sale)); assert dp()["status"] == phase and back(sale) == want and not is_held("u4")
def test_a_lost_event_for_a_dispute_closed_meanwhile_changes_and_reports_nothing(client, admin, sale):
    did = dispute(client, admin, sale, "dp_w"); b = SessionLocal(); had = D._get(b, did); assert had.value["status"] == "open"; end(client, admin, did); D.from_webhook(b, "razorpay", ev("lost", sale, 4000)); b.commit(); b.close()
    assert dp()["status"] == "won" and back(sale) == (0, "paid") and alerted(sale) == 0


# ---------- no amount in any event: a person decides ----------
def settle(c, admin, outcome="lost", **b): return c.post("/admin/money/disputes/razorpay:dp_w/resolve", json={"outcome": outcome, "note": "bank letter", **b}, headers=admin)
@pytest.mark.parametrize("none", [0, -500])
def test_lost_without_an_amount_books_nothing_keeps_the_hold_and_tells_owners_once(client, sale, none):
    hook(ev("created", sale, none), ev("lost", sale, none), ev("lost", sale, none)); assert dp()["status"] == "open" and back(sale) == (0, "paid") and is_held("u4") and alerted(sale) == 1
@pytest.mark.parametrize("none", [0, -500])
def test_won_needs_no_amount(client, sale, none): hook(ev("created", sale, none), ev("won", sale, none)); assert dp()["status"] == "won" and back(sale) == (0, "paid") and not is_held("u4")
def test_won_after_lost_without_an_amount_ends_it(client, sale): hook(ev("created", sale, 0), ev("lost", sale, 0), ev("won", sale, 0)); assert dp()["status"] == "won" and not is_held("u4") and back(sale) == (0, "paid")
@pytest.mark.parametrize("later", ["lost", "created"])
def test_an_amount_that_comes_later_is_booked(client, sale, later): hook(ev("created", sale, 0), ev("lost", sale, 0), ev(later, sale, 4000)); assert dp()["status"] == "lost" and back(sale) == (4000, "chargeback") and not is_held("u4")
def test_an_amount_alone_decides_nothing(client, sale): hook(ev("created", sale, 0), ev("created", sale, 4000)); assert dp()["status"] == "open" and dp()["amount"] == 4000 and is_held("u4") and back(sale) == (0, "paid")
def test_the_gateways_first_amount_is_not_replaced_by_a_later_opening(client, sale): hook(ev("created", sale, 6000), ev("created", sale, 4000)); assert dp()["amount"] == 6000
@pytest.mark.parametrize("amount,code,want", [(None, 409, (0, "paid")), (0, 422, (0, "paid")), (-1, 422, (0, "paid")), (10001, 400, (0, "paid")), (4000, 200, (4000, "chargeback")), (10000, 200, (10000, "chargeback"))])
def test_a_person_enters_the_amount(client, admin, sale, amount, code, want):
    hook(ev("created", sale, 0)); r = settle(client, admin, **({} if amount is None else {"amount": amount})); assert r.status_code == code and back(sale) == want and is_held("u4") is (code != 200)
@pytest.mark.parametrize("amount,code", [(6000, 200), (5000, 409), (None, 200)])
def test_a_person_cannot_replace_the_gateways_amount(client, admin, sale, amount, code):
    hook(ev("created", sale, 6000)); r = settle(client, admin, **({} if amount is None else {"amount": amount})); assert r.status_code == code and back(sale)[0] == (6000 if code == 200 else 0)
def test_a_person_closes_it_as_won_without_an_amount(client, admin, sale): hook(ev("created", sale, 0)); assert settle(client, admin, "won").status_code == 200 and not is_held("u4") and back(sale) == (0, "paid")
@pytest.mark.parametrize("amount,code,want", [(None, 200, (0, "paid")), (4000, 200, (4000, "chargeback")), (10001, 400, (0, "paid"))])
def test_linking_a_lost_one_without_an_amount(client, admin, sale, amount, code, want):
    hook(ev("lost", None, 0)); r = client.post("/admin/money/disputes/razorpay:dp_w/link", json={"orderId": sale, **({"amount": amount} if amount else {})}, headers=admin)
    assert r.status_code == code and back(sale) == want and is_held("u4") is (code == 200 and not amount)
    if code == 200 and not amount: assert alerted(sale) == 1 and settle(client, admin, amount=4000).status_code == 200 and back(sale) == (4000, "chargeback")
def test_linking_a_won_one_without_an_amount(client, admin, sale): hook(ev("won", None, 0)); assert link(client, admin, sale).json()["status"] == "won" and not is_held("u4")


# ---------- the lock itself, and the order it stands in ----------
def free(cid=C):
    """Could another session take this creator's lock right now?"""
    with SessionLocal() as db: return L.creator_lock(db, cid, wait=False)
def test_the_lock_answers_true_when_taken_by_waiting_and_by_trying(client):
    with SessionLocal() as a:
        assert L.creator_lock(a, C) is True and L.creator_lock(a, C) is True and L.creator_lock(a, C, wait=False) is True
        assert free() is False and free("u4") is True
    assert free() is True
def test_a_try_is_true_once_it_is_free(client):
    with SessionLocal() as a: assert L.creator_lock(a, C, wait=False) is True and free() is False; a.commit(); assert free() is True
@pytest.mark.parametrize("held,want,ok", [(("order", "1"), ("dispute", "1"), True), (("dispute", "1"), ("creator", "1"), True), (("creator", "1"), ("token", "1"), True), (("order", "1"), ("creator", "1"), True), (("flag", "1"), ("creator", "1"), True), (("payout", "1"), ("token", "1"), True),
    (("creator", "1"), ("order", "1"), False), (("creator", "1"), ("dispute", "1"), False), (("dispute", "1"), ("order", "1"), False), (("token", "1"), ("creator", "1"), False), (("refund", "1"), ("dispute", "1"), False), (("creator", "1"), ("flag", "1"), False),
    (("creator", "1"), ("creator", "2"), True), (("creator", "2"), ("creator", "1"), False), (("creator", "1"), ("creator", "1"), True), (("order", "1"), ("order", "1"), True)])
def test_the_rule(client, held, want, ok):
    from app import locks
    with SessionLocal() as db:
        db.execute(__import__("sqlalchemy").text("select 1")); locks.took(db, *held)
        if ok: locks.took(db, *want)
        else:
            with pytest.raises(AssertionError): locks.took(db, *want)
@pytest.mark.parametrize("end_by", ["commit", "rollback"])
def test_the_rule_starts_again_with_each_transaction(client, end_by):
    with SessionLocal() as db: L.creator_lock(db, C); getattr(db, end_by)(); from app import pay_orders as PO; PO.locked(db, "ord_x")
def test_every_lock_helper_says_so(client):
    """A helper that takes a money row or the creator's lock without telling locks.py would escape the rule."""
    import pathlib, re, app
    root = pathlib.Path(app.__file__).parent
    for f, n in (("pay_orders.py", 1), ("payouts.py", 1), ("security.py", 1), ("disputes.py", 1)):
        src = (root / f).read_text(); assert len(re.findall(r"with_for_update=True", src)) == n and "took(" in src, f
    for p in root.glob("*.py"):
        assert p.name == "ledger.py" or "creatormoney:" not in p.read_text(), p.name
        assert not re.search(r"db\.get\((?:M\.Order|M\.Payout|RiskFlag|R\.Refund), [^)]*with_for_update", p.read_text()) or p.name in ("pay_orders.py", "payouts.py", "routes_risk.py", "routes_recon.py"), p.name


# ---------- what would have met in a circle ----------
def test_a_first_event_waits_for_the_order_without_the_creator(client, sale):
    from app import pay_orders as PO
    from sqlalchemy import text
    a = SessionLocal(); PO.locked(a, sale); t = threading.Thread(target=lambda: hook(ev("lost", sale))); t.start(); t.join(0.7); assert t.is_alive()
    a.execute(text("set local lock_timeout = '1s'")); L.creator_lock(a, "u4"); a.commit(); a.close(); t.join(10)   # resolve or link of another dispute of this order goes on
    assert not t.is_alive() and dp()["status"] == "lost"
def test_the_liability_page_keeps_no_creator_locked(client, admin, monkeypatch):
    real, seen = L.balances, []
    def spy(db, cid, *a, **k): row(cid=cid); b = real(db, cid, *a, **k); seen.append((cid, all(free(c) for c in (C, "u4")))); return b
    row(); row(cid="u4"); monkeypatch.setattr(L, "balances", spy)
    assert client.get("/admin/books/liability", headers=admin).status_code == 200 and {c for c, _ in seen} >= {C, "u4"} and all(ok for _, ok in seen)
def due_flags(*cids):
    from app.routes_risk import RiskFlag
    with SessionLocal() as db: db.add_all(RiskFlag(kind="circular_money", severity="high", subject_type="creator", subject_id=c, action="hold_due", dedupe=M.nid("d")) for c in cids); db.commit()
def scan():
    from app import routes_risk as RR
    with SessionLocal() as db: return RR.scan(db, force=True)
def actions():
    from app.routes_risk import RiskFlag
    with SessionLocal() as db: return {f.subject_id: f.action for f in db.query(RiskFlag).filter(RiskFlag.subject_id.in_((C, "u4")))}
def test_the_scan_holds_one_creator_at_a_time(client, monkeypatch):
    real, seen = L.set_hold, []
    def spy(db, cid, *a): seen.append([c for c in (C, "u4") if c != cid and not free(c)]); return real(db, cid, *a)
    due_flags(C, "u4"); monkeypatch.setattr(L, "set_hold", spy); scan(); assert seen == [[], []] and is_held() and is_held("u4") and actions() == {C: "auto_hold", "u4": "auto_hold"}
def test_while_it_looks_the_scan_holds_nobody(client, monkeypatch):
    from app import routes_risk as RR
    out = []
    def found(db, cfg, now): f = RR.flag(db, "circular_money", "high", "creator", C, {}, {**cfg, "autoHoldOnHigh": True}); out.append(free()); return [f]
    monkeypatch.setattr(RR, "DETECTORS", [found]); r = scan(); assert out == [True] and r["autoHolds"] == 1 and is_held()
@pytest.mark.parametrize("which", [0, 1])
def test_one_flag_that_fails_stops_nobody_and_is_tried_again(client, monkeypatch, which):
    real, cids = L.set_hold, [C, "u4"]; due_flags(*cids)
    def boom(db, cid, *a):
        if cid == cids[which]: raise RuntimeError("x")
        return real(db, cid, *a)
    monkeypatch.setattr(L, "set_hold", boom); r = scan(); assert r["autoHolds"] == 1 and [is_held(c) for c in cids] == [which != 0, which != 1]
    monkeypatch.setattr(L, "set_hold", real); scan(); assert is_held() and is_held("u4")
def resolve_flag(client, admin, action):
    from app.routes_risk import RiskFlag
    with SessionLocal() as db: fid = db.query(RiskFlag).filter_by(subject_id=C).one().id
    r = client.post(f"/admin/risk/flags/{fid}/resolve", json={"action": action, "note": "looked at it"}, headers=admin); assert r.status_code == 200, r.text
@pytest.mark.parametrize("action,held_after", [("confirm", True), ("dismiss", False)])
def test_deciding_between_the_scan_and_the_hold(client, admin, action, held_after):
    due_flags(C); resolve_flag(client, admin, action); assert is_held() is held_after; scan(); assert is_held() is held_after
def test_confirming_one_that_asked_for_no_hold_puts_none_on(client, admin):
    from app.routes_risk import RiskFlag
    due_flags(C)
    with SessionLocal() as db: db.query(RiskFlag).filter_by(subject_id=C).one().action = ""; db.commit()
    resolve_flag(client, admin, "confirm"); assert not is_held()
def test_a_hold_already_on_is_left_as_it_is(client): hold(True, C, "staff says"); due_flags(C); scan(); assert reason(C) == "staff says" and actions() == {C: ""}
def test_staff_who_decide_first_are_not_overruled(client):
    from app.routes_risk import RiskFlag
    due_flags(C)
    with SessionLocal() as db: f = db.query(RiskFlag).filter_by(subject_id=C).one(); f.action, f.status = "dismiss", "dismissed"; db.commit()
    scan(); assert not is_held()
@pytest.mark.parametrize("amount,code", [(10001, 400), (4000, 200)])
def test_linked_while_somebody_resolves_the_order_still_limits_the_amount(client, admin, sale, monkeypatch, amount, code):
    hook(ev("created", None, 0)); real, once = D._get, []
    def late(db, did):
        r = real(db, did)
        if not once: once.append(1); assert link(client, admin, sale).status_code == 200
        return r
    monkeypatch.setattr(D, "_get", late); r = settle(client, admin, amount=amount); assert r.status_code == code and back(sale)[0] == (4000 if code == 200 else 0)
