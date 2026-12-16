"""Notices about a payment (PAYMENTS_GAPS_16DEC §34). Both switches are OFF.
  payNotDone   a payment that was started and didn't go through: one in-app line, never for test or demo orders
  payMail      "paid", "didn't go through" and "refund sent" also by e-mail, through the mail service in Admin, Plugs (smtp). Nothing goes by SMS.
The e-mail waits in kv "paymail" and is sent by the payments job, so a slow mail server never holds up a payment. Three tries, then it is dropped."""
import logging
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M

NS = "paymail"; TRIES = 3; log = logging.getLogger("vibeloop.paymail")
WORDS = {"paid": ("Payment received", "We received your payment of {a}. You can see it and its receipt in the LoopVib app, under Payments."),
         "over": ("Your payment didn't go through", "Your payment of {a} was not completed, so nothing was bought. If your bank shows it as taken, tell us from Help in the LoopVib app."),
         "refund": ("Your refund was sent", "We sent {a} back to you. Banks usually show it after a few working days. You can see it in the LoopVib app, under Payments.")}

def _on(db: Session, k: str) -> bool:
    from .realtime import feature
    return feature(db, None, k) is True

def money(n: int) -> str: return f"₹{n / 100:,.2f}"

def tell(db: Session, o: M.Order, what: str, amount: int | None = None, key: str | None = None) -> None:
    """Saved with the payment's own change. The order is locked by the caller, so each is said once."""
    if o.test_mode or (o.note or "").startswith("demo"): return
    if what == "over" and _on(db, "payNotDone"):
        db.add(M.Notice(user_id=o.user_id, kind="payment", title=WORDS["over"][0], body="Nothing was bought. You can try again from Payments.", route="Payments"))
    if _on(db, "payMail"): db.merge(M.KV(ns=NS, key=(key or f"{o.id}:{what}")[:80], value={"user": o.user_id, "what": what, "amount": amount or o.amount, "currency": o.currency, "tries": 0, "at": M.now_ms()}))

def send_due(db: Session, limit: int = 20, post=None) -> int:
    from .providers import smtp
    from .v2common import real_email
    if not _on(db, "payMail") or not (cfg := smtp.config(db)): return 0
    post = post or smtp.send_note; n = 0
    for key in db.scalars(select(M.KV.key).where(M.KV.ns == NS).order_by(M.KV.key).limit(limit)).all():
        r = db.get(M.KV, (NS, key), with_for_update={"skip_locked": True}, populate_existing=True)
        if not r: db.rollback(); continue
        v = dict(r.value); u = db.get(M.User, v["user"]); to = real_email(u.email) if u else ""
        if not to or v["tries"] >= TRIES or M.now_ms() - v["at"] > 2 * 86_400_000: db.delete(r); db.commit(); continue
        r.value = {**v, "tries": v["tries"] + 1}; db.commit()      # counted before it is sent: a crash never sends one mail again and again
        title, body = WORDS[v["what"]]
        got = post(cfg, to=to, subject=f"LoopVib: {title}", body=body.format(a=money(v["amount"])) + "\n\nLoopVib")
        if got.get("ok"):
            if (r := db.get(M.KV, (NS, key), populate_existing=True)): db.delete(r)
            db.commit(); n += 1
        else: log.warning("payment mail not sent: %s", got.get("message"))
    db.rollback(); return n
