"""Verified businesses: a directory, their short local updates, and an enquiry form (R114 port of 74cf111b4: routes_directory, routes_business_buzz,
routes_company_enquiry; features.businessPages, OFF). A business's state is the one in its GSTIN, never guessed.
KV biz_update/<org>:<id> = {org, by, kind, text, until, at}; org_enquiry/<org>:<id> = {org, from, subject, message, topic, contact, status, at}. Both go after 90 days."""
import secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.orm import Session, aliased
from . import models as M, models_ads as A
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .geo_india import STATES
from .job_board import _clean
from .kvutil import kv_ms
from .leaving import away_sql
from .perms import perm
from .realtime import feature
from .routes_org import _need, my_org
from .routes_trust import assert_not_restricted
from .security import audit, current_user

router = APIRouter(tags=["business"])
BASE["features"].setdefault("businessPages", False); META["businessPages"] = ("business", "vibeloop2", "normal", [])
UPD, ENQ, DAY = "biz_update", "org_enquiry", 86_400_000; KEEP = 90 * DAY
GST = {code: gst for code, _, _, gst in STATES}; STATE = {gst: code for code, gst in GST.items()}
ORG = aliased(M.KV); GSTIN = ORG.value[("legal", "gstin")].as_string()

def on(u: M.User = Depends(current_user), db: Session = Depends(get_db)) -> M.User:
    if not feature(db, u, "businessPages"): raise HTTPException(404, "Not available")
    return u

def businesses(uid: str):
    """Verified, not stopped, the owner's account is there, and no block between us."""
    return (select(A.Advertiser, GSTIN).join(ORG, and_(ORG.ns == "org", ORG.key == A.Advertiser.id)).join(M.User, M.User.id == A.Advertiser.owner_id)
            .where(ORG.value[("verification", "status")].as_string() == "verified", A.Advertiser.status.not_in(("suspended", "rejected")), M.User.suspended == False, away_sql(A.Advertiser.owner_id, uid)))  # noqa: E712

def in_state(code: str):
    if code.upper() not in GST: raise HTTPException(400, "Unknown state")
    return func.substr(GSTIN, 1, 2) == GST[code.upper()]

def card(a: A.Advertiser, gstin: str | None) -> dict: return {"id": a.id, "name": a.business_name, "category": a.category, "state": STATE.get((gstin or "")[:2])}

def one(db: Session, u: M.User, oid: str):
    r = db.execute(businesses(u.id).where(A.Advertiser.id == oid)).first()
    if not r: raise HTTPException(404, "Company not found")
    return r

@router.get("/companies")
def directory(state: str = Query("", max_length=2), category: str = Query("", max_length=40), q: str = Query("", max_length=80), offset: int = Query(0, ge=0, le=5000), limit: int = Query(30, ge=1, le=50), u: M.User = Depends(on), db: Session = Depends(get_db)):
    s = businesses(u.id)
    if state: s = s.where(in_state(state))
    if category: s = s.where(A.Advertiser.category == category)
    if q.strip(): s = s.where(func.lower(A.Advertiser.business_name).contains(q.strip().lower(), autoescape=True))
    rows = db.execute(s.order_by(func.lower(A.Advertiser.business_name), A.Advertiser.id).offset(offset).limit(limit + 1)).all()
    return {"items": [card(*r) for r in rows[:limit]], "next": offset + limit if len(rows) > limit else None}

def sweep(db: Session) -> int:
    """Hourly (routes_org.expiry_loop): after 90 days both are gone, whether anybody looks or not."""
    n = db.execute(delete(M.KV).where(M.KV.ns.in_((UPD, ENQ)), kv_ms("at") < M.now_ms() - KEEP).execution_options(synchronize_session=False)).rowcount; db.commit(); return n

# ---- updates ----
def live(now: int): return and_(M.KV.ns == UPD, kv_ms("at") > now - KEEP, or_(M.KV.value["until"].as_string().is_(None), kv_ms("until") > now))
def update_json(r: M.KV) -> dict: return {"id": r.key, **{k: r.value.get(k) for k in ("kind", "text", "until", "at")}}

class UpdateIn(BaseModel):
    kind: Literal["news", "offer", "event"] = "news"; text: str = Field(min_length=5, max_length=500); until: int | None = None

@router.post("/org/updates")
def post_update(b: UpdateIn, u: M.User = Depends(on), db: Session = Depends(get_db)):
    assert_not_restricted(u); adv, _, role = my_org(db, u, write=True); _need(role); one(db, u, adv.id); _clean(b.text); now = M.now_ms()      # write=True: two at once, one after the other
    if b.until is None and b.kind != "news": raise HTTPException(400, "An offer or an event needs its last day")
    if b.until is not None and not now < b.until <= now + KEEP: raise HTTPException(400, "The last day is within 90 days")
    mine = [M.KV.ns == UPD, M.KV.key.startswith(adv.id + ":", autoescape=True)]
    if db.scalar(select(func.count()).select_from(M.KV).where(*mine, kv_ms("at") > now - DAY)) >= 5: raise HTTPException(429, "Up to 5 updates a day")
    r = M.KV(ns=UPD, key=f"{adv.id}:{secrets.token_hex(5)}", value={"org": adv.id, "by": u.id, "kind": b.kind, "text": b.text.strip(), "until": b.until, "at": now})
    db.add(r); audit(db, u.handle, "org.update", r.key); db.commit(); return update_json(r)

@router.delete("/org/updates/{bid}")
def delete_update(bid: str, u: M.User = Depends(on), db: Session = Depends(get_db)):
    adv, _, role = my_org(db, u); _need(role); r = db.get(M.KV, (UPD, bid))
    if not r or r.value["org"] != adv.id: raise HTTPException(404, "No such update")
    db.delete(r); db.commit(); return {"ok": True}

