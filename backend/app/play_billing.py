"""Google Play payment for the plans sold in the Play Store app (owner's yes, 26 Dec 2026). Switch playBilling (OFF).

  GET  /me/play/plans                what can be bought through the app store now, or why not, and the plan this person already has there
  POST /me/play/start {item}         asked right before Google's own payment page opens: may this person buy it now
  POST /me/play/verify {token}       the phone says something was bought. The server asks Google; the phone's word alone opens nothing
  POST /webhooks/play                Google's own message (Pub/Sub, signed by Google). Only a reason to ask Google again
  GET/PUT /admin/play, PUT /admin/play/key, POST /admin/play/check      set-up, what is missing, the latest purchases

It is not a second payment system: every period Google was paid for becomes an ordinary order (provider "play", Google's own order number, Google's amount) and goes through
routes_money.mark_paid, so plans, books, receipts and money reports are the ones that exist already. The company's own UPI and the gateways stay as they are and come first.

  - A real purchase is taken only while the owner's live-payments lock is open. Otherwise it isn't confirmed to Google, and The store gives the money back by itself within three days.
  - A purchase belongs to one LoopVib account for good. The same Google order number is never booked twice.
  - The end date is always Google's. Google renews, so LoopVib never asks such a person to pay, and stopping happens in the app store.
  - Money that went back at Google (refund or chargeback) ends what it paid for here, through the same refund path as every other order.
  - With the switch OFF nothing new is sold; plans that are running there are still looked after.
  - Whoever deletes their account isn't charged any more: we ask Google to stop the renewal, and the account isn't erased before that is done.

KV: play_token <hash of the token> {user, item, state, until, auto, test, order (the last), orders, sub, tok (encrypted), next, at, acked} · play_acct <code> {user} · play_sub <plan id> {token}
    money/play {package, products {item: {product, base}}, testers, push {audience, email}} · integrations/googlePlay {serviceAccount (encrypted)}"""
import base64, hashlib, json, logging, re, threading
import urllib.parse
from fastapi import APIRouter, Body, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, aliased
from . import models as M
from . import crypto_store as C
from .config_resolver import BASE
from .db import SessionLocal, get_db
from .feature_registry import META
from .kvutil import kv_lock, kv_ms, kv_put
from .perms import perm
from .providers import google_play as GP
from .providers.common import ProviderError
from .realtime import feature
from .security import audit, current_user

SWITCH, PROVIDER, NS, SUB, ACCT = "playBilling", "play", "play_token", "play_sub", "play_acct"
BASE["features"].setdefault(SWITCH, False); META[SWITCH] = ("money", "vibeloop6", "money", ["money", "subscriptions"])
router = APIRouter(tags=["google-play"]); FIN = perm("finance"); log = logging.getLogger("vibeloop.play")
MIN, DAY = 60_000, 86_400_000; OPEN = ("active", "grace", "cancelled")
ITEM = re.compile(r"^(plan:[\w\-]{1,40}|rji:(plus|pro|business):(month|year))$"); ID = re.compile(r"^[a-z0-9][a-z0-9_.\-]{0,139}$"); PKG = re.compile(r"^[A-Za-z]\w*(\.[A-Za-z]\w*)+$")
OTHERS = "This app store purchase belongs to another LoopVib account. Sign in with that account."
BACK = " The store gives the money back by itself within three days."


class Refuse(HTTPException):
    """Not taken, so not confirmed to Google: Google returns the money."""
    def __init__(self, text: str, status: int = 409): super().__init__(status, text)


# ---------------------------------------------------------------- set-up
def conf(db: Session) -> dict:
    r = db.get(M.KV, ("money", PROVIDER)); v = (r.value if r else None) or {}
    return {"package": v.get("package") or "", "products": dict(v.get("products") or {}), "testers": v.get("testers") is True, "push": dict(v.get("push") or {})}

def key(db: Session) -> dict | None:
    r = db.get(M.KV, ("integrations", "googlePlay")); raw = C.decrypt((r.value or {}).get("serviceAccount")) if r else None
    try: return GP.key_of(raw) if raw else None
    except ValueError: return None

def missing(db: Session) -> list[str]:
    c = conf(db); out = []
    if not c["package"]: out.append("The app's package name")
    if not key(db): out.append("The key of a Google service account")
    if not c["products"]: out.append("At least one plan matched with a product in Play Console")
    return out

def ready(db: Session) -> bool: return feature(db, None, "playBilling") is True and not missing(db)

def split(item: str) -> tuple[str, str]:
    a, _, b = item.partition(":"); return ("subscription" if a == "plan" else "rji"), b

