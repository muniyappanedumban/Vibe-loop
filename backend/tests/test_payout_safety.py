"""A creator payout is sent at most once, by one provider, and the books follow what the provider reports."""
import base64, hashlib, hmac, json, threading, time
import httpx, pytest
from app import models as M, ledger as L, journal as J, payouts as P, resilience
from app.db import SessionLocal
from app.providers import razorpayx, cashfree_payouts
from app.providers.common import ProviderError, ProviderRefused
from tests.test_payouts_kyc import KYC, approve, request_payout, setup
from tests.test_pay_order_safety import FREE, _loop_stall
from tests.turns import blocked
pytestmark = pytest.mark.usefixtures("dated")   # payouts are for known adults (39 sweep); the seed people have no date


@pytest.fixture()
def pid(client, admin, riya):
    setup(client, admin); client.put("/me/kyc", json=KYC, headers=riya); client.post("/admin/kyc/usr_riya", json={"status": "verified"}, headers=admin)
    p = request_payout(client, riya).json()["id"]; approve(client, admin, p); return p
def send(c, h, pid, prov="razorpayx"): return c.post(f"/admin/payouts/{pid}/send", json={"provider": prov}, headers=h)
def st(pid):
    with SessionLocal() as db: p, t = db.get(M.Payout, pid), db.get(P.PayoutTransfer, pid); return p.status, t.provider if t else None, t.status if t else None
def audits(a, pid):
    with SessionLocal() as db: return db.query(M.Audit).filter(M.Audit.action == a, M.Audit.detail.startswith(pid)).count()
def book(pid):
    with SessionLocal() as db: return db.query(J.JournalEntry).filter_by(idem=f"payout:{pid}").count(), db.query(J.JournalEntry).filter_by(idem=f"payout_return:{pid}").count()
def have(c, riya): e = c.get("/me/earnings", headers=riya).json(); return e["available"], e["paid"]
def fake(monkeypatch, f, mod=razorpayx): n = []; monkeypatch.setattr(mod, "send", lambda cfg, **k: (n.append(k["payout_id"]), f(k))[1]); return n
def boom(e):
    def f(k): raise e
    return f
OK = lambda k: {"ref": "pout_1", "status": "processing"}  # noqa: E731
def hook(c, pid, event="payout.processed", status="processed", amount=10000, utr="UTR1"):
    ent = {"id": "pout_1", "status": status, "utr": utr, "notes": {"payoutId": pid}, **({"amount": amount} if amount is not None else {})}
    b = json.dumps({"event": event, "n": time.time_ns(), "payload": {"payout": {"entity": ent}}}).encode()
    return c.post("/webhooks/razorpayx", content=b, headers={"X-Razorpay-Signature": hmac.new(b"rzpx_wh", b, hashlib.sha256).hexdigest()})
def cf_req(pid, status="SUCCESS"):
    ts, b = str(int(time.time())), json.dumps({"type": "TRANSFER_" + status, "data": {"transfer": {"transfer_id": pid, "status": status}}}).encode()
    return b, {"x-webhook-timestamp": ts, "x-webhook-signature": base64.b64encode(hmac.new(b"cfp_wh", ts.encode() + b, hashlib.sha256).digest()).decode()}


@pytest.mark.parametrize("err", [ProviderError("?"), RuntimeError("x"), KeyError("id")])
def test_a_lost_answer_can_never_be_paid_again_by_the_other_provider(client, admin, pid, monkeypatch, err):
    a, b = fake(monkeypatch, boom(err)), fake(monkeypatch, OK, cashfree_payouts)
    assert send(client, admin, pid).status_code == 503 and st(pid) == ("processing", "razorpayx", "processing")
    assert send(client, admin, pid, "cashfreePayouts").status_code == 409 and send(client, admin, pid).status_code == 409
    assert len(a) == 1 and b == [] and audits("payout.alert", pid) == 1
    assert client.post(f"/admin/payouts/{pid}/failed", json={"reason": "guess"}, headers=admin).status_code == 409   # nobody can just hand the money back

def test_a_definite_refusal_can_be_sent_again(client, admin, pid, monkeypatch):
    fake(monkeypatch, boom(ProviderRefused("no"))); b = fake(monkeypatch, OK, cashfree_payouts)
    assert send(client, admin, pid).status_code == 502 and st(pid)[0] == "approved"
    assert send(client, admin, pid, "cashfreePayouts").status_code == 200 and st(pid)[:2] == ("processing", "cashfreePayouts") and len(b) == 1