@router.get("/companies/{oid}/updates")
def company_updates(oid: str, u: M.User = Depends(on), db: Session = Depends(get_db)):
    a, g = one(db, u, oid); rows = db.scalars(select(M.KV).where(live(M.now_ms()), M.KV.key.startswith(oid + ":", autoescape=True)).order_by(kv_ms("at").desc()).limit(50)).all()
    return {"company": card(a, g), "items": [update_json(r) for r in rows]}

@router.get("/local/business-updates")
def local_updates(state: str = Query("", max_length=2), limit: int = Query(30, ge=1, le=50), u: M.User = Depends(on), db: Session = Depends(get_db)):
    """From businesses in this state (default: the one on my profile)."""
    if not (st := state or (u.state or "")): return {"needsState": True, "items": []}
    rows = db.execute(businesses(u.id).add_columns(M.KV).join(M.KV, M.KV.value["org"].as_string() == A.Advertiser.id).where(live(M.now_ms()), in_state(st)).order_by(kv_ms("at").desc()).limit(limit)).all()
    return {"needsState": False, "items": [{**update_json(r), "company": card(a, g)} for a, g, r in rows]}

@router.post("/admin/business-updates/{bid}/remove")
def staff_remove(bid: str, a: M.User = Depends(perm("content")), db: Session = Depends(get_db)):
    """Reported as biz_update:<id>."""
    r = db.get(M.KV, (UPD, bid))
    if not r: raise HTTPException(404, "No such update")
    db.add(M.Notice(user_id=r.value["by"], kind="system", title="A business update was removed", body="It broke our rules: " + r.value["text"][:120]))
    db.delete(r); audit(db, a.handle, "business_update.remove", bid); db.commit(); return {"ok": True}

# ---- enquiries ----
class EnquiryIn(BaseModel):
    subject: str = Field(min_length=3, max_length=120); message: str = Field(min_length=10, max_length=3000); contact: bool = False      # contact: they may see my e-mail
    topic: Literal["general", "sales", "partnership", "support", "careers", "press"] = "general"

@router.post("/companies/{oid}/enquiries")
def enquire(oid: str, b: EnquiryIn, u: M.User = Depends(on), db: Session = Depends(get_db)):
    assert_not_restricted(u); from .adult import need_adult; need_adult(u, "Business enquiries are for adult accounts")
    a, _ = one(db, u, oid); org = db.get(M.KV, ("org", oid)).value; team = org.get("members") or {}
    if u.id == a.owner_id or u.id in team: raise HTTPException(400, "You're part of this business")
    _clean(f"{b.subject}\n{b.message}"); db.get(M.User, u.id, with_for_update=True); now = M.now_ms(); mine = [M.KV.ns == ENQ, M.KV.value["from"].as_string() == u.id, kv_ms("at") > now - DAY]
    if db.scalar(select(func.count()).select_from(M.KV).where(*mine)) >= 5: raise HTTPException(429, "Up to 5 enquiries a day")
    if db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == ENQ, M.KV.value["from"].as_string() == u.id, M.KV.value["org"].as_string() == oid, M.KV.value["status"].as_string() == "open")): raise HTTPException(409, "You have an open enquiry there. Wait for their answer")
    r = M.KV(ns=ENQ, key=f"{oid}:{secrets.token_hex(5)}", value={"org": oid, "from": u.id, "subject": b.subject.strip(), "message": b.message.strip(), "topic": b.topic, "contact": b.contact, "status": "open", "at": now})
    db.add(r)
    for m in {a.owner_id, *(k for k, v in team.items() if v.get("role") == "admin")}: db.add(M.Notice(user_id=m, kind="system", title="New business enquiry", body=b.subject.strip()))
    db.commit(); return {"id": r.key, "status": "open"}

@router.get("/org/enquiries")
def inbox(status: Literal["open", "replied", "closed"] = "open", u: M.User = Depends(on), db: Session = Depends(get_db)):
    adv, _, role = my_org(db, u); _need(role); mine = [M.KV.ns == ENQ, M.KV.key.startswith(adv.id + ":", autoescape=True)]
    mine.append(kv_ms("at") > M.now_ms() - KEEP)
    rows = db.execute(select(M.KV, M.User).join(M.User, M.User.id == M.KV.value["from"].as_string()).where(*mine, M.KV.value["status"].as_string() == status, M.User.suspended == False, away_sql(M.User.id, u.id)).order_by(kv_ms("at").desc()).limit(100)).all()  # noqa: E712
    return {"items": [{"id": r.key, **{k: r.value[k] for k in ("subject", "message", "topic", "status", "at")}, "from": {"handle": p.handle, "name": p.name, **({"email": p.email} if r.value["contact"] else {})}} for r, p in rows]}

class StatusIn(BaseModel): status: Literal["open", "replied", "closed"]

@router.post("/org/enquiries/{eid}")
def answer(eid: str, b: StatusIn, u: M.User = Depends(on), db: Session = Depends(get_db)):
    adv, _, role = my_org(db, u); _need(role); r = db.get(M.KV, (ENQ, eid), with_for_update=True)
    if not r or r.value["org"] != adv.id: raise HTTPException(404, "No such enquiry")
    if b.status == "replied" != r.value["status"]: db.add(M.Notice(user_id=r.value["from"], kind="system", title=f"{adv.business_name} answered your enquiry", body=r.value["subject"]))
    r.value = {**r.value, "status": b.status}; db.commit(); return {"id": eid, "status": b.status}
