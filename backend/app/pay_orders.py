"""Order safety: an order exists before the gateway is called, and is never thrown away because an answer was lost.

  creating  saved, gateway call in flight (or the process died during it)
  unknown   we don't know whether a link exists or was paid; kept, re-checked by a bounded job, then finance decides
  failed    the gateway definitely has nothing payable (a late verified payment can still turn it paid)

Lock order everywhere: KV slot / quote -> order row -> subscription, product, wallet, ledger. The gateway is always called
with no order lock held. One order has one gateway and at most one create call; the reference we send is our order id.
"""
import contextvars, hashlib, logging, threading
from fastapi import HTTPException
from sqlalchemy import BigInteger, and_, cast, or_, select
from sqlalchemy.orm import Session
from . import models as M
from .money_limits import link_ttl_ms
from .security import audit

log = logging.getLogger("vibeloop.payorders")
UNRESOLVED = ("creating", "unknown")
OPEN = ("created", *UNRESOLVED)
OWN_PAGE_MS = 2 * 3_600_000      # a gateway page opened in the last minute can live an hour; another for safety
FINAL = ("paid", "refunded", "chargeback", "voided")  # mark_paid never moves an order out of these
GRACE_MS = 120_000          # a create call may still be in flight (10 s timeouts; generous)
ABSENT_MS = 600_000         # "no such link" counts as failed only after this
BACKOFF_MS = [60_000, 120_000, 300_000, 900_000, 3_600_000, *[6 * 3_600_000] * 8]  # about two days, then finance
NS = "payunk"


def locked(db: Session, oid: str) -> M.Order | None:
    db.flush()  # autoflush is off: populate_existing must not discard this session's own changes
    from .locks import took
    if oid: took(db, "order", oid)
    return db.get(M.Order, oid, with_for_update=True, populate_existing=True)

request_key: contextvars.ContextVar[str] = contextvars.ContextVar("pay_request_key", default="")  # Idempotency-Key header, set per request

class PayError(HTTPException):
    """detail stays a plain string (old apps show it); code and orderId are extra body fields, and X-Order-Id for anything reading headers."""
    def __init__(self, status: int, detail: str, code: str, order_id: str | None = None):
        super().__init__(status, detail, headers={"X-Order-Id": order_id} if order_id else None); self.code, self.order_id = code, order_id

async def pay_error_response(_req, e: PayError):
    from fastapi.responses import JSONResponse
    return JSONResponse({"detail": e.detail, "code": e.code, "orderId": e.order_id}, e.status_code, headers=e.headers)

def _same(what) -> list[str]:
    """What "the same payment" means: everything but the amount, unless the payer chose it. A price change between a tap and its retry
    must return the order already made (at its own price), not an error."""
    kind, ref, creator, amount, currency, note = what
    return [str(x) for x in (kind, ref, creator, amount if kind in ("tip", "ad_topup", "shop_wallet") else "", currency, note)]

def _key(u, rk): return hashlib.sha256(f"{u.id}|{rk}".encode()).hexdigest()

def replay(db: Session, u, *what) -> dict | None:
    """Same user + same Idempotency-Key → the same order, whatever became of it; different details → 409. Takes the user's pay lock,
    so a double tap waits for the first tap to have saved its order. Keys are optional: old apps send none."""
    from sqlalchemy import text
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"payorder:{u.id}"})
    rk = request_key.get()
    if not rk: return None
    if not 8 <= len(rk) <= 100: raise HTTPException(400, "Idempotency-Key must be 8 to 100 characters")
    k = db.get(M.KV, ("payreq", _key(u, rk)), populate_existing=True)
    if not k: return None
    if k.value["what"] != _same(what): raise PayError(409, "This request was already used for a different payment. Start again.", "key_reused", k.value["order"])
    o = db.get(M.Order, k.value["order"], populate_existing=True)
    if o.status in UNRESOLVED:
        from .routes_money import UNSURE
        raise PayError(409, f"{UNSURE} ({label(o)})", "order_unresolved", o.id)
    if o.status not in ("created", "paid"): raise PayError(409, "This payment is closed. Start again from what you were buying.", "order_closed", o.id)
    return {"orderId": o.id, "status": o.status, "payUrl": o.pay_url if o.status == "created" else None, "amount": o.amount, "currency": o.currency, "testMode": o.test_mode, "reused": True,
            "provider": "sandbox" if (o.provider_ref or "").startswith("sbx_") else o.provider, "message": "Continue the payment you already started."}

