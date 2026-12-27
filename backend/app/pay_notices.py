"""Notices about a payment (PAYMENTS_GAPS_16DEC §34). Both switches are OFF.
  payNotDone   a payment that was started and didn't go through: one in-app line, never for test or demo orders
  payMail      "paid", "didn't go through" and "refund sent" also by e-mail, through the mail service in Admin, Plugs (smtp). Nothing goes by SMS.
The e-mail waits in kv "paymail" and is sent by the payments job, so a slow mail server never holds up a payment. Three tries, then it is dropped.
With invoicePdf also ON, the "paid" e-mail carries the person's own receipt or tax invoice as a PDF. An unfinished ad top-up says so and opens Business."""
import logging, time
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M

NS = "paymail"; STAT = "paymailstat"; TRIES = 3; log = logging.getLogger("vibeloop.paymail")
WORDS = {"paid": ("Payment received", "We received your payment of {a}. You can see it and its receipt in the LoopVib app, under Payments."),
         "over": ("Your payment didn't go through", "Your payment of {a} was not completed, so nothing was bought. If your bank shows it as taken, tell us from Help in the LoopVib app."),
         "refund": ("Your refund was sent", "We sent {a} back to you. Banks usually show it after a few working days. You can see it in the LoopVib app, under Payments.")}

def _on(db: Session, k: str) -> bool:
    from .realtime import feature
    return feature(db, None, k) is True

def money(n: int) -> str: return f"₹{n / 100:,.2f}"

def tell(db: Session, o: M.Order, what: str, amount: int | None = None, key: str | None = None) -> None:
    """Saved with the payment's own change. The order is locked by the caller, so each is said once. what: paid, over, refund; wait (the money is being checked) and asked (a refund was asked for) go to Hush only."""
    if not (o.note or "").startswith("demo"):
        from .transactions import say; say(db, o, what, key)      # the line in Hush (billHush OFF)
    if o.test_mode or (o.note or "").startswith("demo"): return
    if what == "over" and _on(db, "payNotDone"):
        db.add(M.Notice(user_id=o.user_id, kind="payment", **({"title": "Your ad wallet top-up didn't go through", "body": "Nothing was added. You can try again from Billing in Ads Manager.", "route": "Business"} if o.kind == "ad_topup" else {"title": WORDS["over"][0], "body": "Nothing was bought. Open it to see why and to try again.", "route": "PaymentResult", "params": {"orderId": o.id}})))
    if what in WORDS and _on(db, "payMail"): db.merge(M.KV(ns=NS, key=(key or f"{o.id}:{what}")[:80], value={"user": o.user_id, "what": what, "amount": amount or o.amount, "currency": o.currency, "order": o.id, "kind": o.kind, "tries": 0, "at": M.now_ms()}))

def mail_later(db: Session, u: M.User, title: str, body: str, what: str = "account") -> None:
    """An account notice (account_notices.told) also by e-mail: only to an address that was proved."""
    from .signup_proof import says_proved
    if u.email and says_proved(db, u): db.merge(M.KV(ns=NS, key="acc_" + M.nid("m"), value={"user": u.id, "what": what, "title": title, "body": body, "tries": 0, "at": M.now_ms()}))

def _pdf(db: Session, v: dict, u: M.User) -> tuple[str, bytes] | None:
    """The receipt itself. A PDF that can't be made never holds up the e-mail: it goes without."""
    o = db.get(M.Order, v.get("order") or "") if v["what"] == "paid" and _on(db, "invoicePdf") else None
    if not o or o.user_id != u.id or o.status != "paid": return None
    from .routes_my_orders import _doc, receipt_pdf
    try: return f"LoopVib-{o.id}.pdf", receipt_pdf(db, _doc(db, o, True), u)
    except Exception as e: log.warning("receipt PDF not attached: %s", type(e).__name__); return None  # noqa: BLE001, E701, E702

def _count(db: Session, what: str) -> None:
    """How many e-mails left and how many were given up, day by day. Numbers only, never who."""
    from .kvutil import kv_lock
    r = kv_lock(db, STAT, time.strftime("%Y-%m-%d", time.gmtime())); r.value = {**(r.value or {}), what: int((r.value or {}).get(what) or 0) + 1}

def mailed(db: Session, days: int = 7) -> dict:
    rows = [r.value or {} for r in db.scalars(select(M.KV).where(M.KV.ns == STAT, M.KV.key > time.strftime("%Y-%m-%d", time.gmtime(time.time() - days * 86400))))]
    return {"sent": sum(v.get("sent") or 0 for v in rows), "lost": sum(v.get("lost") or 0 for v in rows), "waiting": db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == NS)) or 0, "days": days}

def send_due(db: Session, limit: int = 20, post=None) -> int:
    from .providers import smtp
    from .v2common import real_email
    pay, more = _on(db, "payMail"), {"account": _on(db, "accountNotices"), "booking": _on(db, "bookingNotices")}
    if not (pay or any(more.values())) or not (cfg := smtp.config(db)): return 0
    post = post or smtp.send_note; n = 0
    for key in db.scalars(select(M.KV.key).where(M.KV.ns == NS).order_by(M.KV.key).limit(limit)).all():
        r = db.get(M.KV, (NS, key), with_for_update={"skip_locked": True}, populate_existing=True)
        if not r: db.rollback(); continue
        v = dict(r.value); u = db.get(M.User, v["user"]); to = real_email(u.email) if u else ""
        own = v["what"] in more
        if not (more[v["what"]] if own else pay): db.rollback(); continue
        if not to or v["tries"] >= TRIES or M.now_ms() - v["at"] > 2 * 86_400_000: db.delete(r); _count(db, "lost"); db.commit(); continue
        r.value = {**v, "tries": v["tries"] + 1}; db.commit()      # counted before it is sent: a crash never sends one mail again and again
        title, body = (v["title"], v["body"]) if own else WORDS[v["what"]]
        if v["what"] == "over" and v.get("kind") == "ad_topup": title, body = "Your ad wallet top-up didn't go through", "Your ad wallet top-up of {a} was not completed, so nothing was added. If your bank shows it as taken, tell us from Help in the LoopVib app."
        pdf = _pdf(db, v, u); db.commit()      # nothing is held while the mail server is asked
        got = post(cfg, **({"pdf": pdf} if pdf else {}), to=to, subject=f"LoopVib: {title}", body=(body if own else body.format(a=money(v["amount"]))) + "\n\nLoopVib")
        if got.get("ok"):
            if (r := db.get(M.KV, (NS, key), populate_existing=True)): db.delete(r)
            _count(db, "sent")
            db.commit(); n += 1
        else: log.warning("payment mail not sent: %s", got.get("message"))
    db.rollback(); return n
