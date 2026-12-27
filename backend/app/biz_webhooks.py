"""L277 outbound signed webhooks for businesses (features.bizWebhooks, OFF).

The business owner (biz_access: "owner" only, it holds a secret) sets one https address that LoopVib calls when something happens:
  GET  /business/webhook            {url, on, events, secretHint, log}       the last 50 deliveries
  PUT  /business/webhook            {url, on, events}                          audited; a public https address only
  POST /business/webhook/secret     a new signing secret, shown ONCE (the old one stops at once); kept encrypted
  POST /business/webhook/test       queues a "ping"
Staff (App settings right): GET /admin/biz-api/hooks: who has messages that wait or were given up; POST /admin/biz-api/hooks/{org}/again {reason} sends the given-up ones once more.
Events: lead.created {leadId, campaignId, creativeId, at}. The body never carries the person's answers: the business reads the lead
through the Ads Manager (or its export), where access, step-up and the leaving rules already apply.
Signature: header X-VibeLoop-Signature: t=<unix seconds>,v1=<hex HMAC-SHA256(secret, "<t>.<raw body>")>; X-VibeLoop-Event, X-VibeLoop-Delivery.
Delivery (routes_schedule loop → send_due): the address is resolved and checked at connect time (link_preview.CheckedBackend: public
addresses only, ports 80/443, the checked number is the one connected), no redirects followed, 5 s, 2xx = delivered. Otherwise tried again
after 1 min, 5 min, 30 min, 2 h, 6 h; then given up. Each row is leased while it is sent, so two workers never send it twice.
Nothing is sent while the switch is off, the hook is off or has no secret."""
import hashlib, hmac, json, secrets, time
from urllib.parse import urlsplit
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["business-webhooks"])
NS, QNS, LOGNS = "biz_webhook", "biz_webhook_q", "biz_webhook_log"
EVENTS = ("lead.created", "message.sent", "consent.yes", "consent.stopped",      # these three: biz_api (bizApiEvents)
          "shop.order.placed", "shop.order.moved", "shop.stock.low")      # the shop (features.shop): ids, numbers and states, never the buyer
BACKOFF = (60, 300, 1800, 7200, 21600)      # seconds before try 2…6
LEASE = 60
GIVEN = 2_100_000_000      # "next" of a given-up row: never due; kept KEEP seconds so staff can send it once more
KEEP, KEPT = 14 * 86400, 200      # and at most so many of one business
BUDGET_S, PER_ADV = 15.0, 5      # per round of the shared schedule loop: one slow host never holds the other jobs (vibeloop4)


def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "bizWebhooks") is True


def _cfg(db: Session, adv_id: str) -> dict:
    r = db.get(M.KV, (NS, adv_id)); return dict(r.value) if r and isinstance(r.value, dict) else {}


def _url_problem(url: str) -> str | None:
    try: u = urlsplit(url)
    except ValueError: return "That address isn't valid"
    if u.scheme != "https" or not u.hostname or u.username or u.password: return "Use a plain https address"
    if u.port not in (None, 443): return "Use the standard https port"
    from .link_preview import resolve, Refused
    try: resolve(u.hostname, 443)
    except Refused as e: return f"That address can't be used ({e})"
    return None


def enqueue(db: Session, adv_id: str, event: str, data: dict) -> None:
    """Called inside the caller's transaction (no commit): a row to send, only when the hook is on for this event."""
    if not on(db): return
    c = _cfg(db, adv_id)
    if not (c.get("on") and c.get("url") and c.get("secret") and event in (c.get("events") or EVENTS)): return
    did = "dlv_" + secrets.token_hex(8)
    db.add(M.KV(ns=QNS, key=did, value={"adv": adv_id, "event": event, "data": data, "tries": 0, "next": int(time.time()), "at": int(time.time())}))


def sign(secret: str, t: int, body: bytes) -> str:
    return f"t={t},v1=" + hmac.new(secret.encode(), f"{t}.".encode() + body, hashlib.sha256).hexdigest()


def _post(url: str, headers: dict, body: bytes) -> int:
    import httpcore
    from .link_preview import CheckedBackend
    with httpcore.ConnectionPool(network_backend=CheckedBackend(), retries=0, max_connections=1) as pool:
        r = pool.request("POST", url, headers=list(headers.items()), content=body, extensions={"timeout": {"connect": 5, "read": 5, "write": 5, "pool": 5}})
        return r.status      # a redirect is not followed: it counts as not delivered


