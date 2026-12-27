"""What became of a payment, in one set of words (26 Dec: every "not paid yet", "waiting for the bank" and "failed").
GET /me/orders gives each order its `phase`; the payment page, the list of payments, "Why?", payment help, the hosted pages and the Ads Manager website all read it from here,
so no two places tell a person different things about one payment. Read-only. "paid" is said only of an order the server marked paid; an order with a status nobody wrote
a line for is "unsure", never a success. The app has the same words, by phase, in mobile/src/lib/paySay.ts; tests/test_pay_words.py holds the two together."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M

DAYS = "A bank can take 5 to 7 working days to show it."
# phase: (title, the same in a list, what it means for the person, what to do now)
WORDS: dict[str, tuple[str, str, str, list[str]]] = {
    "unpaid": ("Not paid yet", "Not paid yet", "We have received no money for this yet. If you have just paid, give the bank a minute and tap Check again. If you closed the payment page, open it again. One payment can't be taken twice.",
               ["Open the payment page and finish it", "If you have just paid, wait a minute and tap Check again"]),
    "checking": ("Waiting for the bank", "Waiting for the bank", "We don't know yet whether your payment went through, and we keep asking. Don't pay again now. This page changes by itself when the answer comes.",
                 ["Wait a few minutes", "Don't pay again yet"]),
    "utr": ("We are checking your UTR", "Checking your UTR", "Our team looks for this UTR in the bank statement. What you paid for opens by itself when the money is found. Don't pay again. You can close this page.",
            ["Wait for our team", "Don't pay again"]),
    "utr_refused": ("We couldn't find this payment", "UTR not found", "No money came to our bank account with the UTR you sent. Look at the 12 digits in your UPI app and send them again. If your account shows the money as taken, write to us with the number {id}.",
                    ["Find this payment in your UPI app", "Send its 12-digit UTR again"]),
    "late": ("The time to pay is over", "Time is over", "This payment page has closed. If you didn't pay, you can start again. If you did pay, tap Check again. If this page still says the same after that, write to us with the number {id}: our team finds the payment or sends the money back.",
             ["If you didn't pay, start again", "If you paid, tap Check again", "If nothing changes, write to us with the number {id}"]),
    "unsure": ("We couldn't confirm this payment", "Not confirmed", "We asked and got no clear answer. If money left your account, write to us with the number {id}: our team checks it, and then completes the order or sends the money back.",
               ["Look in your bank app whether the money was taken", "If it was, write to us with the number {id}"]),
    "paid": ("Payment successful", "Paid", "We have received your money.", []),
    "part_back": ("Paid, and part of it given back", "Paid, part given back", "{back} of your {amount} was given back to you. " + DAYS, []),
    "back": ("Money given back", "Money given back", "{amount} was given back to you. " + DAYS, []),
    "failed": ("Payment failed", "Failed", "This payment did not go through and we received no money for it. If your account shows the money as taken, your bank normally puts it back by itself in 5 to 7 working days. If it doesn't, write to us with the number {id}.",
               ["Check your balance and your daily UPI limit", "Try another UPI app or card", "Try again in a few minutes"]),
    "expired": ("The time to pay is over", "Time is over", "Nobody paid before the payment page closed, so nothing was bought. You can start again. If money did leave your account, write to us with the number {id}.",
                ["Start the payment again", "Finish it while the page is open"]),
    "cancelled": ("Payment cancelled", "Cancelled", "This payment was stopped and can't be paid any more. If money left your account for it, write to us with the number {id} and we send it back.",
                  ["Start again when you are ready"]),
    "owed": ("Cancelled, your money goes back", "Cancelled, money goes back", "This payment was cancelled, but your money reached us. All of what reached us goes back to you, and you do not need to do anything for it. A bank can take 5 to 7 working days to show it.",
             ["Start again when you are ready"]),
    "taken_back": ("Your bank took this payment back", "Taken back by the bank", "The money is no longer with us, because the bank was asked to take it back. What it paid for can be closed. If that is a mistake, write to us with the number {id}.",
                   ["If that is a mistake, write to us with the number {id}"]),
}
# An order paid with service credits: no bank is in it, and what is given back is credits again (service_credits.paid_back).
CREDITS = {"paid": "Paid with your service credits.", "part_back": "{back} of your {amount} was given back to you as service credits.", "back": "{amount} was given back to you as service credits."}
# Paid to our own UPI ID: there was no page of a payment company, and a UTR is still taken when the time is over.
OWN = {"expired": "Nobody told us of a payment in time, so nothing was bought. You can start again. If you did pay, send us the 12-digit UTR from your UPI app on this page: our team looks for the money. Don't pay twice."}
OVER = {"refunded": "back", "partially_refunded": "part_back", "disputed": "paid", "failed": "failed", "expired": "expired", "voided": "cancelled", "cancelled": "cancelled", "chargeback": "taken_back"}
STARTS_AGAIN = ("failed", "expired", "cancelled", "owed", "late")      # nothing is open and nothing was bought


def rs(p: int) -> str:
    from .raji_bills import rs as f
    return f(p)

def given(db: Session, ids: list[str]) -> dict[str, tuple[int, int]]:
    """What was given back of each payment, and what is on its way."""
    from .models_recon import Refund as R
    out: dict[str, tuple[int, int]] = {}
    for oid, st, n in db.execute(select(R.order_id, R.status, func.sum(R.amount)).where(R.order_id.in_(ids or [""]), R.status.in_(("requested", "processing", "processed"))).group_by(R.order_id, R.status)):
        d, c = out.get(oid, (0, 0)); out[oid] = (d + int(n), c) if st == "processed" else (d, c + int(n))
    return out

def open_until(db: Session, o: M.Order) -> int:
    """When the payment page of this order closes (staff can set it for each kind), at the latest when a waiting payment counts as old."""
    from .money_limits import link_ttl_ms, pending_ttl_ms
    return o.at + (pending_ttl_ms(db) if (o.provider_ref or "").startswith("sbx_") else min(link_ttl_ms(db, o.kind), pending_ttl_ms(db)))

def phase(db: Session, o: M.Order, back: int = 0) -> str:
    """back: paise given back already (given)."""
    if o.status == "paid": return "part_back" if back else "paid"
    if o.status == "voided":      # owed: the money came all the same, and we give it back (routes_money.owe_back)
        from .routes_money import AFTER
        return "owed" if db.get(M.KV, (AFTER, o.id)) else OVER[o.status]
    from .money_limits import pending_ttl_ms
    from .pay_direct import NS, PROVIDER
    if o.status == "expired" and o.provider == PROVIDER and (r := db.get(M.KV, (NS, o.id))) and (r.value or {}).get("state") == "waiting": return "utr"      # reported after the time was over: our team looks
    if o.status in OVER: return OVER[o.status]
    if o.status == "created" and o.provider == "parts": return "unpaid"      # goes on for weeks: its parts have their own days (pay_parts.py)
    age, old = M.now_ms() - o.at, pending_ttl_ms(db)
    if o.status == "created" and o.provider == PROVIDER:      # our own UPI ID: no page that closes and nobody to ask but our team
        r = db.get(M.KV, (NS, o.id)); return {"waiting": "utr", "refused": "utr_refused"}.get(((r.value if r else None) or {}).get("state"), "unpaid")
    if o.status == "created":      # a real page that has closed is "expired" only once the gateway says so (pay_orders.sweep): until then it might have been paid, and the person may start again
        return "unpaid" if M.now_ms() <= open_until(db, o) else "expired" if (o.provider_ref or "").startswith("sbx_") else "late"
    return "checking" if o.status in ("creating", "unknown") and age < 2 * old else "unsure"

def told(o: M.Order, ph: str, back: int = 0) -> dict:
    t, short, say, steps = WORDS[ph]; say = (CREDITS if o.provider == "credits" else OWN if o.provider == "upi_direct" else {}).get(ph, say); f = lambda s: s.replace("{id}", o.id).replace("{amount}", rs(o.amount)).replace("{back}", rs(back))      # noqa: E731
    return {"phase": ph, "title": t, "short": short, "say": f(say), "steps": [f(x) for x in steps]}

def of(db: Session, o: M.Order, back: dict | None = None) -> dict:
    """back: `given` of a whole list, asked once."""
    b = (given(db, [o.id]) if back is None else back).get(o.id, (0, 0))[0] if o.status == "paid" else 0
    return {**told(o, phase(db, o, b), b), "back": b}
