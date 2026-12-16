"""EM-13-112 Brand enquiry forms. A creator can switch on "Work with me" on their profile; brands (any signed-in adult
account) send a short structured enquiry — brand, contact email, budget band, message — which lands in the creator's
Enquiries inbox (not their DMs). No migration: KV "enq_open"/<creator id> = {on, note}; KV "enq"/<id> = the enquiry.
Rules: creator must have it on; no self, no blocked pairs, no teens either side; one open enquiry per brand→creator;
at most 5 enquiries a day per sender. The contact email is shown only to the creator. Creator can reply-by-status
(new → replied | declined | spam); spam also stops that sender. Enquiries are dropped after 180 days."""
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .leaving import gone_for
from .db import get_db
from . import models as M
from .kvutil import kv_by, kv_ms_col
from .security import current_user
from .perms import perm

router = APIRouter()
from .config_resolver import BASE
BASE["features"].setdefault("brandEnquiries", False)  # server switch, off by default (owner rule for new modules)


def _gate(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "brandEnquiries"): raise HTTPException(403, "Brand enquiries are turned off")
BUDGETS = ("under_10k", "10k_50k", "50k_2l", "2l_plus", "not_sure")
# B23 (hardcoded audit): the words of each budget band come from admin (GET/PUT /admin/brand-enquiries/settings); the bands
# themselves stay fixed so old enquiries keep their meaning. Staff may also leave bands out of the form. Empty = as built.
BUDGET_WORDS = {"under_10k": "Under ₹10k", "10k_50k": "₹10k–50k", "50k_2l": "₹50k–2L", "2l_plus": "₹2L+", "not_sure": "Not sure yet"}


def _words(db: Session) -> tuple[dict, list]:
    r = db.get(M.KV, ("enq_settings", "budgets")); v = (r.value if r else None) or {}
    words = {k: (v.get("labels") or {}).get(k) or BUDGET_WORDS[k] for k in BUDGETS}
    return words, [k for k in BUDGETS if k not in (v.get("hidden") or [])]


class EnqSettingsIn(BaseModel):
    labels: dict[str, str] = Field(default_factory=dict); hidden: list[str] = Field(default_factory=list, max_length=4)
    reason: str = Field(min_length=5, max_length=300)