@pytest.mark.parametrize("other", ["razorpayx", "cashfreePayouts"])
def test_two_clicks_send_once(client, admin, pid, monkeypatch, other):
    gate = threading.Event(); threading.Timer(1.5, gate.set).start(); slow = lambda k: (gate.wait(3), OK(k))[1]  # noqa: E731
    a, b, out = fake(monkeypatch, slow), fake(monkeypatch, slow, cashfree_payouts), []
    ts = [threading.Thread(target=lambda x=x: out.append(send(client, admin, pid, x).status_code)) for x in ("razorpayx", other)]; [t.start() for t in ts]; [t.join(20) for t in ts]
    assert sorted(out) == [200, 409] and len(a) + len(b) == 1

def test_nothing_is_locked_while_the_provider_is_called(client, admin, pid, monkeypatch):
    def f(k):
        with SessionLocal() as db: assert db.get(M.Payout, pid, with_for_update={"nowait": True}).status == "processing"
        return OK(k)
    fake(monkeypatch, f); assert send(client, admin, pid).status_code == 200

def test_a_webhook_faster_than_the_answer_stays(client, admin, riya, pid, monkeypatch):
    fake(monkeypatch, lambda k: (hook(client, pid), {"ref": "pout_1", "status": "processing"})[1]); r = send(client, admin, pid)
    assert r.json()["status"] == "paid" and st(pid)[2] == "paid" and have(client, riya) == (90000, 10000)

def test_the_lost_answer_is_settled_by_its_webhook(client, admin, riya, pid, monkeypatch):
    n = fake(monkeypatch, boom(ProviderError("?"))); assert send(client, admin, pid).status_code == 503 and n == [pid]; hook(client, pid); hook(client, pid, "payout.updated")
    assert st(pid)[0] == "paid" and book(pid) == (1, 0) and have(client, riya) == (90000, 10000)

@pytest.mark.parametrize("second", [True, False])
def test_one_click_waits_when_a_second_person_is_needed(client, admin, riya, pid, monkeypatch, second):
    n = fake(monkeypatch, OK); assert client.put("/admin/approvals/settings", json={"enabled": second}, headers=admin).status_code == 200
    r = send(client, admin, pid); assert r.status_code == (202 if second else 200) and n == ([] if second else [pid])
    assert st(pid) == (("approved", None, None) if second else ("processing", "razorpayx", "processing")) and book(pid) == (0, 0) and have(client, riya) == (90000, 0)   # reserved either way, paid in neither
@pytest.mark.parametrize("mc", [False, True])
def test_only_a_second_person_marks_an_unclear_one_paid(client, admin, riya, pid, monkeypatch, mc):
    n = fake(monkeypatch, boom(ProviderError("?"))); assert send(client, admin, pid).status_code == 503 and n == [pid] and st(pid)[0] == "processing"   # really unclear, and only then the second person is switched on
    if mc: assert client.put("/admin/approvals/settings", json={"enabled": True}, headers=admin).status_code == 200
    U = f"/admin/payouts/{pid}/paid"; B = {"reference": "UTR-seen"}
    assert client.post(U, json=B, headers=admin).status_code == 409   # it may still be on its way
    with SessionLocal() as db: db.get(P.PayoutTransfer, pid).at -= 301_000; db.commit()
    r = client.post(U, json=B, headers=admin); assert r.status_code == 202 and st(pid)[0] == "processing" and book(pid) == (0, 0)   # owner decision 47: also with maker-checker off
    A = f"/admin/approvals/requests/{r.json()['request']['id']}/approve"; assert client.post(A, headers=admin).status_code == 403 and st(pid)[0] == "processing"
    from tests.test_admin_roles import as_role
    assert client.post(A, headers=as_role(client, "finance_admin")).json()["status"] == "executed" and st(pid)[0] == "paid" and book(pid) != (0, 0)
