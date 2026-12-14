"""Business-account enquiry form (EM-15-011). Anyone signed in can send a verified organisation an enquiry from its public
company page; the workspace owner/admins see an inbox and mark each one replied or closed. Contact details are shared only
if the sender ticks shareContact. Enquiries are form data: kept 90 days (owner decision on form retention), pruned lazily.
State: kv ns "org_enquiry", key "<orgId>:<enquiryId>".

  POST /companies/{oid}/enquiries   {subject, message, topic, shareContact}
  GET  /org/enquiries?status=       inbox (owner/admin)
  POST /org/enquiries/{eid}         {status: open|replied|closed, reply?: the answer, kept with the enquiry and sent to who asked}
  GET  /companies/{oid}/enquiries   the caller's own questions to this business, with the answers
"""
import secrets
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .ratelimit import enforce, client_ip

router = APIRouter()
NS = "org_enquiry"
KEEP_MS = 90 * 86_400_000
PER_SENDER_OPEN = 3   # open enquiries one person may have with one organisation


class EnquiryIn(BaseModel):
    subject: str = Field(min_length=3, max_length=120); message: str = Field(min_length=10, max_length=3000)
    topic: str = Field(default="general", pattern="^(general|sales|partnership|support|careers|press)$"); shareContact: bool = False

class StatusIn(BaseModel):
    status: str = Field(pattern="^(open|replied|closed)$"); reply: str | None = Field(default=None, max_length=2000)


def _rows(db: Session, oid: str):
    return db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"{oid}:", autoescape=True))).all()

def prune(db: Session, oid: str | None = None) -> int:
    q = select(M.KV).where(M.KV.ns == NS) if oid is None else select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"{oid}:", autoescape=True))
    old = [r for r in db.scalars(q) if (r.value or {}).get("at", 0) < M.now_ms() - KEEP_MS]
    for r in old: db.delete(r)
    return len(old)


@router.post("/companies/{oid}/enquiries")
def send(oid: str, b: EnquiryIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .adult import need_adult
    from .business_site import one
    from .routes_meetings import check_words
    from .routes_org import _org
    from .routes_trust import assert_not_restricted
    assert_not_restricted(u); need_adult(u, "Business enquiries are for adult accounts")
    enforce("appeal", "enquiry:" + u.id, ip=client_ip(req))
    adv = one(db, u, oid); org = _org(db, oid)
    from .glow_business import allows
    if not allows(db, adv.id, "customerEnquiries"): raise HTTPException(409, "This business isn't taking enquiries right now")
    if adv.owner_id == u.id or u.id in org["members"]: raise HTTPException(400, "You're part of this organisation")
    check_words(b.subject, b.message)
    db.get(M.User, u.id, with_for_update=True)      # several at once, one after the other: the limit below holds
    mine = [r for r in _rows(db, oid) if (r.value or {}).get("from") == u.id and r.value.get("status") == "open"]
    if len(mine) >= PER_SENDER_OPEN: raise HTTPException(429, "You already have open enquiries with this organisation — wait for a reply")
    eid = "enq_" + secrets.token_hex(5)
    val = {"id": eid, "orgId": oid, "from": u.id, "subject": " ".join(b.subject.split()), "message": b.message.strip(), "topic": b.topic,
           "shareContact": b.shareContact, "status": "open", "at": M.now_ms(), "updatedAt": None, "updatedBy": None}
    db.add(M.KV(ns=NS, key=f"{oid}:{eid}", value=val))
    managers = [adv.owner_id, *[k for k, v in org["members"].items() if v.get("role") == "admin"]]
    for uid in managers:
        db.add(M.Notice(user_id=uid, kind="system", title=f"New enquiry: {val['subject'][:80]}", body=f"From {u.name} · {b.topic}", route="OrgEnquiries", params={"enquiryId": eid}))
    audit(db, u.handle, "company.enquiry", f"{oid} {eid} {b.topic}"); db.commit()
    return {"id": eid, "status": "open"}


@router.get("/companies/{oid}/enquiries")
def my_questions(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    mine = [r.value for r in _rows(db, oid) if (r.value or {}).get("from") == u.id and r.value["at"] >= M.now_ms() - KEEP_MS]
    return {"items": [{k: v.get(k) for k in ("id", "subject", "message", "topic", "status", "at", "reply", "repliedAt")} for v in sorted(mine, key=lambda x: -x["at"])]}


def _view(db: Session, v: dict) -> dict:
    s = db.get(M.User, v["from"])
    sender = {"handle": s.handle if s else None, "name": s.name if s else None}
    if v.get("shareContact") and s: sender["email"] = __import__("app.v2common", fromlist=["x"]).real_email(s.email) or None
    return {**{k: v[k] for k in ("id", "subject", "message", "topic", "status", "at", "updatedAt")}, "reply": v.get("reply"), "from": sender}


@router.get("/org/enquiries")
def inbox(status: str = "open", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_org import my_org, _need
    adv, _, role = my_org(db, u); _need(role)
    if prune(db, adv.id): db.commit()
    items = [r.value for r in _rows(db, adv.id) if status == "all" or (r.value or {}).get("status") == status]
    from .leaving import away_sql      # who left, is suspended or is blocked isn't shown
    seen = set(db.scalars(select(M.User.id).where(M.User.id.in_({v["from"] for v in items}), M.User.suspended == False, away_sql(M.User.id, u.id)))) if items else set()  # noqa: E712
    return {"items": [_view(db, v) for v in sorted(items, key=lambda x: -x["at"]) if v["from"] in seen]}


@router.post("/org/enquiries/{eid}")
def set_status(eid: str, b: StatusIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_org import my_org, _need
    adv, _, role = my_org(db, u); _need(role)
    r = db.get(M.KV, (NS, f"{adv.id}:{eid}"), with_for_update=True)
    if not r: raise HTTPException(404, "No such enquiry")
    text = (b.reply or "").strip() if b.status == "replied" else ""
    if text:
        from .routes_meetings import check_words
        from .routes_trust import assert_not_restricted
        assert_not_restricted(u); check_words(text)
        if adv.status in ("suspended", "rejected"): raise HTTPException(403, "Our team closed this business, so it can't reply")
    was = r.value.get("status"); r.value = {**r.value, "status": b.status, "updatedAt": M.now_ms(), "updatedBy": u.handle, **({"reply": text, "repliedAt": M.now_ms()} if text else {})}
    if text or b.status == "replied" != was:      # told once, and again for a new answer
        from .business_notify import enquiry_replied      # R169 s11 (features.bizNotifyReply): its own kind, the person can turn it off
        if not enquiry_replied(db, adv, r.value["from"], r.value["subject"], text):
            db.add(M.Notice(user_id=r.value["from"], kind="system", title=f"{adv.business_name} replied to your enquiry", body=text or r.value["subject"][:120], route="CompanyEnquiry", params={"id": adv.id, "name": adv.business_name}))
    audit(db, u.handle, "org.enquiry_status", f"{eid} {b.status}"); db.commit()
    return _view(db, r.value)
