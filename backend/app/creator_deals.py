"""What a creator charges, quotations and the agreement (RAJI platform row M5, 16 Dec). Extends "Work with me" (routes_brand_enquiry). Both switches OFF.

  rateCard      GET/PUT /me/rate-card: the creator's own prices. An empty price reads "Ask". The card has its own on/off and shows on their Work with me form.
  brandQuotes   the creator answers an enquiry with a quotation; the brand reads the whole agreement and says yes or no to exactly those words (`fp`).
                POST /me/enquiries/{eid}/quote · POST /me/quotes/{eid}/send|withdraw · POST /me/quotes/{eid}/answer {agree, fp} · GET /me/quotes
                GET/PUT /admin/brand-enquiries/deals {days, note}

No money moves here and LoopVib is not a party: the agreement says so. Nothing is agreed unless both people did it themselves, both are adults, neither blocked the other.
An agency of the creator (creator_team role "agency" with brands.quote) may only prepare a draft: the creator sends it.
KV "rate_card"/<creator>; KV "brandquote"/"<creator>:<enquiry>:<brand person>", and "brandquote_in"/<brand person> {keys} so their list never reads everybody's. All erased with either person
and in their download. A quotation outlives its enquiry (180 days): both may still need the agreement."""
import hashlib, json
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock, kv_put
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["creator-deals"])
for _k in ("rateCard", "brandQuotes"):
    BASE["features"].setdefault(_k, False); META[_k] = ("reach", "vibeloop3", "normal", ["brandEnquiries"])
CARD, QUOTE, GOT, DAY, KEEP_KEYS = "rate_card", "brandquote", "brandquote_in", 86_400_000, 300
DAYS = 14          # how long a quotation stays open until staff choose another number


def _enquiries(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, "brandEnquiries") is True

def card_on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return bool(u) and _enquiries(db, u) and feature(db, u, "rateCard") is True

def quotes_on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return bool(u) and _enquiries(db, u) and feature(db, u, "brandQuotes") is True

def _need(ok: bool):
    if not ok: raise HTTPException(404, "Not available")

def _plain(s: str) -> str: return " ".join(s.split())

def _safe(db: Session, u: M.User, *texts: str):
    from .safety_rules import check
    if (t := "\n".join(x for x in texts if x)): check(db, u, "glow", t, [], "post")


# ---------------------------------------------------------------- the rate card
class CardItem(BaseModel):
    what: str = Field(min_length=2, max_length=80); pricePaise: int | None = Field(default=None, ge=100, le=10_000_000_000); note: str = Field(default="", max_length=200)

class CardIn(BaseModel):
    on: bool = False; items: list[CardItem] = Field(default_factory=list, max_length=20); terms: str = Field(default="", max_length=500)

def _card(db: Session, uid: str) -> dict:
    r = db.get(M.KV, (CARD, uid)); v = (r.value if r else None) or {}
    return {"on": v.get("on") is True, "items": v.get("items") or [], "terms": v.get("terms") or ""}

def shown_card(db: Session, viewer: M.User, creator: M.User) -> dict | None:
    """For the Work with me form: only a card the creator switched on and that has something in it."""
    if not card_on(db, viewer) or not card_on(db, creator): return None
    c = _card(db, creator.id); return {"items": c["items"], "terms": c["terms"]} if c["on"] and c["items"] else None

@router.get("/me/rate-card")
def my_card(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(card_on(db, u)); return _card(db, u.id)

@router.put("/me/rate-card")
def put_card(b: CardIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    _need(card_on(db, u))
    if b.on:
        from .adult import need_adult; need_adult(u, "A rate card is for adult accounts")
        if not b.items: raise HTTPException(400, "Add at least one line first")
    items = [{"what": _plain(i.what), "pricePaise": i.pricePaise, "note": _plain(i.note)} for i in b.items]
    if any(len(i["what"]) < 2 for i in items): raise HTTPException(400, "Say what each line is")
    _safe(db, u, b.terms, *(f"{i['what']} {i['note']}" for i in items))
    kv_put(db, CARD, u.id, {"on": b.on, "items": items, "terms": b.terms.strip()}); db.commit(); return _card(db, u.id)


# ---------------------------------------------------------------- quotations
class Line(BaseModel):
    what: str = Field(min_length=2, max_length=120); pricePaise: int = Field(ge=0, le=10_000_000_000)

class QuoteIn(BaseModel):
    lines: list[Line] = Field(min_length=1, max_length=20)
    due: str = Field(default="", max_length=80); usage: str = Field(default="", max_length=300); terms: str = Field(default="", max_length=1000)      # all optional
    days: int | None = Field(default=None, ge=1, le=365); draft: bool = False

def _settings(db: Session) -> dict:
    r = db.get(M.KV, ("enq_settings", "deals")); v = (r.value if r else None) or {}
    return {"days": int(v.get("days") or DAYS), "note": v.get("note") or ""}

def _rs(p: int) -> str: return "₹" + (f"{p // 100:,}" if p % 100 == 0 else f"{p / 100:,.2f}")

def _words(q: dict, creator: str) -> str:
    """The whole agreement in plain words. What is hashed, shown and said yes to is this text and nothing else."""
    out = [f"Agreement between {creator} (the creator) and {q['brand']} (the brand)", "", "The work:"]
    out += [f"{n}. {l['what']}: {_rs(l['pricePaise'])}" for n, l in enumerate(q["lines"], 1)]
    out += [f"Total: {_rs(sum(l['pricePaise'] for l in q['lines']))}"]
    if q.get("due"): out += ["", f"When: {q['due']}"]
    if q.get("usage"): out += ["", f"Where the brand may use it: {q['usage']}"]
    if q.get("terms"): out += ["", f"Also agreed: {q['terms']}"]
    out += ["", "The post is marked as paid work with the brand.", "The brand pays the creator directly. LoopVib does not hold or pass on this money and is not a party to this agreement."]
    if q.get("note"): out += ["", q["note"]]
    return "\n".join(out)

def _fp(q: dict, text: str) -> str: return hashlib.sha256(json.dumps([q["key"], q["version"], q["until"], text], ensure_ascii=False).encode()).hexdigest()[:24]

def _state(q: dict) -> str: return "ended" if q["state"] == "sent" and q["until"] < M.now_ms() else q["state"]

def _row(q: dict, db: Session, u: M.User, other: M.User) -> dict:
    """One quotation for this person. The words of an agreed one are the saved ones, also when a name changed later."""
    mine = q["creator"] == u.id; creator = u if mine else other; text = q.get("agreedText") or _words(q, creator.name)
    return {"id": q["eid"], "mine": mine, "other": {"id": other.id, "name": other.name, "handle": other.handle}, "brand": q["brand"], "lines": q["lines"], "totalPaise": sum(l["pricePaise"] for l in q["lines"]),
            "due": q.get("due", ""), "usage": q.get("usage", ""), "terms": q.get("terms", ""), "state": _state(q), "until": q["until"], "at": q["at"], "agreedAt": q.get("agreedAt"), "text": text, "fp": _fp(q, text),
            "byAgency": bool(mine and q["state"] == "draft" and q.get("by") and q["by"] != u.id)}

def _pair(db: Session, a: M.User | None, b: M.User | None) -> bool:
    """Both here, both known adults, nobody blocked, both with the switch."""
    from .adult import is_known_adult
    from .leaving import blocked_between, gone_for
    return bool(a and b) and not gone_for(a, b) and not gone_for(b, a) and not blocked_between(db, a.id, b.id) and is_known_adult(a) and is_known_adult(b) and quotes_on(db, a) and quotes_on(db, b)

def _mine(db: Session, u: M.User, eid: str, creator: bool) -> tuple[M.KV, M.User]:
    """The locked row of this quotation, for its creator or its brand person, and the other one."""
    if creator: key = db.scalar(select(M.KV.key).where(M.KV.ns == QUOTE, M.KV.key.startswith(f"{u.id}:{eid[:60]}:", autoescape=True)))
    else: r = db.get(M.KV, (GOT, u.id)); key = next((k for k in ((r.value if r else None) or {}).get("keys", []) if k.split(":")[1] == eid), None)
    row = db.get(M.KV, (QUOTE, key), with_for_update=True, populate_existing=True) if key else None
    if not row or (not creator and (row.value["state"] == "draft" or not key.endswith(":" + u.id))): raise HTTPException(404, "Quotation not found")
    other = db.get(M.User, key.split(":")[2 if creator else 0])
    if not _pair(db, u, other): raise HTTPException(404, "Quotation not found")
    return row, other

def _tell(db: Session, to: M.User, by: M.User, verb: str, eid: str):
    from .social_notify import activity
    activity(db, to.id, by, "enquiry", verb, "BrandDeals", {"id": eid})


@router.post("/me/enquiries/{eid}/quote")
def write_quote(eid: str, b: QuoteIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    """The creator, or their agency (then always a draft)."""
    _need(quotes_on(db, u)); e = db.get(M.KV, ("enq", eid[:60])); v = (e.value if e else None) or {}
    from .creator_team import may
    if not v or v.get("status") in ("spam", "declined") or not may(db, v["to"], u, "brands.quote"): raise HTTPException(404, "Enquiry not found")
    c, brand = db.get(M.User, v["to"]), db.get(M.User, v["from"])
    if not _pair(db, c, brand): raise HTTPException(404, "Enquiry not found")
    lines = [{"what": _plain(l.what), "pricePaise": l.pricePaise} for l in b.lines]
    if any(len(l["what"]) < 2 for l in lines): raise HTTPException(400, "Say what each line is")
    _safe(db, u, b.due, b.usage, b.terms, *(l["what"] for l in lines))
    s = _settings(db); key = f"{c.id}:{v['id']}:{brand.id}"; row = kv_lock(db, QUOTE, key, {}); old = row.value or {}; draft = b.draft or u.id != c.id
    if old.get("state") == "agreed": raise HTTPException(409, "This one is already agreed. Ask the brand to send a new enquiry for more work.")
    if u.id != c.id and old.get("state") == "sent": raise HTTPException(409, "The creator already sent a quotation")
    if u.id != c.id and old.get("state") == "draft" and old.get("by") == c.id: raise HTTPException(409, "The creator is writing this one")
    now = M.now_ms(); days = b.days or s["days"]
    row.value = {"key": key, "eid": v["id"], "creator": c.id, "brand": v["brand"], "lines": lines, "due": _plain(b.due), "usage": _plain(b.usage), "terms": b.terms.strip(), "note": s["note"], "days": days,
                 "until": now + days * DAY, "version": int(old.get("version") or 0) + 1, "state": "draft" if draft else "sent", "at": now, "by": u.id}
    if not draft: _out(db, c, brand, row.value, e)
    elif u.id != c.id: _tell(db, c, u, "wrote a quotation for you to check", v["id"])
    out = _row(row.value, db, c, brand); db.commit(); return out

def _out(db: Session, c: M.User, brand: M.User, q: dict, e: M.KV | None):
    g = kv_lock(db, GOT, brand.id, {"keys": []}); keys = [k for k in (g.value or {}).get("keys", []) if k != q["key"]]; g.value = {"keys": [q["key"], *keys][:KEEP_KEYS]}
    if e and e.value.get("status") == "new": e.value = {**e.value, "status": "replied", "decidedAt": M.now_ms()}
    _tell(db, brand, c, "sent you a quotation", q["eid"])

@router.post("/me/quotes/{eid}/send")
def send_draft(eid: str, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    _need(quotes_on(db, u)); row, brand = _mine(db, u, eid, True); q = row.value
    if q["state"] != "draft": raise HTTPException(409, "This one was already sent")
    now = M.now_ms(); row.value = {**q, "state": "sent", "at": now, "until": now + q["days"] * DAY}; _out(db, u, brand, row.value, db.get(M.KV, ("enq", q["eid"])))
    out = _row(row.value, db, u, brand); db.commit(); return out

@router.post("/me/quotes/{eid}/withdraw")
def withdraw(eid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(quotes_on(db, u)); row, brand = _mine(db, u, eid, True); q = row.value
    if q["state"] not in ("draft", "sent"): raise HTTPException(409, "This one can't be taken back any more")
    row.value = {**q, "state": "withdrawn"}; out = _row(row.value, db, u, brand); db.commit(); return out

class AnswerIn(BaseModel): agree: bool; fp: str = Field(min_length=8, max_length=64)

@router.post("/me/quotes/{eid}/answer")
def answer(eid: str, b: AnswerIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    _need(quotes_on(db, u)); row, c = _mine(db, u, eid, False); q = row.value; text = _words(q, c.name)
    if _state(q) != "sent": raise HTTPException(409, "This quotation is not open any more")
    if b.fp != _fp(q, text): raise HTTPException(409, "Something changed since you looked. Please read it again.")
    now = M.now_ms(); row.value = {**q, "state": "agreed", "agreedAt": now, "agreedText": text} if b.agree else {**q, "state": "declined", "agreedAt": None}
    _tell(db, c, u, "agreed to your quotation" if b.agree else "said no to your quotation", q["eid"])
    out = _row(row.value, db, u, c); db.commit(); return out

@router.get("/me/quotes")
def my_quotes(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(quotes_on(db, u)); from .leaving import blocked_between, gone_for
    given = list(db.scalars(select(M.KV).where(M.KV.ns == QUOTE, M.KV.key.startswith(u.id + ":", autoescape=True)))); g = db.get(M.KV, (GOT, u.id)); keys = ((g.value if g else None) or {}).get("keys", [])
    got = [r for r in db.scalars(select(M.KV).where(M.KV.ns == QUOTE, M.KV.key.in_(keys))) if r.value.get("state") != "draft"] if keys else []
    out = []
    for r in (*given, *got):
        q = r.value; x = db.get(M.User, r.key.split(":")[2 if q["creator"] == u.id else 0])
        if not x or gone_for(u, x) or blocked_between(db, u.id, x.id): continue
        out.append(_row(q, db, u, x))
    return {"items": sorted(out, key=lambda x: -x["at"])[:200], "days": _settings(db)["days"]}


# ---------------------------------------------------------------- an agency looks at a creator's enquiries (creator_team)
def agency_enquiries(db: Session, c: M.User) -> list[dict]:
    """Never the brand's email: the form promises that only the creator sees it."""
    from .kvutil import kv_by
    from .leaving import gone_for
    out = []
    for r in db.scalars(select(M.KV).where(*kv_by("enq", "to", c.id))):
        v = r.value or {}; a = db.get(M.User, v.get("from"))
        if v.get("status") in ("spam", "declined") or gone_for(c, a): continue
        q = db.get(M.KV, (QUOTE, f"{c.id}:{v['id']}:{v['from']}"))
        out.append({"id": v["id"], "brand": v["brand"], "budget": v["budget"], "message": v["message"], "at": v["at"], "status": v["status"], "quote": _state(q.value) if q else None})
    return sorted(out, key=lambda x: -x["at"])[:100]


# ---------------------------------------------------------------- the admin
class DealsIn(BaseModel): days: int = Field(ge=1, le=365); note: str = Field(default="", max_length=600); reason: str = Field(min_length=5, max_length=300)

@router.get("/admin/brand-enquiries/deals")
def admin_get(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)): return _settings(db)

@router.put("/admin/brand-enquiries/deals")
def admin_put(b: DealsIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    """The note goes under agreements written from now on; one already sent keeps its own words."""
    kv_put(db, "enq_settings", "deals", {"days": b.days, "note": b.note.strip()}); audit(db, a.handle, "brand_enquiry.deals", f"days {b.days}: {b.reason}"[:500]); db.commit(); return _settings(db)