@router.get("/admin/brand-enquiries/settings")
def get_enq_settings(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    words, shown = _words(db); return {"bands": list(BUDGETS), "labels": words, "shown": shown, "builtIn": BUDGET_WORDS}


@router.put("/admin/brand-enquiries/settings")
def put_enq_settings(b: EnqSettingsIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    if set(b.labels) - set(BUDGETS) or set(b.hidden) - set(BUDGETS): raise HTTPException(400, f"Bands: {', '.join(BUDGETS)}")
    labels = {k: " ".join(v.split()) for k, v in b.labels.items() if v.strip()}
    if any(len(v) > 30 or "<" in v or ">" in v for v in labels.values()): raise HTTPException(400, "Each band's words: plain text, up to 30 characters")
    from .kvutil import kv_put
    from .security import audit
    kv_put(db, "enq_settings", "budgets", {"labels": labels, "hidden": sorted(set(b.hidden))}); audit(db, a.handle, "brand_enquiry.settings", f"{labels} hidden {b.hidden}: {b.reason}"[:500]); db.commit()
    return get_enq_settings(a, db)
STATUSES = ("new", "replied", "declined", "spam")
DAY = 86_400_000; KEEP = 180 * DAY; PER_DAY = 5
EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[a-z]{2,}$", re.I)


def _teen(u: M.User) -> bool: return bool((u.profile or {}).get("teen"))


def _open(db: Session, uid: str) -> dict:
    r = db.get(M.KV, ("enq_open", uid)); return (r.value if r else None) or {"on": False, "note": ""}


@router.get("/users/{uid}/enquiry-form")
def form(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    from .v2common import blocked_between
    t = db.get(M.User, uid)
    if gone_for(u, t) or blocked_between(db, u.id, t.id): raise HTTPException(404, "Not found")
    o = _open(db, uid)
    from .creator_deals import shown_card; is_open = bool(o.get("on")) and not _teen(t)
    return {"open": is_open, "rates": shown_card(db, u, t) if is_open else None, "note": o.get("note") or "", "budgets": _words(db)[1], "budgetLabels": _words(db)[0], "name": t.name}


class OpenIn(BaseModel):
    on: bool
    note: str = Field("", max_length=300)

@router.put("/me/enquiry-form")
def set_open(b: OpenIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    if b.on:
        from .adult import need_adult; need_adult(u, "Brand enquiries are for adult accounts")
    from .kvutil import kv_put
    kv_put(db, "enq_open", u.id, {"on": b.on, "note": b.note.strip()}); db.commit(); return {"on": b.on, "note": b.note.strip()}


class EnqIn(BaseModel):
    brand: str = Field(..., min_length=2, max_length=80)
    email: str = Field(..., max_length=254)
    budget: str = "not_sure"
    message: str = Field(..., min_length=10, max_length=1500)

@router.post("/users/{uid}/enquiries")
def send(uid: str, b: EnqIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    t = db.get(M.User, uid)
    if gone_for(u, t) or t.id == u.id: raise HTTPException(404, "Not found")
    from .adult import is_known_adult
    from .v2common import blocked_between
    if blocked_between(db, u.id, t.id) or not _open(db, uid).get("on") or not is_known_adult(t): raise HTTPException(404, "This creator isn't taking enquiries")
    from .adult import need_adult; need_adult(u, "Brand enquiries are for adult accounts")
    if not EMAIL.match(b.email.strip()): raise HTTPException(400, "Enter a valid contact email")
    if b.budget not in _words(db)[1]: raise HTTPException(400, f"Budget: one of {', '.join(BUDGETS)}")
    now = M.now_ms()
    ns, at = kv_ms_col("enq", "at")
    for r in db.scalars(select(M.KV).where(ns, at < now - KEEP).limit(1000)): db.delete(r)
    mine = [r.value for r in db.scalars(select(M.KV).where(*kv_by("enq", "from", u.id))) if now - r.value.get("at", 0) <= KEEP]
    if any(v["to"] == uid and v["status"] == "spam" for v in mine): raise HTTPException(404, "This creator isn't taking enquiries")
    if any(v["to"] == uid and v["status"] == "new" for v in mine): raise HTTPException(409, "You already have an open enquiry with this creator")
    if sum(1 for v in mine if now - v["at"] < DAY) >= PER_DAY: raise HTTPException(429, "Daily enquiry limit reached — try tomorrow")
    eid = M.nid("enq")
    db.add(M.KV(ns="enq", key=eid, value={"id": eid, "from": u.id, "to": uid, "brand": b.brand.strip(), "email": b.email.strip(), "budget": b.budget,
                                          "message": b.message.strip(), "status": "new", "at": now}))
    from .social_notify import activity
    activity(db, uid, u, "enquiry", f"sent a brand enquiry ({b.brand.strip()[:40]})", "BrandEnquiries", {"id": eid})
    db.commit(); return {"id": eid, "status": "new"}


@router.get("/me/enquiries")
def inbox(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    now = M.now_ms(); out = []
    for r in db.scalars(select(M.KV).where(*kv_by("enq", "to", u.id))):
        v = r.value or {}
        if v.get("status") == "spam" or now - v.get("at", 0) > KEEP: continue
        a = db.get(M.User, v["from"])
        if gone_for(u, a): continue
        out.append({**v, "budgetLabel": _words(db)[0].get(v.get("budget"), v.get("budget")), "from": {"id": a.id, "name": a.name, "handle": a.handle}})
    return sorted(out, key=lambda x: -x["at"])[:200]


@router.get("/me/enquiries/sent")
def sent(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    rows = [dict(r.value) for r in db.scalars(select(M.KV).where(*kv_by("enq", "from", u.id)))]
    for v in rows:
        v.pop("email", None); v["status"] = "declined" if v["status"] == "spam" else v["status"]  # sender never learns they were marked spam
    return sorted(rows, key=lambda x: -x["at"])[:200]


class StatusIn(BaseModel): status: str

@router.post("/me/enquiries/{eid}")
def set_status(eid: str, b: StatusIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    r = db.get(M.KV, ("enq", eid))
    if not r or (r.value or {}).get("to") != u.id: raise HTTPException(404, "Enquiry not found")
    if b.status not in STATUSES[1:]: raise HTTPException(400, "Status: replied, declined or spam")
    r.value = {**r.value, "status": b.status, "decidedAt": M.now_ms()}; db.commit(); return {"status": b.status}