def name_of(db: Session, item: str) -> str:
    kind, ref = split(item)
    if kind == "subscription": p = db.get(M.Plan, ref); return p.name if p else ref
    from .rji_plans import plans
    t, _, per = ref.partition(":"); return f"{plans(db)[t]['name']} ({'yearly' if per == 'year' else 'monthly'})"

def _price(db: Session, item: str) -> int:
    """Our own price of a plan, for the person's own spending limit. What is really paid is Google's."""
    kind, ref = split(item)
    if kind == "subscription": p = db.get(M.Plan, ref); return int((p.prices or {}).get("IN") or 0) if p else 0
    from .rji_plans import plans
    t, _, per = ref.partition(":"); return int(plans(db)[t][per] or 0)

def _sold(db: Session, u: M.User, item: str) -> bool:
    """Is this plan offered to this person at all? The same question the ordinary payment asks."""
    kind, ref = split(item)
    if kind == "subscription":
        from .plan_extras import offered
        p = db.get(M.Plan, ref); return bool(p and p.active and p.period != "once" and offered(db, u, p.id))
    from .rji_plans import plans
    p = plans(db)[ref.split(":")[0]]; return bool(feature(db, u, "rji") and p["on"] and not p["custom"])

def live_ok(db: Session) -> bool:
    from . import connect, pay_live
    from .first_release import no_payments
    return pay_live.allowed(db) and not no_payments() and not connect.global_state(db).get("emergencyOff")

def closed(db: Session, u: M.User, kind: str) -> str | None:
    """Why this person can't buy this kind through the app store now, in plain words."""
    from . import connect, money_pauses as MP
    from .first_release import no_payments
    if not feature(db, u, "playBilling") or missing(db): return "Payment through the app store isn't open yet."
    if no_payments() or connect.global_state(db).get("emergencyOff") or "purchases" in MP.paused(db) or f"buy.{kind}" in MP.paused(db): return "Payments are paused right now. Please try again later."
    if not (feature(db, u, "money") and feature(db, u, "subscriptions") and MP._f(db, u, MP.MAIN) and MP._f(db, u, f"pay_{kind}")): return MP.OFF      # not MP.shown: Google Play stays open when no other way to pay is left
    if not conf(db)["testers"] and not live_ok(db): return "Payments aren't open yet."
    return None


# ---------------------------------------------------------------- the plan somebody has there
def _hash(tok: str) -> str: return hashlib.sha256(tok.encode()).hexdigest()

def account(uid: str) -> str:
    """What Google is told instead of the person's ID: a code that says nothing by itself."""
    from .hmac_keys import mac
    return mac("play.account", uid.encode(), 40)

def _accounts(uid: str) -> list[str]:
    from .hmac_keys import macs
    return [x[:40] for x in macs("play.account", uid.encode())]      # also the code from before a change of the server's key

def link(db: Session, v: dict) -> str:
    return f"https://play.google.com/store/account/subscriptions?sku={urllib.parse.quote(str(v.get('product') or ''))}&package={urllib.parse.quote(conf(db)['package'])}"

def row(db: Session, s: M.Subscription | None) -> dict | None:
    """What Google last said about this LoopVib plan. None: it isn't paid through the app store."""
    k = db.get(M.KV, (SUB, s.id)) if s else None; r = db.get(M.KV, (NS, k.value["token"])) if k else None
    return r.value if r and r.value.get("sub") == s.id and r.value.get("state") in (*OPEN, "hold", "paused") else None

def view(db: Session, s: M.Subscription | None) -> dict:
    v = row(db, s); return {"via": PROVIDER, "playState": v["state"], "renewsItself": bool(v.get("auto")), "manageUrl": link(db, v)} if v else {}

def guard(db: Session, s: M.Subscription | None) -> None:
    """Stopping, changing and paying are Google's here. Doing it only on our side would leave Google charging."""
    if row(db, s): raise HTTPException(409, "This plan is paid through the app store. Change or stop it in the app store, under Payments and subscriptions.")

def tick(db: Session, s: M.Subscription, v: dict, now: int) -> M.Subscription:
    """routes_subs.advance for such a plan: no reminders to pay. Google's word ends it (settle); only when nothing was heard for a day after the end does the plan end here."""
    from .routes_subs import event, life
    lc = life(db, s)
    if not lc.notified_at: lc.notified_at = now      # so that the list of plans to look at doesn't bring it every time
    if s.status in ("active", "past_due") and now >= s.renews_at + DAY:
        s.status = "expired"; event(db, s, "expired", "Google Play told us nothing new for a day after the end")
    db.flush(); return s