@pytest.mark.parametrize("first", ["paid", "failed"])
def test_its_webhook_before_the_second_person_wins(client, admin, riya, pid, monkeypatch, first):
    from tests.test_admin_roles import as_role
    n = fake(monkeypatch, boom(ProviderError("?"))); assert send(client, admin, pid).status_code == 503 and n == [pid] and st(pid)[0] == "processing"
    with SessionLocal() as db: db.get(P.PayoutTransfer, pid).at -= 301_000; db.commit()
    r = client.post(f"/admin/payouts/{pid}/paid", json={"reference": "UTR-seen"}, headers=admin)
    hook(client, pid) if first == "paid" else hook(client, pid, "payout.failed", "failed"); before = book(pid)
    q = client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", headers=as_role(client, "finance_admin")).json()
    assert q["status"] == "failed" and st(pid)[0] == first and book(pid) == before

def test_money_that_comes_back_after_paid_is_booked_once(client, admin, riya, pid, monkeypatch):
    fake(monkeypatch, OK); send(client, admin, pid); hook(client, pid)
    for _ in range(2): hook(client, pid, "payout.reversed", "reversed")
    assert st(pid)[0] == "failed" and book(pid) == (1, 1) and have(client, riya) == (100000, 0) and audits("payout.alert", pid) == 1
    hook(client, pid); assert st(pid)[0] == "failed" and book(pid) == (1, 1) and audits("payout.alert", pid) == 2   # back and forth: a person decides

def test_money_that_left_after_failed_is_booked_and_reported(client, admin, riya, pid, monkeypatch):
    fake(monkeypatch, OK); send(client, admin, pid); hook(client, pid, "payout.failed", "failed"); assert have(client, riya)[0] == 100000
    hook(client, pid); assert st(pid)[0] == "paid" and book(pid) == (1, 0) and have(client, riya) == (90000, 10000) and audits("payout.alert", pid) == 1

def test_another_providers_event_settles_nothing_and_blocks_sending(client, admin, pid, monkeypatch):
    b, h = cf_req(pid); client.post("/webhooks/cashfree-payouts", content=b, headers=h); assert st(pid)[0] == "processing" and book(pid) == (0, 0) and audits("payout.alert", pid) == 1
    fake(monkeypatch, OK); assert send(client, admin, pid).status_code == 409

@pytest.mark.parametrize("amount,paid", [(10000, True), (9999, False), (10001, False), (None, True)])
def test_the_amount_must_match_when_the_provider_gives_one(client, admin, pid, monkeypatch, amount, paid):
    fake(monkeypatch, OK); send(client, admin, pid); hook(client, pid, amount=amount); assert (st(pid)[0] == "paid") is paid and audits("payout.alert", pid) == int(not paid)

def test_two_settlements_at_once_count_once(client, admin, riya, pid, monkeypatch):
    fake(monkeypatch, OK); send(client, admin, pid); a, b, done = SessionLocal(), SessionLocal(), []; had = b.get(M.Payout, pid)
    P.settle(a, pid, "paid", "U", "webhook:razorpayx"); t = threading.Thread(target=lambda: (P.settle(b, pid, "failed", "U", "provider:razorpayx"), b.commit(), done.append(1))); t.start(); assert blocked(t) and not done
    a.commit(); t.join(10); a.close(); b.close(); assert done and st(pid)[0] == "paid" and have(client, riya) == (90000, 10000)

@pytest.mark.parametrize("prov", ["razorpayx", "cashfree-payouts"])
def test_a_waiting_payout_webhook_does_not_stop_the_worker(client, admin, pid, monkeypatch, prov):
    mod = razorpayx if prov == "razorpayx" else cashfree_payouts; fake(monkeypatch, OK, mod); send(client, admin, pid, "razorpayx" if prov == "razorpayx" else "cashfreePayouts")
    holder = SessionLocal(); holder.get(M.Payout, pid, with_for_update=True)
    if prov == "razorpayx":
        b = json.dumps({"event": "payout.processed", "payload": {"payout": {"entity": {"status": "processed", "utr": "U", "notes": {"payoutId": pid}}}}}).encode(); h = {"X-Razorpay-Signature": hmac.new(b"rzpx_wh", b, hashlib.sha256).hexdigest()}
    else: b, h = cf_req(pid)
    r, worst = _loop_stall(lambda c: c.post(f"/webhooks/{prov}", content=b, headers=h), holder.rollback); holder.close()
    assert r.status_code == 200 and st(pid)[0] == "paid" and worst < FREE, worst

