"""R169 section 3 + 5.1 (owner, 5 Dec): Hush Business — a business's PRIVATE side inside Hush. features.hushBusiness, OFF; who may use it and a
person's own off: feature_center.may. Never public: nothing here is in search, Glow, a public page, a feed or an ad (no route reads it there),
and turning Glow Business on or off changes nothing here (independent modes, spec 5).
Reuses: messaging is the ordinary Hush chat (BusinessTalk = the existing engine; saved replies, labels, away/greeting and broadcast lists are
tab vibeloop3's biz_tools on refs/keep/vl3-biztools: not repeated here); groups are ordinary groups (a Professional Circle is a group with
category "pro", invite-only, never listed as a public group).
  GET/PUT /me/hush-business                       the private business card + the 20 Hush Business settings (owner's list, 5.1)
  GET     /hush-business/{uid}                    the card, only for somebody who has a chat with that business, and no block
  POST    /hush-business/{uid}/consent {offers}    a customer says yes/no to private offers (Customer Consent); default no
  POST    /me/hush-business/offers {text}          a private offer to customers who said yes only, as an ordinary message in their own chat
  POST    /me/hush-business/circles {title, members}   a Professional Circle (invite-only group)"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import audit, current_user

BASE["features"].setdefault("hushBusiness", False); META["hushBusiness"] = ("hush", "vibeloop2", "normal", [])
router = APIRouter(tags=["hush-business"])
NS, CONSENT = "hushbiz", "hushbiz_ok"
OFFERS_PER_DAY = 3
# the owner's 20 Hush Business settings (spec 5.1): id -> (allowed values, default). Business Verification and Business Subscription are read
# from where they already live (verification, plans); here only the business's own choices.
SETTINGS = {
    "identity": (["on", "off"], "off"), "privateProfile": (["customers", "nobody"], "customers"), "verification": (["show", "hide"], "show"),
    "customerAccess": (["chatted", "approved"], "chatted"), "employeeAccess": (["none", "team"], "none"), "customerMessaging": (["everyone", "customers", "nobody"], "customers"),
    "privateGroups": (["on", "off"], "off"), "privateOffers": (["consented", "off"], "off"), "enquiries": (["on", "off"], "on"), "leads": (["on", "off"], "off"),
    "documents": (["customers", "nobody"], "nobody"), "appointments": (["on", "off"], "off"), "notifications": (["all", "important", "off"], "important"),
    "privacy": (["standard", "strict"], "strict"), "security": (["standard", "twoStep"], "standard"), "retentionDays": ([30, 90, 180, 365], 90),
    "employeePermissions": (["owner", "admins"], "owner"), "customerConsent": (["ask", "required"], "required"), "subscription": (["show", "hide"], "hide"),
    "accountManagement": (["owner", "admins"], "owner"),
}
assert len(SETTINGS) == 20
# only these change behaviour today; the rest are shown as "later" and stay at their default until a route acts on them (no label-only switches)
ACTIVE = {"identity", "privateProfile", "privateOffers", "privateGroups", "customerConsent"}
FIXED = {"customerConsent": "required"}      # "ask" isn't built: consent is always required
MAX_PER_OFFER = 100
IST_MS = 19_800_000


def _on(db: Session, u: M.User):
    from .feature_center import may
    if not may(db, u, "hushBusiness", "hush"): raise HTTPException(404, "Not available")


def card(db: Session, uid: str) -> dict:
    r = db.get(M.KV, (NS, uid)); v = (r.value or {}) if r else {}
    return {"name": v.get("name"), "category": v.get("category"), "about": v.get("about"), "hours": v.get("hours"),
            "settings": {k: FIXED.get(k) or ((v.get("settings") or {}).get(k, d) if k in ACTIVE else d) for k, (_, d) in SETTINGS.items()},
            "status": {k: "active" if k in ACTIVE else "later" for k in SETTINGS}}


class CardIn(BaseModel):
    name: str | None = Field(default=None, max_length=80); category: str | None = Field(default=None, max_length=40)
    about: str | None = Field(default=None, max_length=500); hours: str | None = Field(default=None, max_length=120); settings: dict | None = None


@router.get("/me/hush-business")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); return card(db, u.id)


@router.put("/me/hush-business")
def put_mine(b: CardIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .kvutil import kv_lock
    r = kv_lock(db, NS, u.id); v = dict(r.value or {}); words = " ".join(x for x in (b.name, b.about, b.category, b.hours) if x)
    if words:
        from .routes_trust import check_message
        check_message(db, u, M.Conv(id="_", group=False, members=[u.id]), words)      # the same word filters as a message
    for k in ("name", "category", "about", "hours"):
        if getattr(b, k) is not None: v[k] = " ".join(getattr(b, k).split()) or None
    if b.settings is not None:
        st = dict(v.get("settings") or {})
        for k, x in b.settings.items():
            if k not in SETTINGS or x not in SETTINGS[k][0]: raise HTTPException(400, f"{k}: one of {SETTINGS.get(k, ([],))[0]}")
            if (k not in ACTIVE or k in FIXED) and x != (FIXED.get(k) or SETTINGS[k][1]): raise HTTPException(409, f"{k}: coming later")
            st[k] = x
        v["settings"] = st
    r.value = v; audit(db, u.handle, "hushbiz.card", ",".join(sorted((b.settings or {}).keys()))[:200]); db.commit(); return card(db, u.id)


def _chat(db: Session, a: str, b: str) -> M.Conv | None:
    """THE 1:1 chat of the two (by its pair key, or an older one without it)."""
    from .routes_chat import pair_key
    c = db.scalar(select(M.Conv).where(M.Conv.pair_key == pair_key(a, b)))
    if c: return c
    for x in db.scalars(select(M.Conv).where(M.Conv.group == False, M.has_member(M.Conv.members, a), M.has_member(M.Conv.members, b))):  # noqa: E712
        if sorted(x.members) == sorted([a, b]): return x
    return None


def _has_chat(db: Session, a: str, b: str) -> bool: return _chat(db, a, b) is not None


@router.get("/hush-business/{uid}")
def theirs(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Only to a customer: someone with a chat with this business, no block. One 404 for everything else."""
    _on(db, u)
    from .v2common import blocked_between
    c = card(db, uid[:40])
    if uid == u.id: return c
    ok = c["settings"]["identity"] == "on" and c["settings"]["privateProfile"] == "customers" and _has_chat(db, u.id, uid) and not blocked_between(db, u.id, uid)
    if not ok: raise HTTPException(404, "Not found")
    # for this customer: does the business send offers at all, and did I say yes
    return {**{k: c[k] for k in ("name", "category", "about", "hours")}, "sendsOffers": c["settings"]["privateOffers"] == "consented",
            "offers": db.get(M.KV, (CONSENT, f"{uid[:40]}:{u.id}")) is not None}