def of(db: Session, uid: str) -> list[M.KV]:
    return [r for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["user"].as_string() == uid))]

def running(db: Session, uid: str, kind: str) -> dict | None:
    """A plan of this kind that Google goes on charging for, or that is paid until later."""
    return next((r.value for r in of(db, uid) if r.value.get("item") and split(r.value["item"])[0] == kind and r.value.get("state") in (*OPEN, "hold", "paused", "pending")), None)

def stop_double(db: Session, uid: str, kind: str) -> None:
    """Asked before an ordinary payment for a plan: nobody pays twice for the same time."""
    if (v := running(db, uid, kind)): raise HTTPException(409, f"You already have {name_of(db, v['item'])} through the app store. Stop it there first, then you can pay here when it ends.")

def renewing(db: Session, uid: str) -> list[str]:
    """Purchases of theirs that Google goes on charging for, as long as we have a way to stop it. money_settled.unsettled asks: they hold an erasure."""
    out = [r.key[:12] for r in of(db, uid) if r.value.get("auto") and r.value.get("state") in (*OPEN, "hold", "paused") and (r.value.get("until") or 0) > M.now_ms() - 90 * DAY]
    return out if out and key(db) else []

def _has_other(db: Session, uid: str, kind: str) -> bool:
    now = M.now_ms()
    if kind == "subscription":
        from .routes_subs import current_sub, is_trial
        s = current_sub(db, uid); return bool(s and s.status == "active" and not is_trial(s) and s.renews_at > now + DAY and not row(db, s))
    from .rji_plans import current
    s = current(db, uid); return bool(s and s.source == "paid" and s.ends_at > now + DAY and not _by_play(db, s.order_id))

def _by_play(db: Session, oid: str | None) -> bool:
    o = db.get(M.Order, oid) if oid else None; return bool(o and o.provider == PROVIDER)

def rji_view(db: Session, uid: str, s) -> dict:
    """The same for a RAJI plan."""
    v = running(db, uid, "rji") if s and _by_play(db, s.order_id) else None
    return {"via": PROVIDER, "playState": v["state"], "renewsItself": bool(v.get("auto")), "manageUrl": link(db, v)} if v else {}


# ---------------------------------------------------------------- what Google says, written down
def _order(db: Session, ref: str) -> M.Order | None:
    return db.scalar(select(M.Order).where(M.Order.provider == PROVIDER, M.Order.provider_ref == ref).limit(1)) if ref else None

def _unbooked(db: Session, ref: str, known: bool) -> list[str]:
    """The paid periods that aren't in our books yet, oldest first. Google numbers renewals <order>..0, ..1 and so on: one that was missed while the server was away is booked too."""
    if not ref or _order(db, ref): return []
    base, dots, n = ref.partition(".."); out = [ref]
    if known and dots and n.isdigit():
        for x in [f"{base}..{i}" for i in range(int(n) - 1, max(-1, int(n) - 13), -1)] + ([base] if int(n) < 13 else []):
            if _order(db, x): return out[::-1]
            out.append(x)
    return [ref] if not known or len(out) > 12 else out[::-1]

def _next(v: dict, now: int, pushed: bool) -> int:
    """When to ask again by ourselves. Google's messages come first; this catches a lost one."""
    st, until = v["state"], v["until"]
    if st in OPEN: return min(until + 2 * MIN, now + (7 if pushed else 1) * DAY) if until > now else now + 10 * MIN
    if st == "pending": return now + 60 * MIN
    return now + DAY if st in ("hold", "paused") and now - until < 90 * DAY else 0

def settle(db: Session, uid: str, tok: str, by: str) -> dict:
    """Ask Google about one purchase, then write it down. Nothing of ours is held while Google is asked. Commits."""
    c, k, h = conf(db), key(db), _hash(tok)
    if not k or not c["package"]: raise HTTPException(503, "Payment through the app store isn't set up")
    r = db.get(M.KV, (NS, h)); known = bool(r and r.value.get("user"))
    if known and r.value["user"] != uid: raise Refuse(OTHERS)
    db.commit()
    got = GP.read(k, c["package"], tok)
    refs = _unbooked(db, got["order"], known) if got and got["state"] in OPEN else []; db.commit()
    bills = [(x, GP.order(k, c["package"], x)) for x in refs]
    if got is None and not known: raise Refuse("The app store doesn't know this purchase.", 404)
    if got is None and (r := db.get(M.KV, (NS, h))) and (r.value.get("until") or 0) > M.now_ms() - DAY: raise ProviderError("a plan that is still running is unknown to Google Play: look at the package name")
    v = _write(db, uid, tok, h, got, bills, c, by); db.commit()
    if got and got["state"] in OPEN and not got["acked"] and v["state"] in OPEN and v.get("order"):
        try: GP.acknowledge(k, c["package"], got["product"], tok); v = {**v, "acked": True}
        except ProviderError as e: log.warning("purchase not confirmed to Google yet: %s", e); v = {**v, "next": M.now_ms() + 10 * MIN}      # tried again then: three days are left
        r = kv_lock(db, NS, h); r.value = {**r.value, "acked": v["acked"], "next": v["next"]}; db.commit()
    from .leaving import leaving
    if v.get("auto") and v["state"] in (*OPEN, "hold", "paused") and leaving(db.get(M.User, uid)): v = _stop(db, uid, tok, h, k, c)
    return v