@pytest.mark.parametrize("mod,cfg", [(razorpayx, {"keyId": "k", "keySecret": "s", "accountNumber": "1"}), (cashfree_payouts, {"clientId": "a", "clientSecret": "s"})])
def test_only_the_money_step_can_be_unclear(monkeypatch, mod, cfg):
    class R:
        def __init__(self, c, j=None): self.status_code, self.j, self.text = c, j or {}, ""
        def json(self): return self.j
    def go(step, answer):
        resilience.reset()
        def post(url, **k):
            if not url.endswith(step): return R(200, {"id": "x"})
            if isinstance(answer, Exception): raise answer
            return answer
        monkeypatch.setattr(httpx, "post", post); mod.send(cfg, payout_id="p", amount=1, name="n", email=None, bank={"account": "1", "ifsc": "I"}, vpa=None, creator_id="c")
    money = "/payouts" if mod is razorpayx else "/transfers"
    for x in (httpx.ReadTimeout("t"), R(500), R(409), R(302)):
        with pytest.raises(ProviderError) as e: go(money, x)
        assert not isinstance(e.value, ProviderRefused), x
    for x in (httpx.ConnectError("c"), R(400), R(401)):
        with pytest.raises(ProviderRefused): go(money, x)
    if mod is razorpayx:
        for step in ("/contacts", "/fund_accounts"):
            for x in (httpx.ReadTimeout("t"), R(500), R(400), R(200, {"x": 1})):
                with pytest.raises(ProviderRefused): go(step, x)
    resilience.reset()


# ---------- the provider contradicts itself: its webhook while the call was out, and the call's own answer ----------
def failed(c, pid): return hook(c, pid, "payout.failed", "failed")
def test_the_answer_says_paid_and_the_webhook_had_said_failed(client, admin, riya, pid, monkeypatch):
    fake(monkeypatch, lambda k: failed(client, pid) and {"ref": "pout_1", "status": "paid"}); assert send(client, admin, pid).status_code == 200
    assert st(pid) == ("paid", "razorpayx", "paid") and book(pid) == (1, 0) and have(client, riya) == (90000, 10000) and audits("payout.alert", pid) == 1
def test_on_its_way_after_failed_holds_the_creator(client, admin, riya, pid, monkeypatch):
    fake(monkeypatch, lambda k: failed(client, pid) and {"ref": "pout_1", "status": "processing"}); assert send(client, admin, pid).status_code == 200
    with SessionLocal() as db: h = db.get(L.PayoutHold, "usr_riya"); assert h and pid in h.reason and L.held(db, "usr_riya")
    assert st(pid)[0] == "failed" and audits("payout.alert", pid) == 1 and have(client, riya)[0] == 0 and request_payout(client, riya).status_code in (403, 409)
    hook(client, pid); assert st(pid)[0] == "paid" and book(pid) == (1, 0)      # the provider's last word
@pytest.mark.parametrize("old", ["chargeback razorpay:d1", "risk:fl_1 velocity", "a person's"])
def test_a_hold_for_another_reason_doesnt_end_ours_with_it(client, admin, pid, monkeypatch, old):
    def f(k):
        failed(client, pid)
        with SessionLocal() as db: L.set_hold(db, "usr_riya", True, old, "@a"); db.commit()
        return {"ref": "pout_1", "status": "processing"}
    fake(monkeypatch, f); send(client, admin, pid)
    with SessionLocal() as db: h = db.get(L.PayoutHold, "usr_riya"); assert h.reason.startswith(f"payout {pid}:") and old in h.reason and h.by == "@a"
def test_the_answer_says_failed_and_the_webhook_had_said_paid(client, admin, riya, pid, monkeypatch):
    fake(monkeypatch, lambda k: hook(client, pid) and {"ref": "pout_1", "status": "failed"}); assert send(client, admin, pid).status_code == 200
    assert st(pid)[0] == "paid" and book(pid) == (1, 0) and have(client, riya) == (90000, 10000) and audits("payout.alert", pid) == 1
@pytest.mark.parametrize("was,then", [("paid", "failed"), ("failed", "failed")])
def test_nobody_but_the_provider_turns_a_finished_one(client, admin, pid, was, then):
    with SessionLocal() as db: p = db.get(M.Payout, pid); p.status = "processing"; db.commit()
    with SessionLocal() as db: P.settle(db, pid, was, "r", "provider:razorpayx"); db.commit()
    for by in ("provider:razorpayx", "sandbox", "@admin"):
        with SessionLocal() as db: P.settle(db, pid, then, "r", by); db.commit()
    assert st(pid)[0] == was
    for by in ("sandbox", "@admin"):
        with SessionLocal() as db: P.settle(db, pid, "paid", "r", by); db.commit()
    assert st(pid)[0] == was

