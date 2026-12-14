"""R169 section 11 (vibeloop7): business notifications with consent, on the existing Notice rows + push (no second store).

biz_update  a verified business posted a Buzz update (news, offer, event): its followers who said yes are told.
            Switch features.bizNotifyUpdates (OFF). Consent: settings.activity.biz_update must be true (marketing starts off).
            Only to known adults (adult.is_known_adult: unknown age gets nothing), never blocked either way, suspended people or the business's own people;
            the first update of the day per business is told (kv lock on (business, day)). The post only queues; send_due fans out in the background, all followers, paged.
biz_reply   a business replied to your enquiry. Switch features.bizNotifyReply (OFF; when off the older in-app "system" notice stays).
            The person turns it off in the same notification types list.
Push then goes through push._send: quiet hours, pause, hourly budget, per-category and per-type switches all apply.
No SMS, no email."""
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("bizNotifyUpdates", False); META["bizNotifyUpdates"] = ("business", "vibeloop7", "normal", [])
BASE["features"].setdefault("bizNotifyReply", False); META["bizNotifyReply"] = ("business", "vibeloop7", "normal", [])
BASE["features"].setdefault("bizNotifyOrders", False); META["bizNotifyOrders"] = ("business", "vibeloop7", "normal", [])
CONSENT = {"biz_update"}      # marketing: on only when the person said yes
DAY = 86_400_000
ROUTE = "CompanyPage"     # the app screen, params {id}


def _on(db: Session, u: M.User | None, key: str) -> bool:
    from .realtime import feature
    return feature(db, u, key) is True


def consented(u: M.User, kind: str) -> bool:
    v = ((u.settings or {}).get("activity") or {}).get(kind)
    return v is True if kind in CONSENT else v is not False


QUEUE, DAYLOCK, PAGE = "biz_notify_q", "biz_notify_day", 500


def update_posted(db: Session, author: M.User, adv, v: dict) -> bool:
    """Called in the Buzz post request: only queues (one row). The fan-out runs in the background (send_due, from the schedule loop)."""
    if not _on(db, author, "bizNotifyUpdates"): return False
    db.add(M.KV(ns=QUEUE, key=f"{adv.id}:{v['id']}", value={"orgId": adv.id, "by": author.id, "updateId": v["id"], "kind": v.get("kind", "news"), "text": v.get("text") or "", "at": M.now_ms()}))
    return True


def fan_out(db: Session, q: dict) -> int:
    """Every follower who said yes, page by page in follow order (no cap). Batched: a few queries per page of PAGE people."""
    from . import models_ads as A
    from .adult import is_known_adult
    from .kvutil import kv_lock
    from .v2common import blocked_with
    from .routes_org import _org
    adv = db.get(A.Advertiser, q["orgId"])
    if not adv: return 0
    day = M.now_ms() // DAY
    lock = kv_lock(db, DAYLOCK, f"{adv.id}:{day}", {})      # (business, day), row-locked: two posts at once can't both send
    if lock.value.get("sent") not in (None, q["updateId"]): db.commit(); return 0      # one a day per business: the first update of the day is the one told
    lock.value = {"sent": q["updateId"], "at": M.now_ms()}      # the same update again (a retry after a crash) carries on: the told-today check skips who already has it
    staff = {adv.owner_id, *(_org(db, adv.id).get("members") or {})}
    since, n, after = M.now_ms() - DAY, 0, None
    while True:
        qy = select(M.Edge.user_id, M.Edge.at).where(M.Edge.kind == "bizfollow", M.Edge.target == adv.id)
        if after is not None: qy = qy.where((M.Edge.at > after[0]) | ((M.Edge.at == after[0]) & (M.Edge.user_id > after[1])))
        rows = db.execute(qy.order_by(M.Edge.at, M.Edge.user_id).limit(PAGE)).all()
        if not rows: break
        after = (rows[-1].at, rows[-1].user_id)
        ids = {r.user_id for r in rows} - staff
        users = [t for t in db.scalars(select(M.User).where(M.User.id.in_(ids), M.User.suspended == False)) if consented(t, "biz_update") and is_known_adult(t)]  # noqa: E712
        ids = {t.id for t in users}
        ids -= blocked_with(db, adv.owner_id, ids) | blocked_with(db, q["by"], ids)
        ids -= set(db.scalars(select(M.Notice.user_id).where(M.Notice.user_id.in_(ids), M.Notice.kind == "biz_update", M.Notice.at > since,
                                                             M.Notice.params["orgId"].as_string() == adv.id))) if ids else set()
        for fid in ids:
            db.add(M.Notice(user_id=fid, module="social", kind="biz_update", title=f"{adv.business_name}: {q.get('kind', 'news')}"[:200],
                            body=q["text"][:300], route=ROUTE, params={"id": adv.id, "orgId": adv.id, "updateId": q["updateId"]}))
        n += len(ids); db.commit()                              # a page at a time; the day lock is already taken
        lock = kv_lock(db, DAYLOCK, f"{adv.id}:{day}", {})
        if len(rows) < PAGE: break
    db.commit(); return n