def remember(db: Session, u, o: M.Order, *what):
    if rk := request_key.get(): db.add(M.KV(ns="payreq", key=_key(u, rk), value={"order": o.id, "what": _same(what)}))

def alert(db: Session, o: M.Order, why: str):
    """Once per order and reason: audit row plus a notice to owners. Recon lists it too (payment_unknown)."""
    k = db.get(M.KV, (NS, o.id)); v = dict(k.value) if k else {}
    if why in v.get("alerts", []): return
    db.merge(M.KV(ns=NS, key=o.id, value={**v, "alerts": [*v.get("alerts", []), why]}))
    audit(db, "payments", "order.unknown_alert", f"{o.id}: {why}"[:200])
    for u in db.scalars(select(M.User).where(M.User.role == "owner")):
        db.add(M.Notice(user_id=u.id, kind="system", title="A payment needs checking", body=f"Order {o.id}: {why}"[:200], route="Admin"))
    db.flush()

def ask(db: Session, o: M.Order, claimed_paid: bool = False, by_order: bool = False, free: bool = False) -> dict:
    """free: the caller holds nothing, so no transaction is open during the call. What the gateway itself says. state: paid | open | dead | absent | mismatch | down. Writes nothing."""
    from . import sandbox
    from .providers.adapters import adapter, own_page
    from .providers.common import ProviderError
    from .pay_live import mode      # Razorpay: the key decides, not the word on the page
    from .routes_integrations import get_config
    if (o.provider_ref or "").startswith("sbx_"):
        if not sandbox.enabled(): return {"state": "down", "why": "sandbox payment while the sandbox is off"}
        return {"state": "paid" if claimed_paid else "open"}  # only its own page or a signed event pays it, never a re-check
    try:
        mod, cfg = adapter(o.provider), get_config(db, o.provider) or {}
        if not cfg: return {"state": "down", "why": "gateway not configured"}   # never call without a key
        if free: db.commit()
        if own_page(o.provider):
            if (mode(o.provider, cfg) == "live") == o.test_mode: return {"state": "down", "why": "test/live keys changed since this order"}
            from .pay_pages import link
            oid, amount, over = o.id, o.amount, M.now_ms() - o.at > link_ttl_ms(db) + OWN_PAGE_MS
            if free: db.commit()
            got = mod.look(cfg, oid)
            if got["state"] == "paid": return {"state": "paid", "paid": amount, **link(oid)} if got["paid"] == amount else {"state": "mismatch", "why": f"gateway shows {got['paid']} paid, order is {amount}"}
            # "none" is also what the gateway says of an order whose page nobody opened yet: over only when no page can still be open
            return {"state": "dead"} if got["state"] == "dead" or (over and got["state"] == "none") else {"state": "open", **link(oid)}
        if o.provider_ref and not by_order:
            paid = mod.link_paid(cfg, o.provider_ref)
            return {"state": "paid" if paid >= o.amount else "open", "ref": o.provider_ref, "paid": paid}
        if (mode(o.provider, cfg) != "live") != o.test_mode: return {"state": "down", "why": "test/live keys changed since this order"}
        links = mod.find_links(cfg, o.id)
    except (ProviderError, KeyError) as e:
        log.warning("provider re-check failed for %s: %s", o.id, e); return {"state": "down", "why": "gateway gave no clear answer", "again": True}      # again: worth asking later
    if not links: return {"state": "absent"}
    bad = next((l for l in links if l["amount"] != o.amount or l["currency"] != o.currency), None)
    if bad: return {"state": "mismatch", "why": f"gateway link is {bad['amount']} {bad['currency']}, order is {o.amount} {o.currency}"}
    paid = [l for l in links if l["state"] == "paid" or l["paid"] > 0]
    if len(paid) > 1: return {"state": "mismatch", "why": "more than one paid link for this order"}
    if paid and (paid[0]["state"] != "paid" or paid[0]["paid"] != o.amount):
        return {"state": "mismatch", "why": f"gateway shows {paid[0]['paid']} paid, order is {o.amount}"}
    if paid: return {"state": "paid", "paid": paid[0]["paid"], **{k: paid[0][k] for k in ("ref", "url")}}
    live = [l for l in links if l["state"] == "open"]
    if len(live) > 1: return {"state": "mismatch", "why": "more than one open link for this order"}
    return {"state": "open", "ref": live[0]["ref"], "url": live[0]["url"]} if live else {"state": "dead"}