def _stop(db: Session, uid: str, tok: str, h: str, k: dict, c: dict) -> dict:
    """The account is being deleted. What is paid stays open to its end; should the person come back, they can turn the plan on again in the app store."""
    from .notice_words import lang_of, say
    db.commit(); GP.stop(k, c["package"], tok)      # when Google doesn't answer: look() comes again
    r = kv_lock(db, NS, h); old = dict(r.value); now = M.now_ms()
    v = {**old, "auto": False, "state": "cancelled" if old["state"] in ("active", "grace") else old["state"], "next": now + 10 * MIN}      # Google is asked once more then: its word counts
    _state(db, split(v["item"])[0], v, None, now); r.value = v
    title, body = say(db, "play.stopped", lang_of(db, uid)); db.add(M.Notice(user_id=uid, kind="subscription", title=title, body=body[:500], route="Subscription" if split(v["item"])[0] == "subscription" else "RjiPlans"))
    audit(db, "payments", "play.stopped", f"{uid} {v['item']}: the account is being deleted"); db.commit(); return v

def _write(db: Session, uid: str, tok: str, h: str, got: dict | None, bills: list, c: dict, by: str) -> dict:
    now = M.now_ms(); r = kv_lock(db, NS, h); old = dict(r.value or {}); first = not old.get("user")
    if not first and old["user"] != uid: raise Refuse(OTHERS)
    if old.get("state") == "replaced": return old      # another purchase took its place: a late message about this one ends nothing
    if got is None: got = {**{f: old.get(f) for f in ("product", "base", "until", "test")}, "state": "expired", "auto": False, "order": old.get("order"), "account": "", "linked": "", "acked": True}      # Google keeps it 60 days
    item = next((i for i, p in c["products"].items() if p["product"] == got["product"] and p["base"] == got["base"]), None) or old.get("item")      # a purchase we know keeps its plan, also after staff changed the list
    u = db.get(M.User, uid)
    if first:
        if got["account"] and got["account"] not in _accounts(uid) and db.get(M.KV, (ACCT, got["account"])): raise Refuse(OTHERS)      # an account that was erased has no such row: its plan can be taken along
        if not item: raise Refuse("This app store purchase isn't for a LoopVib plan we know." + BACK)
        if got["state"] not in (*OPEN, "pending"): raise Refuse("This app store purchase has ended.", 410)
        if got["test"] and not c["testers"]: raise Refuse("Test purchases are switched off.", 403)
        if not got["test"] and not live_ok(db): raise Refuse("Payments aren't open yet." + BACK)
        if not u or u.suspended: raise Refuse("This account can't buy a plan now." + BACK, 403)
    kind, ref = split(item); before = None
    if first and got["linked"] and (p := db.get(M.KV, (NS, _hash(got["linked"])), with_for_update=True)) and p.value.get("user") == uid and p.value.get("item") and split(p.value["item"])[0] == kind:
        before = p.value; p.value = {**p.value, "state": "replaced", "next": 0}      # bought again, or another plan in its place: the same LoopVib plan goes on
    if first and not before and got["state"] in OPEN and _has_other(db, uid, kind): raise Refuse("You already have a plan that is paid." + BACK)
    v = {**old, "user": uid, "item": item, "product": got["product"], "base": got["base"], "state": got["state"], "until": got["until"] or old.get("until") or now, "auto": got["auto"], "test": bool(got["test"]),
         "sub": old.get("sub") or (before or {}).get("sub"), "order": old.get("order"), "orders": list(old.get("orders") or []), "tok": old.get("tok") or C.encrypt(tok), "at": old.get("at") or now, "acked": bool(got["acked"])}
    late = False
    for x, bill in bills if got["state"] in OPEN else []:
        if _order(db, x): continue      # booked by another of our processes meanwhile
        if not bill or bill["state"] in ("PENDING", "STATE_UNSPECIFIED", ""): late = True; continue
        if bill["currency"] != "INR":
            if not v["order"]: raise Refuse("LoopVib plans are sold in rupees only." + BACK)
            audit(db, "payments", "play.currency", f"{h[:12]} {bill['currency']}"); continue
        _book(db, uid, kind, ref, x, bill, v)
    if v["state"] in OPEN and not v["order"]: v["state"] = "pending"      # Google is still waiting for the bank: nothing opens yet
    _state(db, kind, v, old.get("state"), now)
    v["next"] = now + 60 * MIN if late else _next(v, now, bool(c["push"].get("audience"))); r.value = v; db.flush()
    if first or v["state"] != old.get("state"): audit(db, by, "play.state", f"{uid} {item} {v['state']}")
    return v