class ConsentIn(BaseModel): offers: bool


@router.post("/hush-business/{uid}/consent")
def consent(uid: str, b: ConsentIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A customer's own yes or no to that business's private offers. Saying no always works, also with the switch off."""
    if b.offers:
        _on(db, u)
        if card(db, uid)["settings"]["identity"] != "on" or not _has_chat(db, uid, u.id): raise HTTPException(404, "Not found")
    key = f"{uid[:40]}:{u.id}"; r = db.get(M.KV, (CONSENT, key))
    if b.offers and not r: db.add(M.KV(ns=CONSENT, key=key, value={"at": M.now_ms()}))
    if not b.offers and r: db.delete(r)
    db.commit(); return {"offers": b.offers}


class OfferIn(BaseModel): text: str = Field(min_length=1, max_length=500)


@router.post("/me/hush-business/offers")
def offer(b: OfferIn, u: M.User = Depends(__import__("app.ratelimit", fromlist=["write_limit"]).write_limit("message")), db: Session = Depends(get_db)):
    """Only to customers who said yes, only into a chat they already have with me, at most OFFERS_PER_DAY a day. No unsolicited promotion."""
    _on(db, u)
    if card(db, u.id)["settings"]["privateOffers"] != "consented": raise HTTPException(409, "Turn on private offers for customers who agree first")
    from .kvutil import kv_lock
    day = kv_lock(db, NS + "_day", u.id); v = dict(day.value or {}); today = (M.now_ms() + IST_MS) // 86_400_000      # India's day
    n = v.get("n", 0) if v.get("day") == today else 0
    if n >= OFFERS_PER_DAY: raise HTTPException(429, f"At most {OFFERS_PER_DAY} offers a day")
    day.value = {"day": today, "n": n + 1}; db.commit()      # counted first, in its own step: two at once can't both pass, a failure still counts
    ids = [r.key.split(":", 1)[1] for r in db.scalars(select(M.KV).where(M.KV.ns == CONSENT, M.KV.key.startswith(f"{u.id}:", autoescape=True)).order_by(M.KV.key))]
    text = b.text.strip(); sent = _send(db, u, text, ids[:MAX_PER_OFFER])
    rest = ids[MAX_PER_OFFER:]
    if rest:      # everyone who said yes gets it: the rest go out MAX_PER_OFFER at a time from the background (run_pending)
        import secrets
        db.add(M.KV(ns=SEND, key=f"{u.id}:{secrets.token_hex(4)}", value={"owner": u.id, "text": text, "rest": rest, "at": M.now_ms()}))
    audit(db, u.handle, "hushbiz.offer", f"{sent} customers now, {len(rest)} later"); db.commit()
    return {"sent": sent, "queued": len(rest)}


SEND = "hushbiz_send"


def _send(db: Session, u: M.User, text: str, ids: list[str]) -> int:
    """Into each customer's existing chat with me, only while they still say yes; a block, a request gate or a filter skips that customer."""
    from .routes_chat import MsgIn, send_into
    sent = 0
    for cid_ in ids:
        if not db.get(M.KV, (CONSENT, f"{u.id}:{cid_}")): continue      # they took their yes back meanwhile
        c = _chat(db, u.id, cid_)
        if not c: continue
        try: send_into(db, c, MsgIn(text=text), u, ref={"type": "bizoffer"}); sent += 1
        except HTTPException: db.rollback()
    return sent


def run_pending(limit: int = 5) -> int:
    """The background part of an offer: up to `limit` queued offers, MAX_PER_OFFER customers each, a fresh session per step.
    The business must still be allowed (switch, own off) and still have private offers on; otherwise the rest is dropped."""
    from .db import SessionLocal
    done = 0
    for _ in range(limit):
        with SessionLocal() as db:
            r = db.scalars(select(M.KV).where(M.KV.ns == SEND).order_by(M.KV.key).limit(1).with_for_update(skip_locked=True)).first()
            if not r: return done
            v = dict(r.value or {}); u = db.get(M.User, v.get("owner") or "")
            from .feature_center import may
            if not u or u.suspended or not may(db, u, "hushBusiness", "hush") or card(db, u.id)["settings"]["privateOffers"] != "consented":
                db.delete(r); db.commit(); continue
            batch, rest = v.get("rest", [])[:MAX_PER_OFFER], v.get("rest", [])[MAX_PER_OFFER:]
            if rest: r.value = {**v, "rest": rest}
            else: db.delete(r)
            db.commit()      # the batch is taken off first: a crash can skip it, never send it twice
            _send(db, u, v.get("text") or "", batch); db.commit(); done += 1
    return done


def loop(stop, every_sec: float = 20.0):
    while not stop.wait(every_sec):
        try: run_pending()
        except Exception: __import__("logging").getLogger("hushbiz").exception("offer batch failed")


class CircleIn(BaseModel): title: str = Field(min_length=1, max_length=80); members: list[str] = Field(min_length=1, max_length=256)


@router.post("/me/hush-business/circles")
def circle(b: CircleIn, u: M.User = Depends(__import__("app.ratelimit", fromlist=["write_limit"]).write_limit("conv_create")), db: Session = Depends(get_db)):
    """A Professional Circle: an invite-only group (every rule of making a group), marked category "pro", never a public group."""
    _on(db, u)
    if card(db, u.id)["settings"]["privateGroups"] != "on": raise HTTPException(409, "Turn on private business groups first")
    from .routes_chat import ConvIn, create_conv
    out = create_conv(ConvIn(members=b.members, title=b.title), u, db)
    c = db.get(M.Conv, out["id"]); c.category, c.visibility = "pro", "private"; db.commit()
    return {**out, "category": "pro"}
