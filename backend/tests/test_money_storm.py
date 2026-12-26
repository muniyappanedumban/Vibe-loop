"""A mixed-up day at the payment company (26 Dec). Events come twice, late, in the wrong order, forged, or for a payment that was too small; an answer never arrives
although the money moved; parts go back, some of them fail; and a bank takes money back from the same payment that is being refunded. The payment company's own books
(Bank, below) are the truth. At the end of the day ours must say the same: every payment, every refund, the journal, the person's own page, to the paisa."""
import hashlib, hmac, json, random, time
import httpx
import pytest
from sqlalchemy import func, or_, select
from app import journal as J, models as M, models_recon as R, pay_words as W
from app.db import SessionLocal
from app.money_pauses import KINDS
from app.providers import razorpay

OURS = {"tip", "gift", "membership", "product", "coaching", "booking"}      # a creator gets a share
AMOUNTS = [100, 999, 4_900, 10_001, 33_333, 99_999, 250_003]


class Answer:
    def __init__(self, code, body=None): self.status_code, self._b, self.text = code, body or {}, ""
    def json(self): return json.loads(json.dumps(self._b))

class Bank:
    """What the payment company knows, at the addresses the server asks. deaf: how often nobody answers. A refund that is asked for is made even when the answer is lost."""
    def __init__(self, rnd): self.rnd, self.deaf, self.links, self.refunds, self.taken, self.n = rnd, 0.0, {}, {}, {}, 0
    def quiet(self):
        if self.rnd.random() < self.deaf: raise httpx.ReadTimeout("nobody answers")
    def open(self, ref, oid, amount): self.links[ref] = {"id": ref, "reference_id": oid, "amount": amount, "amount_paid": 0, "status": "created", "currency": "INR", "short_url": "https://x", "payments": []}
    def pay(self, ref, amount):
        x = self.links[ref]; x.update(amount_paid=amount, status="paid" if amount == x["amount"] else "partially_paid", payments=[{"payment_id": "pay_" + ref, "status": "captured", "amount": amount}])
    def get(self, url, params=None, **k):
        self.quiet(); t = url.split("/v1/")[1].split("/")
        if t[0] == "payment_links" and len(t) == 2: return Answer(200, self.links[t[1]])
        if t[0] == "payment_links": return Answer(200, {"payment_links": [x for x in self.links.values() if x["reference_id"] == (params or {}).get("reference_id")]})
        if t[0] == "payments": return Answer(200, {"items": [x for x in self.refunds.values() if x["payment_id"] == t[1]]})
        return Answer(200, self.refunds[t[1]]) if t[0] == "refunds" else Answer(404)
    def post(self, url, json=None, **k):
        self.n += 1; x = {"id": f"rfnd_{self.n}", "payment_id": url.split("/payments/")[1].split("/")[0], "amount": json["amount"], "status": "pending", "notes": json["notes"]}
        left = self.left(x["payment_id"].removeprefix("pay_")); assert json["amount"] <= left, "more was asked back than was paid"
        self.refunds[x["id"]] = x; self.quiet(); return Answer(200, x)
    def back(self, ref, *states): return sum(x["amount"] for x in self.refunds.values() if x["payment_id"] == "pay_" + ref and x["status"] in states)
    def left(self, ref): return self.links[ref]["amount_paid"] - self.back(ref, "pending", "processed") - self.taken.get(ref, 0)


