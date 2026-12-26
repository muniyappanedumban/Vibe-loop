"""Business Messaging API (owner OK 15 Dec 2026, preview LoopVib-business-api-preview.html, all 11 boards). features.bizApi, OFF, plus one per part.

Keys that LoopVib gives to a checked business, so its own systems (shop, booking, billing) can message customers in LoopVib.
The opposite direction of routes_integrations (which keeps LoopVib's own provider keys); the two never share a table or a route.

  Business panel (owner of the business):  GET /business/api · GET /business/api/logs (newest 100 calls, 30 days) · POST /business/api/keys · PUT|DELETE /business/api/keys/{id} · POST .../rotate
                                           POST /business/api/templates · DELETE /business/api/templates/{id}
  API (Bearer lvb_..., also under /v1):  POST /business-api/messages (Idempotency-Key) · GET .../messages/{id} · GET .../templates · GET .../webhook
  Customer:                                POST /biz-api/{org}/allow|stop|report · GET /biz-api/label/{uid} · GET/PUT /me/biz-api · PUT /me/biz-api/{org}
  Admin:                                   GET /admin/biz-api · PUT /admin/biz-api/settings · PUT /admin/biz-api/org/{id} · POST .../kill
                                           POST /admin/biz-api/templates/{id} · DELETE /admin/biz-api/reports/{key}

Rules: a business may message only a person who said yes or wrote to it first, and never one who said stop; one person per call, no lists.
Outside 24 hours since the person last wrote, only an approved template (rule24h, admin, default on). Keys are kept as a SHA-256 hash and shown once;
rotate keeps the old key for 24 hours; revoke and the admin's kill stop it at once. Optional IP allow-list per key. Test keys reach only the
business's own people and are not billed. Every yes and stop is kept with time and source (biz_api_consent_log). Webhooks reuse biz_webhooks
(HMAC-SHA256 over "<t>.<body>", the time inside the signature for replay checks). Prices are admin settings; none is filled in."""
import hashlib, hmac, ipaddress, secrets
from typing import Literal
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field
from sqlalchemy import JSON, BigInteger, Boolean, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column
from . import models as M, models_ads as A
from .config_resolver import BASE
from .db import Base, get_db
from .feature_registry import META
from .loopvib_business import MASTER
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

NAME = "bizApi"
PARTS = {"bizApiTemplates": "message templates", "bizApiEvents": "webhook events for messages", "bizApiSandbox": "test keys", "bizApiPeople": "customer controls and the Business label", "bizApiMonthPlan": "the monthly plan is taken from the wallet"}
BASE["features"].setdefault(NAME, False); META[NAME] = ("business", "vibeloop4", "normal", [MASTER])
for _k in PARTS: BASE["features"].setdefault(_k, False); META[_k] = ("business", "vibeloop4", "normal", [NAME])
router = APIRouter(tags=["business-api"])
READ = perm("config"); WRITE = perm("config")
SCOPES = ("send", "templates", "status", "webhooks")
SHOP_RIGHTS = ("products.read", "products.write", "stock.write", "shop_orders.read", "shop_orders.write")      # shop_keys.py; they open nothing while features.shop is OFF
# What a key is for (owner 15 Dec): each one has its own admin switch, OFF until staff turn it on. Stored in the key's scopes as "p:<name>".
PURPOSES = ("otp", "alerts", "inbox", "offers", "signin", "payInChat", "raji", "places")
CFG, ORG_OFF, ME, COUNT, REPORTS = "bizapi_cfg", "bizapi_org", "bizapi_me", "bizapi_count", "bizapi_report"
DEFAULTS = {"rule24h": True, "verifiedOnly": True, "priceModel": "message", "msgPaise": None, "monthPaise": None, "perKeyDay": 2000, "perMinute": 60, "keysPerOrg": 10,
            "purposes": {p: False for p in PURPOSES}, "plansOff": [], "frozen": False, "slowReports": 3, "slowPerMinute": 5}
DAY_MS, IST_MS = 86_400_000, 19_800_000
EVENTS = ("message.sent", "consent.yes", "consent.stopped")


class BizApiKey(Base):
    __tablename__ = "biz_api_keys"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("bak"))
    org_id: Mapped[str] = mapped_column(ForeignKey("advertisers.id", ondelete="CASCADE")); name: Mapped[str] = mapped_column(String(60))
    prefix: Mapped[str] = mapped_column(String(20), unique=True); hash: Mapped[str] = mapped_column(String(64))
    scopes: Mapped[list] = mapped_column(JSON, default=list); ips: Mapped[list] = mapped_column(JSON, default=list)
    day_limit: Mapped[int] = mapped_column(Integer, default=1000); test: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms); last_used_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    ends_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)      # revoked (now) or rotated (now + 24 h)
    __table_args__ = (Index("ix_biz_api_keys_org", "org_id"),)


class BizApiTemplate(Base):
    __tablename__ = "biz_api_templates"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("bat"))
    org_id: Mapped[str] = mapped_column(ForeignKey("advertisers.id", ondelete="CASCADE")); name: Mapped[str] = mapped_column(String(60))
    lang: Mapped[str] = mapped_column(String(8), default="en"); kind: Mapped[str] = mapped_column(String(10), default="update"); text: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(8), default="new"); reason: Mapped[str] = mapped_column(String(200), default="")
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms); decided_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    __table_args__ = (UniqueConstraint("org_id", "name", "lang", name="uq_biz_api_templates_name"), Index("ix_biz_api_templates_status", "status", "at"))


class BizApiMessage(Base):
    __tablename__ = "biz_api_messages"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("bam"))
    org_id: Mapped[str] = mapped_column(ForeignKey("advertisers.id", ondelete="CASCADE")); key_id: Mapped[str] = mapped_column(String(40))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE")); msg_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    template: Mapped[str | None] = mapped_column(String(60), nullable=True); idem: Mapped[str | None] = mapped_column(String(80), nullable=True)
    test: Mapped[bool] = mapped_column(Boolean, default=False); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    __table_args__ = (UniqueConstraint("org_id", "idem", name="uq_biz_api_messages_idem"), Index("ix_biz_api_messages_org_at", "org_id", "at"), Index("ix_biz_api_messages_user", "user_id"))


class BizApiConsent(Base):
    """The person's current answer for one business: yes or stop."""
    __tablename__ = "biz_api_consents"
    org_id: Mapped[str] = mapped_column(ForeignKey("advertisers.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    state: Mapped[str] = mapped_column(String(6)); source: Mapped[str] = mapped_column(String(12)); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


class BizApiConsentLog(Base):
    """Every yes and stop, with time and source; never edited."""
    __tablename__ = "biz_api_consent_log"
    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    org_id: Mapped[str] = mapped_column(ForeignKey("advertisers.id", ondelete="CASCADE")); user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    action: Mapped[str] = mapped_column(String(6)); source: Mapped[str] = mapped_column(String(12)); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    __table_args__ = (Index("ix_biz_api_consent_log_user", "user_id", "at"),)


# ---------- settings and switches ----------
def cfg(db: Session) -> dict:
    r = db.get(M.KV, (CFG, "all")); v = r.value if r and isinstance(r.value, dict) else {}
    return {k: v.get(k, d) for k, d in DEFAULTS.items()}

def _feat(db: Session, u: M.User | None, key: str) -> bool:
    from .realtime import feature
    return feature(db, u, NAME) is True and (key == NAME or feature(db, u, key) is True)

def _need(db: Session, u: M.User | None, key: str = NAME):
    if not _feat(db, u, key): raise HTTPException(404, "Not available")

def org_allowed(db: Session, adv: A.Advertiser) -> bool:
    if (r := db.get(M.KV, (ORG_OFF, adv.id))) and (r.value or {}).get("off"): return False
    if (offp := cfg(db)["plansOff"]):
        from .routes_advertisers import advertiser_type
        if advertiser_type(db, adv) in offp: return False
    if cfg(db)["verifiedOnly"]:
        from .shop_vehicles import checked
        return checked(db, adv)
    from .business_page import CLOSED
    return adv.status not in CLOSED

def _day(ms: int | None = None) -> int: return ((ms or M.now_ms()) + IST_MS) // DAY_MS

def _hash(key: str) -> str: return hashlib.sha256(key.encode()).hexdigest()


# ---------- the business panel ----------
def _biz(db: Session, u: M.User, owner: bool = False) -> A.Advertiser:
    _need(db, u)
    from .business_more import _mine
    adv = _mine(db, u)
    if owner and adv.owner_id != u.id: raise HTTPException(403, "Only the business's owner can manage keys")
    if not org_allowed(db, adv): raise HTTPException(403, "Your business must be checked by our staff first")
    return adv

def key_view(k: BizApiKey) -> dict:
    now = M.now_ms(); state = "revoked" if k.ends_at and k.ends_at <= now else ("ending" if k.ends_at else "active")
    return {"id": k.id, "name": k.name, "last4": k.prefix[-4:], "scopes": [s for s in k.scopes if not s.startswith("p:")], "purposes": [s[2:] for s in k.scopes if s.startswith("p:")], "ips": k.ips, "dayLimit": k.day_limit, "test": k.test,
            "createdAt": k.created_at, "lastUsedAt": k.last_used_at, "endsAt": k.ends_at, "state": state}

def tpl_view(t: BizApiTemplate) -> dict:
    return {"id": t.id, "name": t.name, "lang": t.lang, "kind": t.kind, "text": t.text, "status": t.status, "reason": t.reason, "at": t.at}

def usage(db: Session, org_id: str) -> dict:
    today = _day(); start = today - 6
    rows = db.execute(select(BizApiMessage.at).where(BizApiMessage.org_id == org_id, BizApiMessage.test == False, BizApiMessage.at >= start * DAY_MS - IST_MS)).scalars().all()  # noqa: E712
    days = [0] * 7
    for at in rows: days[min(6, max(0, _day(at) - start))] += 1
    month0 = M.now_ms() - 30 * DAY_MS
    month = db.scalar(select(func.count()).select_from(BizApiMessage).where(BizApiMessage.org_id == org_id, BizApiMessage.test == False, BizApiMessage.at >= month0))  # noqa: E712
    return {"days": days, "month": month or 0}

@router.get("/business/api")
def panel(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    adv = _biz(db, u); c = cfg(db)
    keys = db.scalars(select(BizApiKey).where(BizApiKey.org_id == adv.id).order_by(BizApiKey.created_at.desc())).all()
    tpls = db.scalars(select(BizApiTemplate).where(BizApiTemplate.org_id == adv.id).order_by(BizApiTemplate.at.desc())).all() if _feat(db, u, "bizApiTemplates") else []
    return {"owner": adv.owner_id == u.id, "keys": [key_view(k) for k in keys], "templates": [tpl_view(t) for t in tpls], "usage": usage(db, adv.id),
            "rules": {"rule24h": c["rule24h"], "perMinute": c["perMinute"], "perKeyDay": c["perKeyDay"]},
            "plan": {"model": c["priceModel"], "msgPaise": c["msgPaise"], "monthPaise": c["monthPaise"]},
            "parts": {k: _feat(db, u, k) for k in PARTS}, "scopes": [*SCOPES, *(SHOP_RIGHTS if _feat(db, u, "shop") else ())], "purposes": [p for p in PURPOSES if c["purposes"].get(p)], "events": list(EVENTS)}

class KeyIn(BaseModel):
    name: str = Field(min_length=2, max_length=60); scopes: list[Literal[SCOPES + SHOP_RIGHTS]] = Field(min_length=1, max_length=9)
    purposes: list[Literal[PURPOSES]] = Field(default_factory=lambda: ["inbox"], min_length=1, max_length=8)
    dayLimit: int = Field(1000, ge=1, le=100_000); ips: list[str] = Field(default_factory=list, max_length=20); test: bool = False
class KeyEdit(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=60); dayLimit: int | None = Field(None, ge=1, le=100_000); ips: list[str] | None = Field(None, max_length=20)

def _ips(ips: list[str]) -> list[str]:
    out = []
    for x in ips:
        try: out.append(str(ipaddress.ip_network(x.strip(), strict=False)))
        except ValueError: raise HTTPException(400, f"Not an IP address or range: {x[:40]}")
    return out

def _new_key(db: Session, adv: A.Advertiser, u: M.User, name: str, scopes: list, day: int, ips: list, test: bool) -> tuple[BizApiKey, str]:
    raw = ("lvb_test_" if test else "lvb_live_") + secrets.token_urlsafe(32)
    k = BizApiKey(org_id=adv.id, name=name.strip(), prefix=raw[:20], hash=_hash(raw), scopes=sorted(set(scopes)), ips=ips, day_limit=min(day, cfg(db)["perKeyDay"]), test=test, created_by=u.id)
    db.add(k); db.flush(); return k, raw

@router.post("/business/api/keys")
def make_key(b: KeyIn, u: M.User = Depends(write_limit("trust_write")), db: Session = Depends(get_db)):
    adv = _biz(db, u, owner=True)
    if b.test: _need(db, u, "bizApiSandbox")
    live = db.scalar(select(func.count()).select_from(BizApiKey).where(BizApiKey.org_id == adv.id, (BizApiKey.ends_at.is_(None)) | (BizApiKey.ends_at > M.now_ms())))
    if (live or 0) >= cfg(db)["keysPerOrg"]: raise HTTPException(409, "Too many keys. Revoke one first.")
    k, raw = _new_key(db, adv, u, b.name, [*b.scopes, *("p:" + p for p in b.purposes)], b.dayLimit, _ips(b.ips), b.test)
    audit(db, u.handle, "bizapi.key.create", f"{adv.id} {k.id} {','.join(k.scopes)}"); db.commit()
    return {**key_view(k), "key": raw}      # the only time the full key is shown

def _own_key(db: Session, adv: A.Advertiser, kid: str) -> BizApiKey:
    k = db.get(BizApiKey, kid)
    if not k or k.org_id != adv.id: raise HTTPException(404, "Not found")
    return k

@router.put("/business/api/keys/{kid}")
def edit_key(kid: str, b: KeyEdit, u: M.User = Depends(write_limit("trust_write")), db: Session = Depends(get_db)):
    adv = _biz(db, u, owner=True); k = _own_key(db, adv, kid)
    if b.name is not None: k.name = b.name.strip()
    if b.dayLimit is not None: k.day_limit = min(b.dayLimit, cfg(db)["perKeyDay"])
    if b.ips is not None: k.ips = _ips(b.ips)
    audit(db, u.handle, "bizapi.key.edit", f"{adv.id} {k.id}"); db.commit(); return key_view(k)

@router.post("/business/api/keys/{kid}/rotate")
def rotate_key(kid: str, u: M.User = Depends(write_limit("trust_write")), db: Session = Depends(get_db)):
    adv = _biz(db, u, owner=True); k = _own_key(db, adv, kid)
    if k.ends_at: raise HTTPException(409, "This key is already ending")
    n, raw = _new_key(db, adv, u, k.name, k.scopes, k.day_limit, k.ips, k.test); k.ends_at = M.now_ms() + DAY_MS
    audit(db, u.handle, "bizapi.key.rotate", f"{adv.id} {k.id} -> {n.id}"); db.commit()
    return {**key_view(n), "key": raw, "oldEndsAt": k.ends_at}

@router.delete("/business/api/keys/{kid}")
def revoke_key(kid: str, u: M.User = Depends(write_limit("trust_write")), db: Session = Depends(get_db)):
    adv = _biz(db, u, owner=True); k = _own_key(db, adv, kid); k.ends_at = M.now_ms()
    audit(db, u.handle, "bizapi.key.revoke", f"{adv.id} {k.id}"); db.commit(); return key_view(k)

class TplIn(BaseModel):
    name: str = Field(min_length=2, max_length=60, pattern=r"^[a-z0-9_]+$"); lang: str = Field("en", min_length=2, max_length=8, pattern=r"^[a-z]{2}(-[A-Z]{2})?$")
    kind: Literal["update", "reminder"] = "update"; text: str = Field(min_length=3, max_length=1000)

@router.post("/business/api/templates")
def add_template(b: TplIn, u: M.User = Depends(write_limit("trust_write")), db: Session = Depends(get_db)):
    adv = _biz(db, u); _need(db, u, "bizApiTemplates")
    if db.scalar(select(BizApiTemplate.id).where(BizApiTemplate.org_id == adv.id, BizApiTemplate.name == b.name, BizApiTemplate.lang == b.lang)):
        raise HTTPException(409, "A template with this name and language exists")
    t = BizApiTemplate(org_id=adv.id, name=b.name, lang=b.lang, kind=b.kind, text=b.text.strip()); db.add(t); db.flush()
    audit(db, u.handle, "bizapi.template.add", f"{adv.id} {t.id} {t.name}"); db.commit(); return tpl_view(t)

@router.delete("/business/api/templates/{tid}")
def drop_template(tid: str, u: M.User = Depends(write_limit("trust_write")), db: Session = Depends(get_db)):
    adv = _biz(db, u); t = db.get(BizApiTemplate, tid)
    if not t or t.org_id != adv.id: raise HTTPException(404, "Not found")
    db.delete(t); audit(db, u.handle, "bizapi.template.remove", f"{adv.id} {tid}"); db.commit(); return {"ok": True}


# ---------- the request log (owner's board 6) ----------
LOGNS, LOG_MAX, LOG_DAYS = "bizapi_log", 100, 30

def _log_call(org_id: str, row: dict) -> None:
    """Its own short transaction after the answer is known; a log that can't be written never changes the answer."""
    from .db import SessionLocal
    from .kvutil import kv_lock
    try:
        with SessionLocal() as db:
            r = kv_lock(db, LOGNS, org_id, {"items": []}); old = [x for x in (r.value or {}).get("items") or [] if x["at"] > row["at"] - LOG_DAYS * DAY_MS]
            r.value = {"items": ([row] + old)[:LOG_MAX]}; db.commit()
    except Exception:      # noqa: BLE001
        import logging
        logging.getLogger("vibeloop").warning("bizapi log not written", exc_info=True)

class LoggedRoute(APIRoute):
    """Every call made with a known key is listed for the business: when, which key, what, the answer. Never the message, the customer or an address."""
    def get_route_handler(self):
        inner, path = super().get_route_handler(), self.path
        async def handler(req: Request):
            status, why = 500, ""
            try:
                res = await inner(req); status = res.status_code; return res
            except HTTPException as e: status, why = e.status_code, str(e.detail); raise
            except RequestValidationError: status, why = 422, "A field is missing or not valid"; raise
            finally:
                if (k := getattr(req.state, "bizapi_key", None)):
                    await run_in_threadpool(_log_call, k["org"], {"at": M.now_ms(), "key": k["name"], "last4": k["last4"], "test": k["test"], "call": f"{req.method} {path}", "status": status, "why": why[:120]})
        return handler

@router.get("/business/api/logs")
def logs(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    adv = _biz(db, u); r = db.get(M.KV, (LOGNS, adv.id)); since = M.now_ms() - LOG_DAYS * DAY_MS
    return {"items": [x for x in ((r.value or {}).get("items") or []) if x["at"] > since] if r else [], "days": LOG_DAYS, "most": LOG_MAX}


# ---------- the API itself ----------
calls = APIRouter(route_class=LoggedRoute)

def api_key(req: Request, authorization: str = Header(default=""), db: Session = Depends(get_db)) -> BizApiKey:
    """The key behind this call, or 401. A switched-off API, a business that may not use it, an ended key, a wrong IP: all refused."""
    if not _feat(db, None, NAME): raise HTTPException(404, "Not available")
    raw = authorization.removeprefix("Bearer ").strip()
    k = db.scalar(select(BizApiKey).where(BizApiKey.prefix == raw[:20])) if raw.startswith(("lvb_live_", "lvb_test_")) and len(raw) > 30 else None
    if not k or not hmac.compare_digest(k.hash, _hash(raw)) or (k.ends_at and k.ends_at <= M.now_ms()): raise HTTPException(401, "Key not valid")
    req.state.bizapi_key = {"org": k.org_id, "name": k.name, "last4": k.prefix[-4:], "test": k.test}      # from here on the call is listed in the business's log
    if k.test and not _feat(db, None, "bizApiSandbox"): raise HTTPException(401, "Test keys are switched off")
    adv = db.get(A.Advertiser, k.org_id)
    if not adv or not org_allowed(db, adv): raise HTTPException(403, "This business may not use the API")
    from .leaving import gone_for
    if gone_for(None, db.get(M.User, adv.owner_id)): raise HTTPException(403, "This business may not use the API")      # a closed, leaving or suspended owner: the key stays in the books and opens nothing
    if k.ips:
        ip = req.client.host if req.client else ""
        try: ok = any(ipaddress.ip_address(ip) in ipaddress.ip_network(n) for n in k.ips)
        except ValueError: ok = False
        if not ok: raise HTTPException(403, "This address is not on the key's list")
    db.execute(update(BizApiKey).where(BizApiKey.id == k.id).values(last_used_at=M.now_ms()))
    return k

def _team(db: Session, adv: A.Advertiser) -> set:
    org = db.get(M.KV, ("org", adv.id))
    return {adv.owner_id, *(((org.value or {}).get("members") or {}) if org else {})}

def _scope(k: BizApiKey, s: str):
    if s not in (k.scopes or []): raise HTTPException(403, f"This key may not use: {s}")

def _count(db: Session, k: BizApiKey):
    """Per key per India day, and per business per minute. Counted before the send: two at once can't both pass."""
    from .kvutil import kv_lock
    c = cfg(db); now = M.now_ms(); day, minute = _day(now), now // 60_000
    r = kv_lock(db, COUNT, "k:" + k.id); v = dict(r.value or {}); n = v.get("n", 0) if v.get("day") == day else 0
    if n >= k.day_limit: raise HTTPException(429, "This key's daily limit is used up")
    r.value = {"day": day, "n": n + 1}
    o = kv_lock(db, COUNT, "o:" + k.org_id); w = dict(o.value or {}); m = w.get("n", 0) if w.get("min") == minute else 0
    lim = c["perMinute"]
    if c["slowReports"] and _reports(db, k.org_id, now) >= c["slowReports"]: lim = min(lim, c["slowPerMinute"])      # spam slow-down: many reports in a day
    if m >= lim: raise HTTPException(429, "Too many messages this minute")
    o.value = {"min": minute, "n": m + 1}; db.commit()

def _reports(db: Session, org_id: str, now: int) -> int:
    rows = db.scalars(select(M.KV).where(M.KV.ns == REPORTS, M.KV.key.like(org_id + ":%"))).all()
    return sum(1 for r in rows if (r.value or {}).get("at", 0) > now - DAY_MS)

def _price(db: Session, k: BizApiKey) -> int:
    """Per-message price in paise, or 0. Paid from the business's prepaid wallet; top-ups are verified on the server where they are made."""
    c = cfg(db)
    from .first_release import no_payments
    return 0 if k.test or no_payments() or c["priceModel"] not in ("message", "both") else int(c["msgPaise"] or 0)

def _month_plan(db: Session, k: BizApiKey, adv) -> None:
    """The monthly plan (priceModel monthly/both, monthPaise): taken once a month from the prepaid wallet with the first real message
    of that month (vl5 26 Dec: the price could be set but nothing collected it). Not enough in the wallet: 402, nothing is sent."""
    c = cfg(db)
    from .first_release import no_payments
    n = int(c["monthPaise"] or 0)
    if k.test or no_payments() or not _feat(db, None, "bizApiMonthPlan") or c["priceModel"] not in ("monthly", "both") or n <= 0: return      # switch OFF: nothing is taken
    import datetime as _dt
    month = _dt.datetime.now(_dt.timezone(_dt.timedelta(hours=5, minutes=30))).strftime("%Y-%m"); key = f"bizapi:month:{adv.id}:{month}"
    if db.scalar(select(A.AdWalletEntry.id).where(A.AdWalletEntry.idem == key)): return
    from .routes_advertisers import wallet, wallet_add
    if wallet(db, adv.id) < n: raise HTTPException(402, "Add money to your wallet first: the monthly Business API plan is due")
    if wallet_add(db, adv.id, "bizapi", -n, key, note=f"Business API plan {month}"):
        from . import journal, ledger as L
        L._add(db, account="platform", creator_id=None, kind="bizapi", gross=n, commission=n, net=n, status="booked", idem=f"adspend:{key}", note=f"Business API plan {month}")
        journal.on_ad_spend(db, adv.id, n, key, "bizapi")

def _charge(db: Session, adv, m: BizApiMessage, price: int) -> None:
    """One message from the prepaid wallet, earned when spent like an ad: the platform's ledger and its journal (vl5 26 Dec: it never reached the books)."""
    from . import journal, ledger as L
    from .routes_advertisers import wallet, wallet_add
    if wallet(db, adv.id) < price: raise HTTPException(402, "Add money to your wallet first")
    if wallet_add(db, adv.id, "bizapi", -price, f"bizapi:{m.id}"):
        L._add(db, account="platform", creator_id=None, kind="bizapi", gross=price, commission=price, net=price, status="booked", idem=f"adspend:bizapi:{m.id}", note=f"Business API message {m.id}")
        journal.on_ad_spend(db, adv.id, price, f"bizapi:{m.id}", "bizapi")

def day_costs(db: Session, adv_id: str, a: int, z: int) -> dict[str, int]:
    """What the Business API took from this wallet between two moments: Indian day -> paise. For the business's own book (money_book.fill)."""
    from .activity import today
    E = A.AdWalletEntry; out: dict[str, int] = {}
    for at, n in db.execute(select(E.at, E.amount).where(E.advertiser_id == adv_id, E.kind == "bizapi", E.at >= a, E.at < z)): out[today(at)] = out.get(today(at), 0) - n
    return out

def _last_from(db: Session, conv: M.Conv | None, uid: str) -> int | None:
    if not conv: return None
    return db.scalar(select(func.max(M.ChatMsg.at)).where(M.ChatMsg.conv_id == conv.id, M.ChatMsg.sender == uid, M.ChatMsg.deleted == False))  # noqa: E712

def _fill(text: str, fields: dict) -> str:
    import re
    missing = [m for m in re.findall(r"\{\{(\w+)\}\}", text) if m not in fields]
    if missing: raise HTTPException(400, "Missing fields: " + ", ".join(missing[:5]))
    return re.sub(r"\{\{(\w+)\}\}", lambda m: str(fields[m.group(1)])[:200], text)

class SendIn(BaseModel):
    to: str = Field(min_length=2, max_length=40, pattern=r"^\w+$"); text: str | None = Field(None, min_length=1, max_length=2000)
    template: str | None = Field(None, max_length=60); lang: str = Field("en", max_length=8); fields: dict[str, str | int] = Field(default_factory=dict, max_length=20)
    purpose: Literal[PURPOSES] = "inbox"

def msg_view(db: Session, m: BizApiMessage) -> dict:
    r = db.get(M.MessageReceipt, (m.msg_id, m.user_id)) if m.msg_id else None
    st = "read" if r and r.read_at else "delivered" if r and r.delivered_at else "sent"
    c = db.get(BizApiConsent, (m.org_id, m.user_id))
    return {"id": m.id, "to": m.user_id, "template": m.template, "status": st, "stopped": bool(c and c.state == "stop"), "at": m.at, "test": m.test}

@calls.post("/business-api/messages")
def send(b: SendIn, idempotency_key: str | None = Header(default=None, max_length=80), k: BizApiKey = Depends(api_key), db: Session = Depends(get_db)):
    _scope(k, "send"); c0 = cfg(db)
    if c0["frozen"]: raise HTTPException(503, "The business API is paused")
    from .first_release import no_payments
    if b.purpose == "payInChat" and no_payments(): raise HTTPException(403, "Not available for: payInChat")     # money parts stay inert (NO_PAYMENTS)
    if not c0["purposes"].get(b.purpose): raise HTTPException(403, f"Not available for: {b.purpose}")
    _scope(k, "p:" + b.purpose)
    if idempotency_key and (old := db.scalar(select(BizApiMessage).where(BizApiMessage.org_id == k.org_id, BizApiMessage.idem == idempotency_key))): return msg_view(db, old)
    if bool(b.text) == bool(b.template): raise HTTPException(400, "Send either text or a template")
    adv = db.get(A.Advertiser, k.org_id); owner = db.get(M.User, adv.owner_id); to = db.get(M.User, b.to)
    if not owner or not to or to.id == owner.id and not k.test: raise HTTPException(404, "No such person")
    if k.test and to.id not in _team(db, adv): raise HTTPException(403, "A test key reaches only your own team")
    from .hush_business import _chat
    from .v2common import blocked_between
    if blocked_between(db, owner.id, to.id): raise HTTPException(403, "not_allowed")
    conv = _chat(db, owner.id, to.id); c = db.get(BizApiConsent, (adv.id, to.id)); me = db.get(M.KV, (ME, to.id))
    wrote = _last_from(db, conv, to.id)
    if not k.test and ((me and (me.value or {}).get("off")) or (c and c.state == "stop") or not (c and c.state == "yes" or wrote)): raise HTTPException(403, "not_allowed")
    text, tname = b.text, None
    if b.template:
        if not _feat(db, None, "bizApiTemplates"): raise HTTPException(404, "Templates are not available")
        _scope(k, "templates")
        t = db.scalar(select(BizApiTemplate).where(BizApiTemplate.org_id == adv.id, BizApiTemplate.name == b.template, BizApiTemplate.lang == b.lang))
        if not t or t.status != "ok": raise HTTPException(400, "Template not approved")
        text, tname = _fill(t.text, b.fields), t.name
    elif cfg(db)["rule24h"] and not k.test and not (wrote and M.now_ms() - wrote < DAY_MS):
        raise HTTPException(403, "outside_24h: use an approved template")
    price = _price(db, k)
    from .routes_advertisers import wallet
    if price and wallet(db, adv.id) < price: raise HTTPException(402, "Add money to your wallet first")      # said before the message counts for the day
    _count(db, k)
    from .routes_chat import MsgIn, after_send, open_dm, send_into
    conv = conv or open_dm(db, owner, to)
    try:      # the message, its charge and both books in one commit: never a message without its charge, nor a charge without its message
        msg = send_into(db, conv, MsgIn(text=text), owner, ref={"type": "bizapi", "org": adv.id}, defer=True)
        m = BizApiMessage(org_id=adv.id, key_id=k.id, user_id=to.id, msg_id=msg.id, template=tname, idem=idempotency_key, test=k.test)
        db.add(m); db.flush()
        if not k.test: db.get(A.Advertiser, adv.id, with_for_update={"key_share": True}, populate_existing=True)      # two messages at once can't both spend the last rupee; NO KEY: the row stored above already points at this business, a full lock would deadlock
        _month_plan(db, k, adv)
        if price: _charge(db, adv, m, price)
    except IntegrityError:      # the same Idempotency-Key at the same moment: the other one is the message
        db.rollback(); old = idempotency_key and db.scalar(select(BizApiMessage).where(BizApiMessage.org_id == k.org_id, BizApiMessage.idem == idempotency_key))
        if not old: raise
        return msg_view(db, old)
    except Exception: db.rollback(); raise
    if _feat(db, None, "bizApiEvents") and not k.test:
        from .biz_webhooks import enqueue
        enqueue(db, adv.id, "message.sent", {"id": m.id, "to": to.id, "template": tname, "at": m.at})
    db.commit(); after_send(db, conv, msg, owner); return msg_view(db, m)

@calls.get("/business-api/messages/{mid}")
def status(mid: str, k: BizApiKey = Depends(api_key), db: Session = Depends(get_db)):
    _scope(k, "status"); m = db.get(BizApiMessage, mid)
    if not m or m.org_id != k.org_id: raise HTTPException(404, "Not found")
    return msg_view(db, m)

@calls.get("/business-api/templates")
def api_templates(k: BizApiKey = Depends(api_key), db: Session = Depends(get_db)):
    _scope(k, "templates")
    return {"templates": [tpl_view(t) for t in db.scalars(select(BizApiTemplate).where(BizApiTemplate.org_id == k.org_id).order_by(BizApiTemplate.name))]}

@calls.get("/business-api/webhook")
def api_webhook(k: BizApiKey = Depends(api_key), db: Session = Depends(get_db)):
    _scope(k, "webhooks")
    from .biz_webhooks import _cfg
    c = _cfg(db, k.org_id)
    return {"url": c.get("url", ""), "on": bool(c.get("on")), "events": c.get("events") or [], "signature": "X-VibeLoop-Signature: t=<unix>,v1=<HMAC-SHA256(secret, t.body)>"}


router.include_router(calls)


# ---------- the customer ----------
def _org(db: Session, oid: str) -> A.Advertiser:
    adv = db.get(A.Advertiser, oid[:40])
    if not adv: raise HTTPException(404, "Not found")
    return adv

def set_consent(db: Session, adv: A.Advertiser, uid: str, state: str, source: str):
    c = db.get(BizApiConsent, (adv.id, uid))
    if c: c.state, c.source, c.at = state, source, M.now_ms()
    else: db.add(BizApiConsent(org_id=adv.id, user_id=uid, state=state, source=source))
    db.add(BizApiConsentLog(org_id=adv.id, user_id=uid, action=state, source=source))
    if _feat(db, None, "bizApiEvents"):
        from .biz_webhooks import enqueue
        enqueue(db, adv.id, "consent.yes" if state == "yes" else "consent.stopped", {"user": uid, "source": source, "at": M.now_ms()})

class AllowIn(BaseModel): source: Literal["page", "chat", "settings"] = "chat"

@router.post("/biz-api/{oid}/allow")
def allow(oid: str, b: AllowIn, u: M.User = Depends(write_limit("trust_write")), db: Session = Depends(get_db)):
    _need(db, u, "bizApiPeople"); adv = _org(db, oid)
    if not org_allowed(db, adv): raise HTTPException(404, "Not found")
    set_consent(db, adv, u.id, "yes", b.source); db.commit(); return {"org": adv.id, "state": "yes"}

@router.post("/biz-api/{oid}/stop")
def stop(oid: str, u: M.User = Depends(write_limit("trust_write")), db: Session = Depends(get_db)):
    """Stop always works, also with the switches off."""
    adv = _org(db, oid); set_consent(db, adv, u.id, "stop", "chat"); db.commit(); return {"org": adv.id, "state": "stop"}

class ReportIn(BaseModel): reason: str = Field(min_length=3, max_length=300)

@router.post("/biz-api/{oid}/report")
def report(oid: str, b: ReportIn, u: M.User = Depends(write_limit("report")), db: Session = Depends(get_db)):
    adv = _org(db, oid)
    db.merge(M.KV(ns=REPORTS, key=f"{adv.id}:{u.id}", value={"org": adv.id, "name": adv.business_name, "reason": b.reason.strip(), "at": M.now_ms()}))
    audit(db, u.handle, "bizapi.report", adv.id); db.commit(); return {"ok": True}

@router.get("/biz-api/label/{uid}")
def label(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """For a chat: is the other person a business that may use the API? Then the chat shows "Business" and Stop."""
    if not _feat(db, u, "bizApiPeople"): return {"business": None}
    adv = db.scalar(select(A.Advertiser).where(A.Advertiser.owner_id == uid[:40]).limit(1))
    if not adv or not org_allowed(db, adv): return {"business": None}
    c = db.get(BizApiConsent, (adv.id, u.id))
    return {"business": {"org": adv.id, "name": adv.business_name, "state": c.state if c else None}}

@router.get("/me/biz-api")
def my_list(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "bizApiPeople"); me = db.get(M.KV, (ME, u.id))
    rows = db.execute(select(BizApiConsent, A.Advertiser.business_name).join(A.Advertiser, A.Advertiser.id == BizApiConsent.org_id).where(BizApiConsent.user_id == u.id).order_by(BizApiConsent.at.desc())).all()
    return {"on": not (me and (me.value or {}).get("off")), "businesses": [{"org": c.org_id, "name": n, "state": c.state, "source": c.source, "at": c.at} for c, n in rows]}

class OnIn(BaseModel): on: bool

@router.put("/me/biz-api")
def my_switch(b: OnIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if b.on: _need(db, u, "bizApiPeople")
    db.merge(M.KV(ns=ME, key=u.id, value={"off": not b.on, "at": M.now_ms()})); db.commit(); return {"on": b.on}

@router.put("/me/biz-api/{oid}")
def my_one(oid: str, b: OnIn, u: M.User = Depends(write_limit("trust_write")), db: Session = Depends(get_db)):
    if b.on: _need(db, u, "bizApiPeople")
    adv = _org(db, oid); set_consent(db, adv, u.id, "yes" if b.on else "stop", "settings"); db.commit(); return {"org": adv.id, "state": "yes" if b.on else "stop"}


# ---------- admin ----------
@router.get("/admin/biz-api")
def admin_view(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    waiting = db.execute(select(BizApiTemplate, A.Advertiser.business_name).join(A.Advertiser, A.Advertiser.id == BizApiTemplate.org_id).where(BizApiTemplate.status == "new").order_by(BizApiTemplate.at).limit(100)).all()
    orgs = db.execute(select(BizApiKey.org_id, A.Advertiser.business_name, func.count()).join(A.Advertiser, A.Advertiser.id == BizApiKey.org_id).group_by(BizApiKey.org_id, A.Advertiser.business_name).limit(200)).all()
    off = {r.key for r in db.scalars(select(M.KV).where(M.KV.ns == ORG_OFF)) if (r.value or {}).get("off")}
    reports = [{"key": r.key, **(r.value or {})} for r in db.scalars(select(M.KV).where(M.KV.ns == REPORTS).limit(200))]
    return {"settings": cfg(db), "templates": [{**tpl_view(t), "business": n} for t, n in waiting],
            "businesses": [{"org": o, "name": n, "keys": c, "on": o not in off} for o, n, c in orgs], "reports": sorted(reports, key=lambda x: -(x.get("at") or 0)),
            "switches": [NAME, *PARTS], "purposes": list(PURPOSES)}

class CfgIn(BaseModel):
    rule24h: bool | None = None; verifiedOnly: bool | None = None; priceModel: Literal["message", "monthly", "both"] | None = None
    msgPaise: int | None = Field(None, ge=0, le=100_000); monthPaise: int | None = Field(None, ge=0, le=100_000_000)
    purposes: dict[Literal[PURPOSES], bool] | None = None; plansOff: list[Literal["normal", "professional"]] | None = None; frozen: bool | None = None
    slowReports: int | None = Field(None, ge=0, le=1000); slowPerMinute: int | None = Field(None, ge=1, le=10_000)
    perKeyDay: int | None = Field(None, ge=1, le=100_000); perMinute: int | None = Field(None, ge=1, le=10_000); keysPerOrg: int | None = Field(None, ge=1, le=50)

@router.put("/admin/biz-api/settings")
def admin_cfg(b: CfgIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    old = cfg(db); d = b.model_dump(exclude_unset=True)
    if "purposes" in d: d["purposes"] = {**old["purposes"], **d["purposes"]}
    v = {**old, **d}
    db.merge(M.KV(ns=CFG, key="all", value=v)); audit(db, a.handle, "bizapi.settings", ",".join(sorted(b.model_dump(exclude_unset=True)))); db.commit(); return v

@router.put("/admin/biz-api/org/{oid}")
def admin_org(oid: str, b: OnIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    adv = _org(db, oid); db.merge(M.KV(ns=ORG_OFF, key=adv.id, value={"off": not b.on, "by": a.handle, "at": M.now_ms()}))
    audit(db, a.handle, "bizapi.org", f"{adv.id} {'on' if b.on else 'off'}"); db.commit(); return {"org": adv.id, "on": b.on}

@router.post("/admin/biz-api/org/{oid}/kill")
def admin_kill(oid: str, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    adv = _org(db, oid); now = M.now_ms()
    n = db.execute(update(BizApiKey).where(BizApiKey.org_id == adv.id, (BizApiKey.ends_at.is_(None)) | (BizApiKey.ends_at > now)).values(ends_at=now)).rowcount
    audit(db, a.handle, "bizapi.kill", f"{adv.id}: {n} keys"); db.commit(); return {"org": adv.id, "stopped": n}

class DecideIn(BaseModel): ok: bool; reason: str = Field("", max_length=200)

@router.post("/admin/biz-api/templates/{tid}")
def admin_decide(tid: str, b: DecideIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    t = db.get(BizApiTemplate, tid)
    if not t: raise HTTPException(404, "Not found")
    if not b.ok and len(b.reason.strip()) < 3: raise HTTPException(400, "Say why it is refused")
    t.status, t.reason, t.decided_at = ("ok" if b.ok else "no"), b.reason.strip(), M.now_ms()
    audit(db, a.handle, "bizapi.template", f"{t.org_id} {t.id} {t.status}"); db.commit(); return tpl_view(t)

@router.delete("/admin/biz-api/reports/{key}")
def admin_report_done(key: str, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    r = db.get(M.KV, (REPORTS, key))
    if r: db.delete(r)
    audit(db, a.handle, "bizapi.report.done", key); db.commit(); return {"ok": True}