def _log(db: Session, adv_id: str, row: dict) -> None:
    from .kvutil import kv_lock
    k = kv_lock(db, LOGNS, adv_id, {"items": []}); items = list((k.value or {}).get("items") or [])
    k.value = {"items": ([row] + items)[:50]}


def send_due(db: Session, post=None, now: int | None = None, budget_s: float = BUDGET_S) -> int:
    """Background job: rows that are due, one at a time, leased so no two workers send it; stops after budget_s of wall time and takes at
    most PER_ADV rows of one business per round (the rest wait for the next round). Returns how many were delivered."""
    if not on(db): return 0
    from .crypto_store import decrypt
    post = post or _post; n = 0; start = time.monotonic(); per: dict[str, int] = {}
    db.execute(delete(M.KV).where(M.KV.ns == QNS, M.KV.value["next"].as_integer() == GIVEN, M.KV.value["given"].as_integer() < (now or int(time.time())) - KEEP)); db.commit()
    for _ in range(100):
        if time.monotonic() - start >= budget_s: break
        t0 = now or int(time.time()); full = [k for k, x in per.items() if x >= PER_ADV]
        row = db.scalars(select(M.KV).where(M.KV.ns == QNS, M.KV.value["next"].as_integer() <= t0, M.KV.value["adv"].as_string().not_in(full or [""])).order_by(M.KV.key).limit(1).with_for_update(skip_locked=True)).first()
        if not row: break
        v = dict(row.value); per[v["adv"]] = per.get(v["adv"], 0) + 1; v["next"] = t0 + LEASE; row.value = v; db.commit()      # leased: nobody else takes it while it is sent
        c = _cfg(db, v["adv"]); secret = decrypt(c.get("secret")) if c.get("secret") else None
        if not (c.get("on") and c.get("url") and secret):
            db.delete(db.get(M.KV, (QNS, row.key))); _log(db, v["adv"], {"id": row.key, "event": v["event"], "at": t0, "result": "dropped: the webhook is off"}); db.commit(); continue
        body = json.dumps({"id": row.key, "event": v["event"], "createdAt": v["at"], "data": v["data"]}, separators=(",", ":")).encode()
        hdr = {"Content-Type": "application/json", "User-Agent": "VibeLoop-Webhooks/1", "X-VibeLoop-Event": v["event"], "X-VibeLoop-Delivery": row.key, "X-VibeLoop-Signature": sign(secret, t0, body)}
        try: code = post(c["url"], hdr, body); why = str(code)
        except Exception as e: code, why = 0, type(e).__name__
        r = db.get(M.KV, (QNS, row.key))
        if 200 <= code < 300:
            if r: db.delete(r)
            _log(db, v["adv"], {"id": row.key, "event": v["event"], "at": t0, "try": v["tries"] + 1, "result": f"delivered ({why})"}); n += 1
        elif v["tries"] + 1 >= len(BACKOFF) + 1:
            if r: r.value = {**v, "tries": v["tries"] + 1, "next": GIVEN, "given": t0, "why": why}
            db.flush()
            for old in _given(db, v["adv"])[KEPT:]: db.delete(old)
            _log(db, v["adv"], {"id": row.key, "event": v["event"], "at": t0, "try": v["tries"] + 1, "result": f"given up ({why})"})
        else:
            if r: r.value = {**v, "tries": v["tries"] + 1, "next": t0 + BACKOFF[v["tries"]]}
            _log(db, v["adv"], {"id": row.key, "event": v["event"], "at": t0, "try": v["tries"] + 1, "result": f"failed ({why}), tried again later"})
        db.commit()
    return n


def _given(db: Session, adv_id: str):
    return db.scalars(select(M.KV).where(M.KV.ns == QNS, M.KV.value["adv"].as_string() == adv_id, M.KV.value["next"].as_integer() == GIVEN).order_by(M.KV.value["given"].as_integer().desc(), M.KV.key)).all()


def _mine(db: Session, u: M.User):
    if not on(db): raise HTTPException(404, "Not found")
    from .routes_advertisers import my_adv
    return my_adv(db, u)


class HookIn(BaseModel):
    url: str = Field(default="", max_length=300); on: bool = False; events: list[str] = Field(default_factory=lambda: list(EVENTS), max_length=10)