def clearing(db, *of): return int(db.scalar(select(func.coalesce(func.sum(J.JournalLine.amount), 0)).join(J.JournalEntry, J.JournalEntry.id == J.JournalLine.entry_id).where(J.JournalLine.account == "gateway_clearing", *of)) or 0)
def about(db, oid, *more):
    """The entries of the journal about one payment: its sale, its refunds, what a bank took."""
    E = J.JournalEntry; rids = list(db.scalars(select(R.Refund.id).where(R.Refund.order_id == oid)))
    return or_(E.ref == oid, *(E.idem.contains(x, autoescape=True) for x in (oid, *rids, *more)))


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_the_books_agree_to_the_paisa_after_a_mixed_up_day(client, admin, monkeypatch, seed):
    from app import resilience
    resilience.reset(); rnd = random.Random(seed); bank = Bank(rnd); monkeypatch.setattr(razorpay.httpx, "get", bank.get); monkeypatch.setattr(razorpay.httpx, "post", bank.post)
    client.put("/admin/approvals/settings", headers=admin, json={"enabled": False})
    assert client.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_test_x", "keySecret": "s", "webhookSecret": "whsec_r"}}, headers=admin).status_code == 200
    assert client.put("/admin/money/settings", json={"money": True, "platformFees": True}, headers=admin).status_code == 200
    made = [0]
    def event(what, **parts): made[0] += 1; return {"id": f"evt_{seed}_{made[0]}", "event": what, "created_at": int(time.time()) - rnd.choice([1, 60, 3_600, 5 * 3_600]), "payload": {k: {"entity": v} for k, v in parts.items()}}
    def knock(ev, secret=b"whsec_r"): raw = json.dumps(ev).encode(); return client.post("/webhooks/razorpay", content=raw, headers={"X-Razorpay-Signature": hmac.new(secret, raw, hashlib.sha256).hexdigest()})
    def deliver(events):
        """As a payment company does it: in any order, some twice or three times, and once more when it was asked to try again."""
        todo = [e for e in events for _ in range(rnd.choice([1, 1, 2, 3]))]; rnd.shuffle(todo); tries = 0
        while todo:
            e = todo.pop(); tries += 1
            if tries > 300: bank.deaf = 0.0
            if rnd.random() < .2: assert knock(e, b"somebody_else").status_code == 401      # forged: refused, and nothing is remembered about it
            r = knock(e); assert r.status_code in (200, 503), r.text
            if r.status_code == 503: todo.insert(0, e)

    with SessionLocal() as db: before, issues = clearing(db), len(J.integrity_issues(db))
    fate, now = {}, M.now_ms()
    for i, kind in enumerate(sorted(KINDS)):
        oid, ref, amount = f"ord_st{seed}_{i:02d}", f"plink_st{seed}_{i:02d}", rnd.choice(AMOUNTS); bank.open(ref, oid, amount); fate[ref] = rnd.choices(["paid", "short", "nobody", "closed"], [9, 1, 1, 1])[0]
        with SessionLocal() as db:
            db.merge(M.Order(id=oid, user_id="usr_riya", kind=kind, ref_id=f"st{seed}_{i:02d}", creator_id="u2" if kind in OURS else None, amount=amount, currency="INR", status="created", provider="razorpay", provider_ref=ref, pay_url="https://x",
                             test_mode=True, at=now, note="")); db.commit()
    oid = lambda ref: bank.links[ref]["reference_id"]
    for ref, f in fate.items():
        if f == "closed": r = client.post(f"/admin/money/orders/{oid(ref)}/void", headers=admin, json={"why": "asked twice"}); assert r.status_code == 200, r.text
        if f in ("paid", "closed"): bank.pay(ref, bank.links[ref]["amount"])
        if f == "short": bank.pay(ref, bank.links[ref]["amount"] - 1)
    bank.deaf = .25; deliver([event("payment_link.paid", payment_link={"reference_id": oid(ref)}) for ref in fate for _ in range(rnd.choice([1, 2]))]); bank.deaf = 0.0
    with SessionLocal() as db:
        got = {ref: db.get(M.Order, oid(ref)).status for ref in fate}
    assert all(got[r] in {"paid": ("paid",), "closed": ("voided",)}.get(f, ("created", "unknown")) for r, f in fate.items()), [(f, got[r]) for r, f in fate.items()]
    paid = [r for r in fate if fate[r] == "paid"]

    def give_back(ref, amount):
        r = client.post("/admin/money/refunds", headers=admin, json={"orderId": oid(ref), "amount": amount, "reason": "the storm"}); assert r.status_code == 200, r.text
        for _ in range(6):      # staff press again as long as the answer is a clear no
            s = client.post(f"/admin/money/refunds/{r.json()['id']}/send", headers=admin)
            with SessionLocal() as db: state = db.get(R.Refund, r.json()["id"]).status
            if state != "requested": return
            assert s.status_code >= 400, s.text
        bank.deaf = 0.0; assert client.post(f"/admin/money/refunds/{r.json()['id']}/send", headers=admin).status_code == 200
    def answers(share_lost):
        """The payment company finishes what is on its way; some of its events get lost."""
        out = []
        for x in [x for x in bank.refunds.values() if x["status"] == "pending"]:
            x["status"] = rnd.choices(["processed", "failed"], [6, 1])[0]
            if rnd.random() >= share_lost: out.append(event("refund.processed" if x["status"] == "processed" else "refund.failed", refund={"id": x["id"], "notes": x["notes"], "amount": x["amount"]}))
        return out

    bank.deaf = .3
    for ref in paid:
        for _ in range(rnd.choice([0, 1, 1, 2])):
            if (left := bank.left(ref)) > 0: give_back(ref, left if rnd.random() < .3 else rnd.randint(1, left)); bank.deaf = .3
    deliver(answers(.15)); bank.deaf = 0.0; assert client.post("/admin/money/refunds/sync", headers=admin).status_code == 200      # the lost ones are asked about

    bank.deaf = .3; events, disputes = [], {}
    for k, ref in enumerate(paid):      # a bank takes money back, now and then while a part is still on its way to the payer
        if bank.left(ref) > 1 and rnd.random() < .35: give_back(ref, rnd.randint(1, bank.left(ref) - 1)); bank.deaf = .3
        if (left := bank.left(ref)) > 0 and rnd.random() < .5:
            amount, lost = (left if rnd.random() < .6 else rnd.randint(1, left)), rnd.random() < .7; d = {"id": f"disp_{seed}_{k:02d}", "amount": amount}; notes = {"notes": {"orderId": oid(ref)}}; disputes[ref] = d["id"]
            events += [event("payment.dispute.created", dispute=d, payment=notes), event(f"payment.dispute.{'lost' if lost else 'won'}", dispute=d, payment=notes)]
            if lost: bank.taken[ref] = amount
    deliver(events + answers(.15)); bank.deaf = 0.0; assert client.post("/admin/money/refunds/sync", headers=admin).status_code == 200

    with SessionLocal() as db:
        wrong = []
        for ref in fate:
            o = db.get(M.Order, oid(ref)); truth = bank.links[ref]["amount_paid"] - bank.back(ref, "processed") - bank.taken.get(ref, 0) if ref in paid else 0
            back = int(db.scalar(select(func.coalesce(func.sum(R.Refund.amount), 0)).where(R.Refund.order_id == o.id, R.Refund.status == "processed")) or 0)
            ours, phase = clearing(db, about(db, o.id, *([disputes[ref]] if ref in disputes else []))), W.of(db, o)["phase"]
            want = ("taken_back",) if ref in bank.taken else ("back",) if ref in paid and not truth else ("part_back",) if ref in paid and truth < o.amount else ("paid",) if ref in paid else ("cancelled", "late", "unsure") if fate[ref] == "closed" else ("unpaid", "checking", "unsure")
            if ours != truth or phase not in want or back != bank.back(ref, "processed"): wrong.append((o.kind, o.id, "bank", truth, "ours", ours, o.status, phase, "went back", bank.back(ref, "processed"), back, "taken", bank.taken.get(ref)))
        assert not wrong, wrong
        assert clearing(db) - before == sum(bank.links[r]["amount_paid"] - bank.back(r, "processed") - bank.taken.get(r, 0) for r in paid)
        assert len(J.integrity_issues(db)) == issues and J.trial_balance(db, include_test=True)["balanced"]
        assert not db.scalar(select(func.count()).select_from(R.Refund).where(R.Refund.order_id.like(f"ord_st{seed}_%"), R.Refund.status.in_(("requested", "processing"))))
    bad = [x for x in client.post("/admin/money/reconcile", headers=admin).json()["issues"] if x.get("severity") == "error" and f"ord_st{seed}_" in json.dumps(x)]; assert not bad, bad










    def send(rid):
            s = client.post(f"/admin/money/refunds/{rid}/send", headers=admin)
            with SessionLocal() as db: state = db.get(R.Refund, rid).status
        bank.deaf = 0.0; assert client.post(f"/admin/money/refunds/{rid}/send", headers=admin).status_code == 200
    def left_of(ref):
        """What the Refunds page says can still go back. A refund that got no answer counts as gone on both sides, so it is never offered twice."""
        page = client.get(f"/admin/money/orders/{oid(ref)}/back", headers=admin).json(); assert page["left"] == bank.left(ref), (page, bank.left(ref)); return page["left"]
        r = client.post("/admin/money/refunds", headers=admin, json={"orderId": oid(ref), "amount": amount, "reason": "the storm"}); assert r.status_code == 200, (ref, amount, r.text); send(r.json()["id"])

    with SessionLocal() as db: own = list(db.scalars(select(R.Refund.id).where(R.Refund.order_id.like(f"ord_st{seed}_%"), R.Refund.status == "requested").order_by(R.Refund.order_id, R.Refund.id)))
    for rid in own: send(rid); bank.deaf = .3      # what was paid for is not there: the server asked for this money back by itself
            if (left := left_of(ref)) > 0: give_back(ref, left if rnd.random() < .3 else rnd.randint(1, left)); bank.deaf = .3

        if left_of(ref) > 1 and rnd.random() < .35: give_back(ref, rnd.randint(1, bank.left(ref) - 1)); bank.deaf = .3
        if (left := left_of(ref)) > 0 and rnd.random() < .5:

