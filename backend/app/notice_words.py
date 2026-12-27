"""C/77: the words of the notices people get about money and plans. Staff change them; the app says when they are sent.

  say(db, key, **values) → (title, body)         in the caller's transaction; anything wrong with a staff text falls back to the one here
  GET    /admin/notice-words                     every notice: its words now, the words here, and what can be put in
  PUT    /admin/notice-words/{key} {title, body, reason}     a text must keep every value it has here: nobody loses the amount or the date
  DELETE /admin/notice-words/{key}?reason=       back to the words here

In-app notices only: nothing here sends an SMS or an email. features.moneyReminders (OFF): the two notices nobody sent before."""
import re
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, aliased
from . import models as M, models_ads as A
from .config_resolver import BASE
from .db import get_db
from .perms import perm
from .security import audit

BASE["features"].setdefault("moneyReminders", False)

router = APIRouter(tags=["notice words"])
NS = "notice_words"; TOKEN = re.compile(r"\{([a-z]+)\}")
# key: (when it is sent, title, body). {value} is filled in when it is sent.
WORDS = {
    "plan.soon": ("A plan renews soon", "Your plan renews soon", "Renew before {date} to keep your perks."),
    "plan.unpaid": ("A renewal wasn't paid", "Renewal payment needed", "Pay by {date} to keep your plan."),
    "plan.ended": ("A plan ended because it wasn't paid", "Your subscription has ended", "Renewal wasn't paid in time."),
    "plan.renewed": ("A plan was renewed", "Subscription renewed", "Next renewal {date}."),
    "plan.price": ("A plan you have will cost something else", "The price of {plan} changes", "From {date} it is {price}. Until then you pay what you pay now. You can stop the plan any time."),
    "plan.trial": ("A free trial ended", "Your free trial has ended", "Nothing was charged. Pick a plan any time to continue."),
    "plan.closed": ("A cancelled plan reached its end", "Your subscription has ended", ""),
    "play.grace": ("The app store couldn't take a plan's payment yet", "Your plan's payment didn't go through", "The app store tries again. Check your way to pay in the app store so your plan goes on."),
    "play.hold": ("A plan is on hold in the app store", "Your plan is on hold", "It opens again by itself when the payment goes through in the app store."),
    "play.stopped": ("An app store plan was stopped because the account is being deleted", "Your plan doesn't renew any more", "Your account is being deleted, so the app store won't charge you again. If you keep your account, you can turn the plan on again in the app store."),
    "plan.cancelled": ("Staff ended a plan", "Your subscription was cancelled", "{reason}"),
    "plan.extended": ("Staff extended a plan", "Your plan was extended by {days} days", "{reason}"),
    "payout.sent": ("A payout was sent", "Payout sent", "{amount}{reference}"),
    "payout.failed": ("A payout failed", "Payout failed", "{amount} is back in your balance. {reason}"),
    "ads.low": ("An ad balance is low", "Ad balance is low", "Below {limit}. Tap to add {add} and keep your ads running."),
    "ads.paused": ("A campaign stopped for lack of money", "Campaign paused: add money", "“{campaign}” couldn't start: the wallet (or your monthly spend limit) doesn't cover {amount}. Top up, then resume it."),
    "ads.budget": ("A campaign used 80% of its budget", "Most of your ad budget is used", "“{campaign}” has spent {spent} of {budget}."),
    "quote.ending": ("A price quote is about to end", "Your price is about to end", "The price of {amount} is held for {minutes} more minutes."),
    # account_notices.py (features.accountNotices)
    "account.state": ("Staff changed an account's state", "Your account: {state}", "Why: {reason}. Open the app to read more or to ask us to look again."),
    "account.stopped": ("An account was stopped by staff", "Your LoopVib account is stopped", "Open the app to read why and to ask us to look again. {until}"),
    "account.back": ("A stopped account was opened again", "Your account is open again", "You can use LoopVib as before."),
    "benefit.on": ("A special account or benefit started", "{name} is on for your account", "{until}"),
    "benefit.soon": ("A special account or benefit ends soon", "{name} ends soon", "It ends on {date}."),
    "benefit.off": ("A special account or benefit ended", "{name} has ended", "What you paid for until a date stays until that date."),
    "coupon.on": ("A coupon was given to a person", "You have a coupon: {name}", "Use it until {date}."),
    "invite.work": ("A brand invites a person to work together", "{name} invites you", "Read what it is about and say yes or no."),
    "booking.yes": ("A booking was confirmed", "Your booking is confirmed", "{name}, {date}."),
    "invoice.ready": ("An invoice can be opened", "Your invoice is ready", "Number {number}."),
    # join_fee.py (features.joinFee)
    "join.paid": ("A joining fee was paid", "Welcome to LoopVib", "Your payment is confirmed and your account is open."),
    "join.place_ok": ("Staff said yes to a place (joining fee)", "Your place is checked", "You can go on now."),
    "join.place_no": ("Staff said no to a place (joining fee)", "Please say your place again", "We couldn't confirm it."),
    "join.open": ("Staff opened an account that was waiting", "Your account is open", "You can start now."),
    "join.back": ("A joining fee went back and staff closed the account", "Your joining fee went back", "Pay it again to go on using your account."),
    "team.news": ("A team gets news from its business", "News from {name}", "{text}"),
}
def rs(paise: int) -> str: return f"₹{paise / 100:g}"