@pytest.mark.parametrize("word", ["answer", "webhook"])
@pytest.mark.parametrize("second", ["asked for", "sent"])
def test_the_first_is_paid_after_all_when_a_second_was(client, admin, riya, pid, monkeypatch, word, second):
    """Failed, the money is the creator's again, they ask for everything, and then the first turns out paid: both are booked, the minus is seen, and nothing more goes out."""
    ids = []
    def rest():
        failed(client, pid); r = request_payout(client, riya, 1000); assert r.status_code == 200, r.text; ids.append(r.json()["id"])
        if second == "sent":
            approve(client, admin, ids[0])
            with SessionLocal() as db: p = db.get(M.Payout, ids[0]); p.status = "processing"; P.settle(db, ids[0], "paid", "UTR2", "provider:razorpayx"); db.commit()
    if word == "answer": fake(monkeypatch, lambda k: rest() or {"ref": "pout_1", "status": "paid"}); assert send(client, admin, pid).status_code == 200
    else: fake(monkeypatch, OK); assert send(client, admin, pid).status_code == 200; rest(); hook(client, pid)
    assert st(pid)[0] == "paid" and book(pid) == (1, 0) and book(ids[0]) == ((1, 0) if second == "sent" else (0, 0)) and audits("payout.alert", pid) == 2
    with SessionLocal() as db: x = L.balances(db, "usr_riya", release=False); assert x["available"] + x["held"] == -10000 and L.held(db, "usr_riya") and pid in db.get(L.PayoutHold, "usr_riya").reason
    assert request_payout(client, riya).status_code == 403
    if second == "asked for": approve(client, admin, ids[0]); n = fake(monkeypatch, OK); assert send(client, admin, ids[0]).status_code == 409 and n == []

# ---------- deciding ----------
@pytest.mark.parametrize("stored,asked", [("rejected", "approved"), ("approved", "rejected"), ("approved", "approved"), ("rejected", "rejected")])
def test_deciding_waits_for_the_row_and_sees_what_was_decided(client, admin, riya, stored, asked):
    """Somebody else has decided and not committed yet. The second one waits, finds it decided, and nothing is given back or approved a second time."""
    setup(client, admin); client.put("/me/kyc", json=KYC, headers=riya); client.post("/admin/kyc/usr_riya", json={"status": "verified"}, headers=admin)
    pid = request_payout(client, riya).json()["id"]; out = []; tok = client.post("/admin/approvals", headers=admin, json={"action": "payout", "payload": f"decide:{pid}:{asked}"}).json()["token"]
    with SessionLocal() as a:
        p = a.get(M.Payout, pid, with_for_update=True); p.status, p.reviewed_by = stored, "@other"
        if stored == "rejected": L.settle_payout(a, pid, "reversed")
        a.flush(); t = threading.Thread(target=lambda: out.append(client.post(f"/admin/payouts/{pid}/decide", headers=admin, json={"decision": asked, "approvalToken": tok}).status_code)); t.start()
        try: waited = blocked(t)
        finally: a.commit()
    t.join(10); assert waited and out == [409]
    with SessionLocal() as db:
        p = db.get(M.Payout, pid); e = db.query(L.LedgerEntry).filter_by(idem=f"payout:{pid}").one()
        assert (p.status, p.reviewed_by, e.status) == (stored, "@other", "reversed" if stored == "rejected" else "requested") and audits(f"payout.{asked}", pid) == 0

@pytest.mark.parametrize("was", ["pending_review", "rejected", "reversed", "cancelled", "a_new_word"])
@pytest.mark.parametrize("word", ["paid", "failed"])
@pytest.mark.parametrize("by", ["webhook:razorpayx", "provider:razorpayx", "sandbox"])
def test_nothing_settles_what_was_never_sent(client, pid, was, word, by):
    """Also when a transfer row is there: only approved, processing, paid and failed ones can be settled."""
    with SessionLocal() as db: db.get(M.Payout, pid).status = was; db.merge(P.PayoutTransfer(payout_id=pid, provider="razorpayx", status="processing", sent_by="@a")); db.commit()
    with SessionLocal() as db: n = db.query(M.Notice).filter_by(user_id="usr_riya").count(); e = db.query(L.LedgerEntry).filter_by(idem=f"payout:{pid}").one().status
    with SessionLocal() as db: P.settle(db, pid, word, "UTR", by, amount=10000); db.commit()
    assert st(pid) == (was, "razorpayx", "processing") and book(pid) == (0, 0)
    with SessionLocal() as db: assert db.query(M.Notice).filter_by(user_id="usr_riya").count() == n and db.query(L.LedgerEntry).filter_by(idem=f"payout:{pid}").one().status == e