def apply(db: Session, oid: str, ans: dict, by: str, claimed_paid: bool = False) -> M.Order | None:
    """Write the gateway's answer under the order lock. claimed_paid: a signed webhook says it was paid, so "no" is not final."""
    from .routes_money import mark_paid
    o = locked(db, oid); st = ans["state"]
    if not o or o.status in FINAL: return o
    if st == "paid":
        if not o.provider_ref and ans.get("ref"): o.provider_ref, o.pay_url = ans["ref"], ans.get("url")
        return mark_paid(db, o.id, o.provider, paid=ans.get("paid"))
    if claimed_paid: audit(db, by, "order.paid_unconfirmed", f"{o.id} provider={'unreachable' if st == 'down' else 'not paid'}")
    if st in ("down", "mismatch") or (claimed_paid and not o.provider_ref and st != "open"):
        if o.status in (*OPEN, "failed") and (st != "down" or claimed_paid or o.status == "creating"): o.status = "unknown"
        if o.status == "unknown" and (claimed_paid or st == "mismatch"): from .pay_notices import tell; tell(db, o, "wait")
        if st == "mismatch": alert(db, o, ans["why"])
        elif claimed_paid and st != "down": alert(db, o, "a signed payment event arrived, but the gateway has no open or paid link")
        elif claimed_paid and not ans.get("refused"): alert(db, o, "a signed payment event arrived, but the gateway couldn't be asked whether it was paid")
    elif st == "open":
        if o.status in UNRESOLVED and ans.get("ref"):
            if not o.provider_ref: o.provider_ref, o.pay_url = ans["ref"], ans.get("url")
            o.status = "created" if o.pay_url else "unknown"
    elif o.status == "created" and st == "dead": o.status = "expired"; audit(db, by, "order.expired", o.id); _over(db, o)
    elif o.status in UNRESOLVED and (st == "dead" or M.now_ms() - o.at >= ABSENT_MS):
        o.status = "failed"; audit(db, by, "order.failed", f"{o.id} gateway: {st}"); _over(db, o)
    db.flush(); return o

def _over(db: Session, o: M.Order) -> None:
    from .pay_notices import tell; tell(db, o, "over")

def check(db: Session, oid: str, by: str, by_order: bool = False) -> tuple[M.Order | None, dict]:
    o = db.get(M.Order, oid)
    if not o: return None, {"state": "absent"}
    by_order = by_order or (o.status == "created" and M.now_ms() - o.at > link_ttl_ms(db))   # past its end the question is also whether the link is dead
    db.commit()             # no transaction is open while the gateway is asked
    before = o.status
    ans = ask(db, o, by_order=by_order, free=True); db.rollback()
    o = apply(db, oid, ans, by)
    if o.status != before: audit(db, by, "order.rechecked", f"{oid} {before} -> {o.status}")
    db.commit(); return o, ans

def live_on(db: Session) -> bool:
    """Automatic and customer-started gateway checks of LIVE orders: off until the owner switches them on."""
    r = db.get(M.KV, ("money", "recheckLive"), populate_existing=True); return bool(r and isinstance(r.value, dict) and r.value.get("on") is True)

def may_ask(db: Session, o: M.Order) -> bool:
    """Is a gateway call allowed for this order without a staff member asking? Needs a key, and the owner's switch when either side is live."""
    from .routes_integrations import get_config
    from .providers.adapters import ADAPTERS
    cfg = get_config(db, o.provider) if o.provider in ADAPTERS else None
    if not cfg or (o.provider_ref or "").startswith("sbx_"): return False
    live_key = cfg.get("mode") == "live" or str(cfg.get("keyId") or "").startswith("rzp_live_")  # the typed mode can be wrong; the key can't
    return live_on(db) or (o.test_mode and not live_key)

def label(o: M.Order) -> str:
    from .routes_my_orders import LABEL
    return f"{LABEL.get(o.kind, o.kind)}, {o.amount / 100:,.2f} {o.currency}"