def _book(db: Session, uid: str, kind: str, ref: str, gref: str, bill: dict, v: dict) -> None:
    """One period paid to Google = one ordinary paid order."""
    from .routes_money import mark_paid
    s = db.get(M.Subscription, v["sub"], with_for_update=True, populate_existing=True) if kind == "subscription" and v.get("sub") else None
    mark = {"token": _hash(C.decrypt(v["tok"])), "until": v["until"], "user": uid}
    if s: kv_put(db, SUB, s.id, mark)
    o = M.Order(user_id=uid, kind=kind, ref_id=ref, amount=bill["amount"], currency="INR", provider=PROVIDER, provider_ref=gref, test_mode=v["test"], status="created", note=f"renewal:{s.id}" if s else "")
    db.add(o); db.flush(); mark_paid(db, o.id, PROVIDER, bill["amount"]); db.flush(); v["order"] = o.id; v["orders"] = [*v["orders"], o.id][-60:]
    if kind == "subscription":
        s = s or db.scalar(select(M.Subscription).where(M.Subscription.order_id == o.id))
        if s: v["sub"] = s.id; kv_put(db, SUB, s.id, mark)

def until(db: Session, s: M.Subscription) -> int | None:
    """For routes_subs.on_renewal_paid: Google's own end date of the period that was just paid."""
    k = db.get(M.KV, (SUB, s.id)); return ((k.value or {}).get("until") if k else None) or None

def _state(db: Session, kind: str, v: dict, was: str | None, now: int) -> None:
    good = v["state"] in OPEN and v["until"] > (now if v["state"] == "cancelled" else now - DAY)      # Google renews in the hours around the end
    if kind == "rji":
        from .rji_plans import RjiSub
        for x in db.scalars(select(RjiSub).where(RjiSub.user_id == v["user"], RjiSub.order_id.in_(v["orders"]), RjiSub.status != "ended")):      # of this purchase only
            last = x.order_id == v.get("order"); x.starts_at = min(x.starts_at, now)
            x.ends_at = v["until"] if good and last else min(x.ends_at, now)
            if last: x.status = "active" if v["auto"] else "cancelled"
        if was and was != v["state"]: _tell(db, v)
        return
    from .routes_subs import event, life
    s = db.get(M.Subscription, v["sub"], with_for_update=True, populate_existing=True) if v.get("sub") else None
    o = db.get(M.Order, s.order_id) if s else None
    if not s or (o and o.status in ("refunded", "chargeback")): return      # the money went back: Google's dates don't bring the plan back
    lc = life(db, s)
    if good:
        s.renews_at = v["until"]; s.status = "active"; lc.grace_until = None; lc.pending_plan_id = None
        if lc.cancel_at_period_end == v["auto"]: lc.cancel_at_period_end = not v["auto"]; lc.cancelled_at = None if v["auto"] else now
    elif s.status in ("active", "past_due") and v["state"] != "pending": s.status = "expired"
    if was and was != v["state"]: event(db, s, f"play_{v['state']}", "Google Play"); _tell(db, v)

def _tell(db: Session, v: dict) -> None:
    from .notice_words import lang_of, say
    k = {"grace": "play.grace", "hold": "play.hold", "paused": "play.hold", "expired": "plan.closed"}.get(v["state"])
    if not k: return
    title, body = say(db, k, lang_of(db, v["user"])); db.add(M.Notice(user_id=v["user"], kind="subscription", title=title, body=body[:500], route="Subscription" if split(v["item"])[0] == "subscription" else "RjiPlans"))