def test_the_failed_event_of_a_refused_transfer_changes_nothing(client, admin, riya, pid, monkeypatch):
    """Refused, so it may be sent again; the refused one's late "failed" must not give the money back beside it."""
    fake(monkeypatch, boom(ProviderRefused("no"))); assert send(client, admin, pid).status_code == 502; before = have(client, riya)
    hook(client, pid, "payout.failed", "failed"); assert st(pid) == ("approved", "razorpayx", "refused") and have(client, riya) == before and book(pid) == (0, 0)
    with SessionLocal() as db: assert db.query(L.LedgerEntry).filter_by(idem=f"payout:{pid}").one().status == "requested"
    n = fake(monkeypatch, OK); assert send(client, admin, pid).status_code == 200 and n == [pid] and st(pid)[0] == "processing"
def test_the_paid_event_of_a_refused_transfer_is_booked(client, admin, riya, pid, monkeypatch):
    """The other word is never ignored: the money left after all, and it can't be sent again."""
    fake(monkeypatch, boom(ProviderRefused("no"))); send(client, admin, pid); hook(client, pid); n = fake(monkeypatch, OK)
    assert st(pid)[0] == "paid" and book(pid) == (1, 0) and have(client, riya) == (90000, 10000) and send(client, admin, pid).status_code == 409 and n == []

@pytest.mark.parametrize("kyc", ["pending", "rejected", "", "a_new_word", None])
@pytest.mark.parametrize("prov", ["razorpayx", "cashfreePayouts", "sandbox"])
def test_nothing_is_sent_without_verified_details(client, admin, pid, monkeypatch, kyc, prov):
    """They were verified when it was asked for; by the time it is sent they aren't, or are gone."""
    a, b = fake(monkeypatch, OK), fake(monkeypatch, OK, cashfree_payouts)
    with SessionLocal() as db:
        k = db.get(P.CreatorKyc, "usr_riya")
        if kyc is None: db.delete(k)
        else: k.status = kyc
        db.commit()
    r = send(client, admin, pid, prov); assert r.status_code == 409 and "KYC" in r.text and a == b == [] and st(pid) == ("approved", None, None)

@pytest.mark.parametrize("prov,mod", [("razorpayx", razorpayx), ("cashfreePayouts", cashfree_payouts)])
@pytest.mark.parametrize("rupees,paise", [(10, 1000), (100, 10000), (99.99, 9999), (1000, 100000), (19.99, 1999), (64.35, 6435)])
def test_what_is_sent_is_what_was_asked_for_in_paise(client, admin, riya, monkeypatch, prov, mod, rupees, paise):
    setup(client, admin); client.put("/me/kyc", json=KYC, headers=riya); client.post("/admin/kyc/usr_riya", json={"status": "verified"}, headers=admin)
    p = request_payout(client, riya, rupees); assert p.status_code == 200, p.text; pid = p.json()["id"]; approve(client, admin, pid); got = []
    monkeypatch.setattr(mod, "send", lambda cfg, **k: got.append(k) or OK(k)); assert send(client, admin, pid, prov).status_code == 200
    assert [(k["payout_id"], k["amount"], k["creator_id"], type(k["amount"])) for k in got] == [(pid, paise, "usr_riya", int)]
    with SessionLocal() as db: assert db.query(L.LedgerEntry).filter_by(idem=f"payout:{pid}").one().net == -paise

@pytest.mark.parametrize("what,after", [("paid", "paid"), ("failed", "failed"), ("reference", "processing"), ("transfer", "processing")])
def test_a_refusal_after_the_webhook_frees_nothing(client, admin, riya, pid, monkeypatch, what, after):
    """While the provider was called its webhook came, or a reference was written down; its late "refused" must not make the payout sendable again."""
    def f(k):
        if what == "paid": hook(client, pid)
        elif what == "failed": failed(client, pid)
        else:
            with SessionLocal() as db:
                t = db.get(P.PayoutTransfer, pid)
                if what == "reference": t.ref = "pout_9"
                else: t.status = "a_new_word"
                db.commit()
        raise ProviderRefused("no")
    n = fake(monkeypatch, f); r = send(client, admin, pid); assert r.status_code == 503 and st(pid)[0] == after and audits("payout.alert", pid) == 1 and audits("payout.refused", pid) == 1
    assert send(client, admin, pid).status_code == 409 and send(client, admin, pid, "cashfreePayouts").status_code == 409 and n == [pid] and book(pid) == (int(what == "paid"), 0)