def sweep(db: Session, limit: int = 25) -> dict:
    """Re-check unresolved orders with growing waits; after the last one finance is alerted and the order stays as it is."""
    from .money_limits import get as limit_of
    out = {"checked": 0, "resolved": 0, "gaveUp": 0}; now = M.now_ms(); ttl = link_ttl_ms(db); waits = BACKOFF_MS[:max(1, limit_of(db, "recheckTimes"))]      # how often: the admin's number under Times and limits
    for oid, at, was in db.execute(select(M.Order.id, M.Order.at, M.Order.status).where(or_(
            M.Order.status.in_(UNRESOLVED),  # plus links past their expiry: expired only once the gateway says so
            and_(M.Order.status == "created", M.Order.at < now - ttl - GRACE_MS, M.Order.at > now - 14 * ttl,
                 M.Order.provider_ref.is_not(None), ~M.Order.provider_ref.like("sbx\\_%"), ~M.Order.note.startswith("demo"))))
            .order_by(M.Order.at)).all():
        if out["checked"] >= limit: break
        k = db.get(M.KV, (NS, oid), populate_existing=True); v = dict(k.value) if k else {}
        n = v.get("tries", 0)
        if n > len(waits) or now < v.get("next", at + GRACE_MS): continue
        o = db.get(M.Order, oid, populate_existing=True)
        if not may_ask(db, o):   # no call, no try used up: finance is told instead, once
            if o.status in UNRESOLVED and now - at > ABSENT_MS: alert(db, o, "unresolved, and automatic checks are off (no key, or live checks not switched on)"); db.commit()
            continue
        out["checked"] += 1
        try: o, _ = check(db, oid, "job:payorders", by_order=was == "created")
        except Exception: log.exception("order %s check failed", oid); db.rollback(); o = db.get(M.Order, oid, populate_existing=True)
        if not o or o.status not in OPEN or (was != "created" and o.status == "created"): out["resolved"] += 1; continue
        if n >= len(waits): out["gaveUp"] += 1; o.status in UNRESOLVED and alert(db, o, "still unresolved after the last automatic check"); nxt = 0
        else: nxt = M.now_ms() + waits[n]
        k = db.get(M.KV, (NS, oid), populate_existing=True)
        db.merge(M.KV(ns=NS, key=oid, value={**(k.value if k else {}), "tries": n + 1, "next": nxt})); db.commit()
    db.rollback(); return out

EARLY_MS = [3 * 60_000, 10 * 60_000, 30 * 60_000, 90 * 60_000]      # after the order was made

def early(db: Session, limit: int = 40) -> int:
    """Paid, but nobody told us: the browser was closed and no signed message came (none set up, or lost). A page that is still open is asked about four times."""
    now = M.now_ms(); n = 0
    rows = db.execute(select(M.Order.id, M.Order.at).where(M.Order.status == "created", M.Order.at.between(now - EARLY_MS[-1] - 30 * 60_000, now - EARLY_MS[0]), M.Order.provider_ref.is_not(None),
                                                           ~M.Order.provider_ref.like("sbx\\_%"), ~M.Order.note.startswith("demo")).order_by(M.Order.at.desc()).limit(2000)).all()
    done = {k.key: k.value.get("early", 0) for k in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_([i for i, _ in rows])))} if rows else {}
    for oid, at in rows:
        if n >= limit: break
        step = sum(now - at >= x for x in EARLY_MS)
        if done.get(oid, 0) >= step: continue
        o = db.get(M.Order, oid, populate_existing=True)
        if not o or not may_ask(db, o): continue
        n += 1
        try: check(db, oid, "job:payearly")
        except Exception: log.exception("order %s early check failed", oid); db.rollback()
        k = db.get(M.KV, (NS, oid), populate_existing=True)
        db.merge(M.KV(ns=NS, key=oid, value={**(k.value if k else {}), "early": step})); db.commit()
    db.rollback(); return n

def loop(stop: threading.Event, every_sec: int = 60):
    from .db import SessionLocal
    while not stop.wait(every_sec):
        db = SessionLocal()
        try:
            from .makerchecker import alert_stuck
            alert_stuck(db)
        except Exception: log.exception("approval check failed"); db.rollback()
        try: early(db)
        except Exception: log.exception("early order check failed"); db.rollback()
        try: sweep(db)
        except Exception: log.exception("order sweep failed"); db.rollback()
        try:
            from .pay_direct import close_old
            close_old(db)
        except Exception: log.exception("closing old own-UPI payments failed"); db.rollback()
        try:
            from .pay_notices import send_due
            send_due(db)
        except Exception: log.exception("payment mails failed"); db.rollback()
        finally: db.close()