@router.get("/business/webhook")
def get_hook(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = _mine(db, u); c = _cfg(db, a.id); r = db.get(M.KV, (LOGNS, a.id))
    return {"url": c.get("url", ""), "on": bool(c.get("on")), "events": c.get("events") or list(EVENTS), "hasSecret": bool(c.get("secret")),
            "secretHint": c.get("hint"), "allEvents": list(EVENTS), "log": ((r.value or {}).get("items") or []) if r else []}


@router.put("/business/webhook")
def put_hook(b: HookIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = _mine(db, u); c = _cfg(db, a.id); url = b.url.strip()
    if any(e not in EVENTS for e in b.events): raise HTTPException(400, "events: " + ", ".join(EVENTS))
    if url and (why := _url_problem(url)): raise HTTPException(400, why)
    if b.on and not url: raise HTTPException(400, "Add the address first")
    if b.on and not c.get("secret"): raise HTTPException(400, "Make a signing secret first")
    c.update({"url": url, "on": b.on, "events": sorted(set(b.events))})
    db.merge(M.KV(ns=NS, key=a.id, value=c)); audit(db, u.handle, "business.webhook", f"{a.id} on={b.on} host={urlsplit(url).hostname if url else '-'}"); db.commit()
    return get_hook(u, db)


@router.post("/business/webhook/secret")
def new_secret(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = _mine(db, u); c = _cfg(db, a.id)
    from .crypto_store import encrypt
    s = "whsec_" + secrets.token_urlsafe(32); c.update({"secret": encrypt(s), "hint": s[-4:]})
    db.merge(M.KV(ns=NS, key=a.id, value=c)); audit(db, u.handle, "business.webhook_secret", f"{a.id} new secret …{s[-4:]}"); db.commit()
    return {"secret": s, "note": "Shown once. Keep it on your server; the old one no longer signs."}


@router.post("/business/webhook/test")
def test_hook(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = _mine(db, u); c = _cfg(db, a.id)
    if not (c.get("on") and c.get("url") and c.get("secret")): raise HTTPException(400, "Switch the webhook on first")
    if db.scalar(select(M.KV.key).where(M.KV.ns == QNS, M.KV.value["adv"].as_string() == a.id, M.KV.value["event"].as_string() == "ping").limit(1)):
        raise HTTPException(429, "A test is already on its way")      # one queued ping at a time (vibeloop4 LOW)
    db.add(M.KV(ns=QNS, key="dlv_" + secrets.token_hex(8), value={"adv": a.id, "event": "ping", "data": {}, "tries": 0, "next": int(time.time()), "at": int(time.time())}))
    db.commit(); return {"queued": True}


# ---------- staff: what does not arrive ----------
class AgainIn(BaseModel): reason: str = Field(min_length=5, max_length=200)

@router.get("/admin/biz-api/hooks")
def staff_hooks(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    """Businesses with messages that wait for another try or were given up. No address and no content: only the host, numbers and the last reason."""
    if not on(db): raise HTTPException(404, "Not found")
    from .models_ads import Advertiser
    adv, nxt = M.KV.value["adv"].as_string(), M.KV.value["next"].as_integer(); out = []
    q = select(adv, func.count().filter(nxt < GIVEN), gone := func.count().filter(nxt == GIVEN), func.max(M.KV.value["given"].as_integer())).where(M.KV.ns == QNS).group_by(adv).order_by(gone.desc(), adv).limit(200)
    for oid, wait, bad, last in db.execute(q).all():
        o = db.get(Advertiser, oid); c = _cfg(db, oid)
        out.append({"org": oid, "name": o.business_name if o else "Left LoopVib", "host": urlsplit(c.get("url") or "").hostname or "", "on": bool(c.get("on")), "waiting": wait, "given": bad,
                    "lastAt": last * 1000 if last else None, "why": _given(db, oid)[0].value.get("why") if bad else None})
    return {"items": out, "keptDays": KEEP // 86400}

@router.post("/admin/biz-api/hooks/{oid}/again")
def staff_again(oid: str, b: AgainIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not found")
    if not _cfg(db, oid).get("on"): raise HTTPException(409, "This business has switched its address off")
    rows = _given(db, oid); now = int(time.time())
    if not rows: raise HTTPException(409, "Nothing was given up here")
    for r in rows: r.value = {**{k: x for k, x in r.value.items() if k not in ("given", "why")}, "tries": 0, "next": now}
    audit(db, a.handle, "bizapi.hooks_again", f"{oid}: {len(rows)} ({b.reason})"); db.commit(); return {"org": oid, "again": len(rows)}