def ref(pid):
    with SessionLocal() as db: return db.get(P.PayoutTransfer, pid).ref
@pytest.mark.parametrize("word", ["processing", "paid"])
def test_the_webhooks_reference_stays(client, admin, pid, monkeypatch, word):
    fake(monkeypatch, lambda k: hook(client, pid, utr="UTR_HOOK") and {"ref": "pout_late", "status": word}); assert send(client, admin, pid).status_code == 200 and ref(pid) == "UTR_HOOK" and st(pid)[0] == "paid"
def test_the_answers_reference_is_kept_when_there_is_none(client, admin, pid, monkeypatch): fake(monkeypatch, OK); send(client, admin, pid); assert ref(pid) == "pout_1"
@pytest.mark.parametrize("word", ["paid", "failed"])
def test_the_answer_itself_settles(client, admin, riya, pid, monkeypatch, word):
    fake(monkeypatch, lambda k: {"ref": "pout_1", "status": word}); assert send(client, admin, pid).status_code == 200 and st(pid)[0] == word and book(pid) == (int(word == "paid"), 0)
    assert have(client, riya) == ((90000, 10000) if word == "paid" else (100000, 0)) and audits("payout.alert", pid) == 0
@pytest.mark.parametrize("rupees,paid", [(100, True), (99.99, False), (100.01, False), (None, True)])
def test_cashfrees_amount_must_match(client, admin, pid, monkeypatch, rupees, paid):
    fake(monkeypatch, OK, cashfree_payouts); send(client, admin, pid, "cashfreePayouts"); ts = str(int(time.time())); t = {"transfer_id": pid, "status": "SUCCESS", **({"transfer_amount": rupees} if rupees is not None else {})}
    b = json.dumps({"type": "TRANSFER_SUCCESS", "data": {"transfer": t}}).encode(); h = {"x-webhook-timestamp": ts, "x-webhook-signature": base64.b64encode(hmac.new(b"cfp_wh", ts.encode() + b, hashlib.sha256).digest()).decode()}
    assert client.post("/webhooks/cashfree-payouts", content=b, headers=h).status_code == 200 and (st(pid)[0] == "paid") is paid and audits("payout.alert", pid) == int(not paid)
@pytest.mark.parametrize("was", ["pending_review", "rejected", "processing", "failed", "reversed", "a_new_word"])
@pytest.mark.parametrize("do,body", [("failed", {"reason": "guess work"}), ("paid", {"reference": "UTR123456"})])
def test_by_hand_only_what_may_be_settled_by_hand(client, admin, pid, was, do, body):
    with SessionLocal() as db: db.get(M.Payout, pid).status = was; db.merge(P.PayoutTransfer(payout_id=pid, provider="razorpayx", ref="pout_1", status="processing", sent_by="@a")); db.commit()
    with SessionLocal() as db: e = db.query(L.LedgerEntry).filter_by(idem=f"payout:{pid}").one().status
    r = client.post(f"/admin/payouts/{pid}/{do}", json=body, headers=admin); assert r.status_code == 409 and was in r.text and st(pid)[0] == was and book(pid) == (0, 0)
    with SessionLocal() as db: assert db.query(L.LedgerEntry).filter_by(idem=f"payout:{pid}").one().status == e
def test_marking_paid_waits_for_the_row(client, admin, pid):
    """A webhook is settling it as failed and hasn't committed: marking it paid waits, and finds it failed."""
    out = []
    with SessionLocal() as a:
        p = P.locked(a, pid); L.settle_payout(a, pid, "reversed"); p.status = "failed"; a.flush()
        t = threading.Thread(target=lambda: out.append(client.post(f"/admin/payouts/{pid}/paid", json={"reference": "UTR123456"}, headers=admin).status_code)); t.start()
        try: waited = blocked(t)
        finally: a.commit()
    t.join(10); assert waited and out == [409] and st(pid)[0] == "failed" and book(pid) == (0, 0)