# ---------------------------------------------------------------- status history (owner payment spec §4, vl5 22 Dec)
# Every change of an order's status is written down, append-only, with the change it was and whether the move is an allowed one.
# Nothing is refused here (the callers keep their own rules); a move outside ALLOWED is kept with "unexpected" and shows in the
# daily control check (GET /admin/money/order-history/unexpected). KV ns "orderhist", one row per order: {"steps": [...]}.
ALLOWED = {
    None: {"creating", "created"},
    "creating": {"created", "unknown", "failed"},
    "created": {"paid", "failed", "expired", "voided", "unknown", "cancelled"},
    "unknown": {"created", "paid", "failed", "expired"},
    "failed": {"paid"}, "expired": {"paid", "voided"},      # voided: another amount came late to our own UPI ID
    "paid": {"refunded", "partially_refunded", "chargeback", "disputed"},
    "partially_refunded": {"refunded", "chargeback", "disputed"},
    "disputed": {"paid", "chargeback", "refunded"},
    "chargeback": {"paid"}, "voided": set(), "refunded": set(), "cancelled": set(),
}
HIST = "orderhist"
ODD = "orderodd"      # one row for each order with a move outside ALLOWED, so the daily check finds the few without reading every order

def allowed(was: str | None, now: str) -> bool:
    return now in ALLOWED.get(was, set())

def _note_changes(session, flush_context, instances=None) -> None:
    from sqlalchemy import inspect as _insp
    for o in list(session.new) + list(session.dirty):
        if not isinstance(o, M.Order): continue
        h = _insp(o).attrs.status.history
        if not h.has_changes() and o not in session.new: continue
        was = h.deleted[0] if h.deleted else None; now = o.status
        if was == now: continue
        session.info.setdefault("order_steps", []).append((o, was, now))      # the id of a new order is set by the flush

def _write_steps(session, flush_context) -> None:
    steps = session.info.pop("order_steps", None)
    if not steps: return
    from sqlalchemy.dialects.postgresql import insert as pg_insert
    t = M.KV.__table__; now = M.now_ms()
    for o, was, st in steps:
        oid = o.id
        if not oid: continue
        step = {"from": was, "to": st, "at": now, **({} if allowed(was, st) else {"unexpected": True})}
        session.execute(pg_insert(t).values(ns=HIST, key=oid, value={"steps": []}).on_conflict_do_nothing(index_elements=[t.c.ns, t.c.key]))
        if "unexpected" in step: session.execute(pg_insert(t).values(ns=ODD, key=oid, value={"at": now}).on_conflict_do_update(index_elements=[t.c.ns, t.c.key], set_={"value": {"at": now}}))
        cur = session.execute(select(t.c.value).where(t.c.ns == HIST, t.c.key == oid).with_for_update()).scalar() or {}
        session.execute(t.update().where(t.c.ns == HIST, t.c.key == oid).values(value={"steps": [*(cur.get("steps") or []), step][-200:]}))

def history(db: Session, oid: str) -> list[dict]:
    r = db.get(M.KV, (HIST, oid)); return list((r.value or {}).get("steps", [])) if r else []

def odd_moves(db: Session, since: int = 0, most: int = 500) -> list[dict]:
    """The moves outside ALLOWED, newest first."""
    at = cast(M.KV.value["at"].as_string(), BigInteger); ids = list(db.scalars(select(M.KV.key).where(M.KV.ns == ODD, at > since).order_by(at.desc()).limit(most)))
    out = [{"orderId": r.key, **x} for r in db.scalars(select(M.KV).where(M.KV.ns == HIST, M.KV.key.in_(ids))) for x in (r.value or {}).get("steps", []) if x.get("unexpected") and x.get("at", 0) > since]
    return sorted(out, key=lambda x: -x["at"])[:most]

from sqlalchemy import event as _event  # noqa: E402
from sqlalchemy.orm import Session as _S  # noqa: E402
_event.listen(_S, "before_flush", _note_changes)
_event.listen(_S, "after_flush", _write_steps)