# ---------------------------------------------------------------- money that went back at Google
def went_back(db: Session, ref: str, why: str) -> bool:
    """Google's list of returned purchases names one of our orders: the ordinary refund path does the rest (books, plan, notice). Commits."""
    from . import models_recon as R
    from .pay_orders import locked
    from .routes_recon import LIVE, finalize, refunded_sum
    o = _order(db, ref); o = locked(db, o.id) if o else None
    if not o or o.status != "paid": db.commit(); return False
    left = o.amount - refunded_sum(db, o.id, LIVE)
    if left > 0:
        x = R.Refund(order_id=o.id, amount=left, reason="Google Play gave the money back" + (" (the bank took it back)" if why == "chargeback" else ""), requested_by="google play"); db.add(x); db.flush()
        finalize(db, x, "processed", ref, "provider:play")
    elif o.amount == 0: o.status = "refunded"
    audit(db, "provider:play", "play.money_back", f"{o.id} {why}"); db.commit(); return True

def sweep_back(db: Session) -> int:
    c, k = conf(db), key(db)
    if not k or not c["package"]: return 0
    r = db.get(M.KV, ("money", "playBack")); now = M.now_ms(); since = max(int((r.value if r else {}).get("at") or 0) - DAY, now - 29 * DAY); db.commit()
    n = sum(went_back(db, x["order"], x["why"]) for x in GP.voided(k, c["package"], since))
    kv_put(db, "money", "playBack", {"at": now}); db.commit(); return n

def look(db: Session, limit: int = 100) -> dict:
    """The purchases whose time has come. Each on its own: one that fails never holds the others up."""
    now = M.now_ms(); out = {"asked": 0, "failed": 0}
    if not key(db): return out
    from .leaving import LIST
    due, L = kv_ms("next"), aliased(M.KV); ids = list(db.scalars(select(M.KV.key).where(M.KV.ns == NS, due > 0, due <= now).order_by(due).limit(limit)))
    ids += [x for x in db.scalars(select(M.KV.key).where(M.KV.ns == NS, M.KV.value["auto"].as_string() == "true", M.KV.value["user"].as_string().in_(select(L.key).where(L.ns == LIST))).limit(limit)) if x not in ids]      # their account is being deleted
    for h in ids:
        r = db.get(M.KV, (NS, h)); tok = C.decrypt(r.value.get("tok")) if r else None
        if not tok: continue
        try: settle(db, r.value["user"], tok, "play"); out["asked"] += 1
        except Exception as e:      # noqa: BLE001
            db.rollback(); out["failed"] += 1; log.warning("Google Play look failed (%s)", type(e).__name__)
            r = kv_lock(db, NS, h); r.value = {**r.value, "next": now + 30 * MIN}; db.commit()
    return out

def loop(stop: threading.Event, every_sec: int = 600):
    n = 0
    while not stop.wait(every_sec):
        with SessionLocal() as db:
            try:
                look(db)
                if n % 6 == 0: sweep_back(db)
            except Exception: db.rollback(); log.exception("Google Play look failed")      # noqa: BLE001
        n += 1


# ---------------------------------------------------------------- the app
def _mine(db: Session, u: M.User) -> list[dict]:
    return [{"item": v["item"], "name": name_of(db, v["item"]), "state": v["state"], "until": v["until"], "renewsItself": v["auto"], "test": v["test"], "manageUrl": link(db, v)}
            for r in of(db, u.id) if (v := r.value).get("item") and v["state"] in (*OPEN, "hold", "paused", "pending")]