def test_what_was_read_before_the_lock_is_read_again(client, pid):
    with SessionLocal() as b:
        had = b.get(M.Payout, pid); assert had.status == "approved"      # kept, else the session forgets it
        with SessionLocal() as a: a.get(M.Payout, pid).status = "paid"; a.commit()
        assert P.locked(b, pid).status == "paid"; b.rollback()

# ---------- what the providers are sent and what their words mean (no database) ----------
class An:
    def __init__(self, j, c=200): self.j, self.status_code, self.text = j, c, ""
    def json(self): return self.j
RX, CFP = {"keyId": "k", "keySecret": "s", "accountNumber": "1"}, {"clientId": "a", "clientSecret": "s"}
def give(monkeypatch, mod, cfg, answer, **over):
    sent = []; resilience.reset()
    def post(url, **k): sent.append((url, k)); return answer(url)
    monkeypatch.setattr(httpx, "post", post)
    try: return mod.send(cfg, **{**dict(payout_id="po_1", amount=6435, name="n", email=None, bank={"account": "1", "ifsc": "I"}, vpa=None, creator_id="c"), **over}), sent
    except ProviderError as e: return e, sent
@pytest.mark.parametrize("word,means", [("processed", "paid"), ("failed", "failed"), ("reversed", "failed"), ("rejected", "failed"), ("cancelled", "failed"), ("queued", "processing"), ("pending", "processing"), ("processing", "processing"), ("a_new_word", "processing"), ("", "processing"), (None, "processing")])
def test_razorpayxs_words(monkeypatch, word, means):
    r, sent = give(monkeypatch, razorpayx, RX, lambda u: An({"id": "x", "status": word})); url, k = sent[-1]
    assert r == {"ref": "x", "status": means} and url.endswith("/payouts") and k["json"]["amount"] == 6435 and k["json"]["currency"] == "INR" and k["headers"]["X-Payout-Idempotency"] == "po_1" and len([u for u, _ in sent if u.endswith("/payouts")]) == 1; resilience.reset()
@pytest.mark.parametrize("step", ["/contacts", "/fund_accounts"])
@pytest.mark.parametrize("j", [{}, {"id": ""}, {"id": None}])
def test_without_an_id_no_money_step(monkeypatch, step, j):
    r, sent = give(monkeypatch, razorpayx, RX, lambda u: An(j if u.endswith(step) else {"id": "x", "status": "processed"})); assert isinstance(r, ProviderRefused) and not [u for u, _ in sent if u.endswith("/payouts")]; resilience.reset()
@pytest.mark.parametrize("word,means", [("SUCCESS", "paid"), ("COMPLETED", "paid"), ("FAILED", "failed"), ("REVERSED", "failed"), ("REJECTED", "failed"), ("PENDING", "processing"), ("RECEIVED", "processing"), ("A_NEW_WORD", "processing"), ("", "processing"), (None, "processing")])
def test_cashfrees_words(monkeypatch, word, means):
    r, sent = give(monkeypatch, cashfree_payouts, CFP, lambda u: An({"cf_transfer_id": "x", "status": word})); url, k = sent[-1]; assert r == {"ref": "x", "status": means} and len(sent) == 1 and k["json"]["transfer_id"] == "po_1" and k["json"]["transfer_amount"] == 64.35; resilience.reset()
    ev = cashfree_payouts.payout_event({"type": "TRANSFER_X", "data": {"transfer": {"transfer_id": "po_1", "status": word or "PENDING", "transfer_amount": 64.35}}}); assert (ev["status"], ev["amount"]) == (means, 6435) if means != "processing" else ev is None

def test_the_stop_is_read_from_the_database(client):
    """This session had read it as off; meanwhile somebody threw it. The question is asked of the database, not of what this session remembers."""
    from app import v2common as V
    from app.pay_orders import PayError
    with SessionLocal() as db: db.merge(M.KV(ns="kill", key="payouts", value={"on": False})); db.commit()
    with SessionLocal() as b:
        had = b.get(M.KV, ("kill", "payouts")); assert had.value == {"on": False}; V.payouts_stopped(b)
        with SessionLocal() as a: a.get(M.KV, ("kill", "payouts")).value = {"on": True}; a.commit()
        with pytest.raises(PayError): V.payouts_stopped(b)
        assert V.kill_on(b, "payouts") is True; b.rollback()