def say(db: Session, key: str, **v) -> tuple[str, str]:
    _, title, body = WORDS[key]; r = db.get(M.KV, (NS, key)); own = r.value if r and isinstance(r.value, dict) else {}
    if own.get("title") and not problem(key, str(own["title"]), str(own.get("body") or "")): title, body = str(own["title"]), str(own.get("body") or "")
    fill = lambda s: TOKEN.sub(lambda m: str(v.get(m[1], "")), s)  # noqa: E731     one pass: what a person typed is never read as a value's name
    return fill(title)[:200], fill(body).strip()[:500]

def problem(key: str, title: str, body: str) -> str | None:
    need = set(TOKEN.findall(WORDS[key][1] + WORDS[key][2])); has = set(TOKEN.findall(title + body))
    if x := sorted(has - need): return "This notice has no {" + x[0] + "}"
    if x := sorted(need - has): return "Keep {" + x[0] + "} in the text: people need it"
    return None

# ---------- the two new notices ----------
def remind(db: Session, now: int | None = None) -> int:
    """Called by the plan loop. Each quote and campaign once."""
    from .ads_notices import _once
    from .price_book import ServiceQuote
    from .realtime import feature
    now = now or M.now_ms(); n = 0
    def tell(uid, key, once, route, **v):
        u = db.get(M.User, uid)
        if not u or not feature(db, u, "moneyReminders") or not _once(db, once): return 0
        t, b = say(db, key, **v); db.add(M.Notice(user_id=uid, kind="payment", title=t, body=b, route=route)); return 1
    Q, newer = ServiceQuote, aliased(ServiceQuote)      # every price check saves a quote: only the person's newest one counts, so nothing after they looked again or paid
    for q in db.scalars(select(Q).where(Q.order_id.is_(None), Q.total > 0, Q.expires_at > now + 60_000, Q.expires_at <= now + 10 * 60_000,
                                        ~select(newer.id).where(newer.user_id == Q.user_id, or_(newer.at > Q.at, and_(newer.at == Q.at, newer.id > Q.id))).exists(),
                                        ~select(M.KV.key).where(M.KV.ns == "adnote", M.KV.key == "quote:" + Q.id).exists()).order_by(func.random()).limit(2000)):      # random: rows of people with the switch off never hold the others up
        n += tell(q.user_id, "quote.ending", f"quote:{q.id}", "Payments", amount=rs(q.total), minutes=(q.expires_at - now) // 60_000)
    for c, owner in db.execute(select(A.Campaign, A.Advertiser.owner_id).join(A.Advertiser, A.Advertiser.id == A.Campaign.advertiser_id)
                               .where(A.Campaign.status == "active", A.Campaign.pricing == "cpm", A.Campaign.budget > 0, A.Campaign.spent * 1.0 >= A.Campaign.budget * 0.8,
                                      ~select(M.KV.key).where(M.KV.ns == "adnote", M.KV.key == "budget:" + A.Campaign.id).exists()).order_by(func.random()).limit(2000)).all():
        n += tell(owner, "ads.budget", f"budget:{c.id}", "Business", campaign=c.name, spent=rs(c.spent), budget=rs(c.budget))
    return n

# ---------- staff ----------
class WordsIn(BaseModel):
    title: str = Field(min_length=3, max_length=120); body: str = Field(default="", max_length=400); reason: str = Field(min_length=3, max_length=300)

def _key(key: str) -> str:
    if key not in WORDS: raise HTTPException(404, "No such notice")
    return key

@router.get("/admin/notice-words")
def every(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    own = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS))}
    return {"items": [{"key": k, "when": w, "title": (own.get(k) or {}).get("title", t), "body": (own.get(k) or {}).get("body", b), "changed": k in own,
                       "first": {"title": t, "body": b}, "values": sorted(set(TOKEN.findall(t + b)))} for k, (w, t, b) in WORDS.items()]}

@router.put("/admin/notice-words/{key}")
def put(key: str, b: WordsIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    if why := problem(_key(key), b.title, b.body): raise HTTPException(422, why)
    db.merge(M.KV(ns=NS, key=key, value={"title": b.title.strip(), "body": b.body.strip()})); audit(db, a.handle, "notice.words", f"{key}: {b.title} / {b.body} ({b.reason})"[:900]); db.commit()
    return {"ok": True}

@router.delete("/admin/notice-words/{key}")
def back(key: str, reason: str = Query(min_length=3, max_length=300), a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    if r := db.get(M.KV, (NS, _key(key))): db.delete(r); audit(db, a.handle, "notice.words", f"{key}: back to the first words ({reason})"[:900]); db.commit()
    return {"ok": True}