@router.get("/me/play/plans")
def plans(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The price is Google's: the app shows what Google answers for each product, never a number from here."""
    mine = _mine(db, u)
    if not feature(db, u, "playBilling") and not mine: raise HTTPException(404, "Not found")
    items = [{"item": i, "name": name_of(db, i), "product": p["product"], "base": p["base"]} for i, p in conf(db)["products"].items() if not closed(db, u, split(i)[0]) and _sold(db, u, i)]
    return {"items": items, "why": None if items else closed(db, u, "subscription") or "No plan is sold through the app store now.", "mine": mine}

class StartIn(BaseModel): item: str = Field(max_length=60)

@router.post("/me/play/start")
def start(b: StartIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not feature(db, u, "playBilling"): raise HTTPException(404, "Not found")
    p = conf(db)["products"].get(b.item)
    if not p: raise HTTPException(404, "Plan not found")
    kind, ref = split(b.item)
    if (why := closed(db, u, kind)): raise HTTPException(409, why)
    if not _sold(db, u, b.item): raise HTTPException(409, "This plan isn't offered to you now.")
    from . import money_next, money_settled
    money_next.check_pause_day(db, u, kind); money_next.check_self(db, u, _price(db, b.item)); money_settled.may_begin(db, u.id, None)
    if kind == "subscription":
        from .ads_plan import covered
        from .plan_pause import paused
        if paused(db, u.id): raise HTTPException(409, "Your plan is paused. Start it again in My plan first")
        if (why := covered(db, u, ref)): raise HTTPException(409, why)
    if (v := running(db, u.id, kind)): raise HTTPException(409, f"You already have {name_of(db, v['item'])} through the app store.")
    if _has_other(db, u.id, kind): raise HTTPException(409, "You already have a plan that is paid. You can start this one when it ends.")
    a = account(u.id); kv_put(db, ACCT, a, {"user": u.id}); db.commit()
    return {**p, "account": a}

class TokenIn(BaseModel): token: str = Field(min_length=20, max_length=1500, pattern=r"^[A-Za-z0-9_.\-]+$")

@router.post("/me/play/verify")
def verify(b: TokenIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not feature(db, u, "playBilling") and not db.get(M.KV, (NS, _hash(b.token))): raise HTTPException(404, "Not found")
    from .ratelimit import client_ip, enforce_write
    enforce_write("play_verify", u.id, client_ip(req))
    try: v = settle(db, u.id, b.token, u.handle)
    except ProviderError as e:
        db.rollback(); log.warning("Google Play didn't answer: %s", e)
        raise HTTPException(503, "The app store didn't answer. Your purchase is safe: we ask again when you open this page.")
    return {"state": v["state"], "open": v["state"] in OPEN, "name": name_of(db, v["item"]), "until": v["until"], "renewsItself": v["auto"],
            "message": "Your plan is open." if v["state"] in OPEN else "The app store is still waiting for the payment. Your plan opens by itself when it is paid."}


# ---------------------------------------------------------------- Google's messages
@router.post("/webhooks/play")
def hook(b: dict = Body(...), authorization: str = Header(default=""), db: Session = Depends(get_db)):
    c = conf(db); p = c["push"]
    if not p.get("audience") or not p.get("email"): raise HTTPException(404, "Not found")
    from .google_signin import verify as signed
    if signed(authorization.removeprefix("Bearer ").strip(), [p["audience"]]).get("email") != p["email"]: raise HTTPException(401, "Not from our Google account")
    try: m = json.loads(base64.b64decode((b.get("message") or {}).get("data") or "", validate=True)); assert isinstance(m, dict)
    except Exception: raise HTTPException(400, "Unreadable message")      # noqa: BLE001
    if m.get("packageName") != c["package"]: return {"ok": True, "ignored": "another app"}
    kv_put(db, "money", "playPush", {"at": M.now_ms(), "test": "testNotification" in m}); db.commit()
    try:
        if m.get("voidedPurchaseNotification"): return {"ok": True, "back": sweep_back(db)}
        tok = (m.get("subscriptionNotification") or {}).get("purchaseToken")
        if not isinstance(tok, str) or not 20 <= len(tok) <= 1500: return {"ok": True}
        r = db.get(M.KV, (NS, _hash(tok))); uid = r.value.get("user") if r else None
        if not uid:      # paid, but the app was closed before it could tell us: Google knows for which account
            k = key(db); db.commit(); got = GP.read(k, c["package"], tok) if k else None
            a = db.get(M.KV, (ACCT, got["account"])) if got and got["account"] else None; uid = a.value["user"] if a else None
        if uid: settle(db, uid, tok, "webhook:play")
        else: log.warning("Google Play told us about a purchase we can't give to anybody (%s)", _hash(tok)[:12])
    except ProviderError: db.rollback(); raise HTTPException(503, "Try again later")      # Google sends it again
    except Refuse as e: db.rollback(); return {"ok": True, "refused": e.detail}
    return {"ok": True}


# ---------------------------------------------------------------- staff
def _all_items(db: Session) -> list[dict]:
    from .rji_plans import plans as rji
    out = [{"item": f"plan:{p.id}", "name": p.name, "period": p.period, "amount": (p.prices or {}).get("IN"), "on": p.active}
           for p in db.scalars(select(M.Plan).order_by(M.Plan.id)) if p.period != "once"]
    return out + [{"item": f"rji:{t}:{per}", "name": f"{p['name']}", "period": per, "amount": p[per], "on": p["on"]} for t, p in rji(db).items() if t in ("plus", "pro", "business") for per in ("month", "quarter", "year") if per != "quarter" or p[per]]

def admin_json(db: Session) -> dict:
    k = key(db); c = conf(db); rows = db.scalars(select(M.KV).where(M.KV.ns == NS)).all(); count: dict = {}
    for r in rows: count[r.value.get("state") or "?"] = count.get(r.value.get("state") or "?", 0) + 1
    push = db.get(M.KV, ("money", "playPush")); back = db.get(M.KV, ("money", "playBack")); last = sorted(rows, key=lambda r: -(r.value.get("at") or 0))[:50]
    return {"on": feature(db, None, "playBilling") is True, **c, "missing": missing(db), "serviceAccount": k["email"] if k else None, "live": live_ok(db), "plans": _all_items(db), "counts": count,
            "notConfirmed": sum(1 for r in rows if r.value.get("acked") is False and r.value.get("state") in OPEN), "lastMessageAt": (push.value if push else {}).get("at"), "moneyBackCheckedAt": (back.value if back else {}).get("at"),
            "purchases": [{"user": v["user"], "name": name_of(db, v["item"]), "state": v["state"], "until": v["until"], "renewsItself": v["auto"], "test": v["test"], "orderId": v.get("order"), "at": v["at"]} for r in last if (v := r.value).get("item")],
            "note": "Google keeps its own fee from each payment and pays out the rest: the orders here show what the person paid. Refunds for these orders are made in Play Console and are written down here by themselves."}

@router.get("/admin/play")
def get_admin(a: M.User = Depends(FIN), db: Session = Depends(get_db)): return admin_json(db)

class Product(BaseModel): product: str = Field(max_length=140); base: str = Field(max_length=63)
class Push(BaseModel): audience: str = Field(default="", max_length=200); email: str = Field(default="", max_length=200)
class SetIn(BaseModel):
    package: str | None = Field(default=None, max_length=150); products: dict[str, Product] | None = None; testers: bool | None = None; push: Push | None = None
    reason: str = Field(min_length=3, max_length=200)

@router.put("/admin/play")
def put_admin(b: SetIn, a: M.User = Depends(perm("finance.write")), db: Session = Depends(get_db)):
    r = kv_lock(db, "money", PROVIDER); v = dict(r.value or {})
    if b.package is not None:
        if b.package and not PKG.match(b.package): raise HTTPException(400, "A package name looks like app.loopvib.mobile")
        v["package"] = b.package
    if b.products is not None:
        have = {x["item"] for x in _all_items(db)}; seen = set()
        for i, p in b.products.items():
            if not ITEM.match(i) or i not in have: raise HTTPException(400, f"Unknown plan: {i[:60]}")
            if not ID.match(p.product) or not ID.match(p.base): raise HTTPException(400, "Product and base plan are written as in Play Console: small letters, numbers, dots, lines")
            if (p.product, p.base) in seen: raise HTTPException(400, "Two plans can't have the same product and base plan")
            seen.add((p.product, p.base))
        v["products"] = {i: p.model_dump() for i, p in b.products.items()}
    if b.testers is not None: v["testers"] = b.testers
    if b.push is not None: v["push"] = b.push.model_dump()
    r.value = v; audit(db, a.handle, "play.settings", f"{sorted(b.model_dump(exclude_none=True, exclude={'reason'}))} · {b.reason}"); db.commit(); return admin_json(db)

class KeyIn(BaseModel): serviceAccount: str | None = Field(default=None, max_length=8000); reason: str = Field(min_length=3, max_length=200)

@router.put("/admin/play/key")
def put_key(b: KeyIn, a: M.User = Depends(perm("finance.write")), db: Session = Depends(get_db)):
    """The JSON file of the service account. Kept encrypted, never shown again. null: forget it."""
    from .settings_guard import plug_key
    plug_key(db, a, "googlePlay"); r = kv_lock(db, "integrations", "googlePlay")
    if b.serviceAccount is None: r.value = {}
    else:
        try: GP.key_of(b.serviceAccount)
        except ValueError as e: raise HTTPException(400, str(e))
        r.value = {"serviceAccount": C.encrypt(b.serviceAccount.strip()), "updatedAt": M.now_ms()}
    audit(db, a.handle, "play.key", f"{'removed' if b.serviceAccount is None else 'set'} · {b.reason}"); db.commit(); return admin_json(db)

@router.post("/admin/play/check")
def check(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Asks Google whether the key works for this app. Reads only."""
    c, k = conf(db), key(db)
    if not k or not c["package"]: return {"ok": False, "message": "Fill in first: " + ", ".join(missing(db))}
    db.commit()
    try: GP.voided(k, c["package"], M.now_ms() - DAY)
    except ProviderError as e: return {"ok": False, "message": str(e)}
    return {"ok": True, "message": "Google Play answers. The key works for this app."}