def send_due(db: Session) -> int:
    """Background job (routes_schedule.schedule_loop): every queued update; its row is removed only after fan_out returns, so a crash
    part-way is tried again. A rerun is safe: the day lock lets the same update carry on, and the told-today check skips who already has it."""
    n = 0
    for r in list(db.scalars(select(M.KV).where(M.KV.ns == QUEUE).limit(50))):
        q, key = dict(r.value or {}), r.key
        n += fan_out(db, q)
        if done := db.get(M.KV, (QUEUE, key)): db.delete(done)
        db.commit()
    old = M.now_ms() // DAY - 2
    for r in list(db.scalars(select(M.KV).where(M.KV.ns == DAYLOCK).limit(500))):
        try:
            if int(r.key.rsplit(":", 1)[1]) < old: db.delete(r)
        except ValueError: db.delete(r)
    db.commit(); return n


def enquiry_replied(db: Session, adv, to_id: str, subject: str, text: str = "") -> bool:
    """True when this module told the person (else the caller keeps its older notice)."""
    t = db.get(M.User, to_id)
    if not t or not _on(db, t, "bizNotifyReply"): return False
    from .v2common import blocked_between
    if t.suspended or blocked_between(db, adv.owner_id, to_id) or not consented(t, "biz_reply"): return True   # handled: nothing is sent
    db.add(M.Notice(user_id=to_id, module="social", kind="biz_reply", title=f"{adv.business_name} replied to your enquiry"[:200],
                    body=text or subject[:120], **({"route": "CompanyEnquiry", "params": {"id": adv.id, "name": adv.business_name}} if text else {"route": ROUTE, "params": {"id": adv.id, "orgId": adv.id}})))
    return True


# ---------- orders in chat (vibeloop3's KV "bizorder" {id, shop, buyer, conv, items, total, status, at}; it calls order_event after each commit) ----------
ORDER_WORDS = {"new": ("New order", "Open the chat to see it"), "accepted": ("{shop} accepted your order", ""), "ready": ("Your order from {shop} is ready", ""),
               "done": ("Your order from {shop} is complete", ""), "cancelled": ("Order cancelled", "{who} cancelled the order")}


def order_event(db: Session, event: str, shop_id: str, buyer_id: str, order_id: str) -> int:
    """Never raises: a notice that fails must not break an order. Returns how many were told.
    new -> the shop (owner and its admins); accepted/ready/done -> the buyer; cancelled -> the other side (both when it isn't known who)."""
    try:
        with db.begin_nested():      # a SAVEPOINT: a failure here undoes only these notices; the caller's transaction is left for the caller to commit
            return _order_event(db, event, shop_id, buyer_id, order_id)
    except Exception:
        import logging; logging.getLogger("vibeloop").exception("order notice failed"); return 0


def _order_event(db: Session, event: str, shop_id: str, buyer_id: str, order_id: str) -> int:
    from .v2common import blocked_between
    if event not in ORDER_WORDS: return 0
    shop, buyer = db.get(M.User, shop_id), db.get(M.User, buyer_id)
    if not shop or not buyer or not _on(db, buyer, "bizNotifyOrders") or blocked_between(db, shop_id, buyer_id): return 0
    row = db.get(M.KV, ("bizorder", order_id)); v = (row.value if row else None) or {}
    by = v.get("cancelledBy") or v.get("by")
    if event == "new": to = [shop_id]
    elif event == "cancelled": to = [shop_id] if by == buyer_id else [buyer_id] if by == shop_id else [shop_id, buyer_id]
    else: to = [buyer_id]
    if shop_id in to:      # the shop's admins see orders too (the same people who see enquiries)
        from . import models_ads as A
        from .routes_org import _org
        adv = db.scalar(select(A.Advertiser).where(A.Advertiser.owner_id == shop_id).limit(1))
        if adv: to += [k for k, m in (_org(db, adv.id).get("members") or {}).items() if (m or {}).get("role") == "admin" and k != buyer_id]
    name = shop.name or shop.handle or "The shop"
    n = 0
    for uid in dict.fromkeys(to):
        t = db.get(M.User, uid)
        if not t or t.suspended or not consented(t, "biz_order"): continue
        if uid != shop_id and uid != buyer_id and blocked_between(db, uid, buyer_id): continue
        title, body = ORDER_WORDS[event]
        who = "The shop" if by == shop_id else "The customer" if by == buyer_id else "Someone"
        params = {"orderId": order_id, **({"convId": v["conv"], "id": v["conv"]} if v.get("conv") else {})}
        db.add(M.Notice(user_id=uid, module="chat", kind="biz_order", title=title.format(shop=name)[:200], body=body.format(who=who)[:200],
                        route="ChatRoom" if v.get("conv") else None, params=params))
        n += 1
    return n      # no commit: the caller commits; the after-commit hook then pushes
