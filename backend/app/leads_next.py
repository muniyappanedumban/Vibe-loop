"""Leads group of the 45 ideas (owner yes 21 Dec via vl1). Each part has its own switch, all OFF; Feature Center adds per person and per state.
Extends lead forms (routes_leadforms), lead_plus (team, quality: now with hot/warm/cold) and lead_more (tags, tasks, same person: the merge).
Already there, not built again: same-person merge (lead_more), counter QR (placement "qr"), statuses, form templates.

  leadCallback    PUT  /lead-forms/{fid}/callback {slots}           the owner's call-back times; GET is open to the person who answered
                  POST /lead-responses/{rid}/callback {slot}        the person who answered picks one; the team sees it on the board
  leadWaiting     GET  /business/leads/waiting                      answers still new after the admin's hours (default 2), oldest first
  leadQuote       POST /lead-forms/{fid}/responses/{rid}/quote      items, GST %, total; kept with the answer (KV), shareable text
  leadBoard       GET  /lead-forms/{fid}/board                      counts and ids by step (new, contacted, interested, converted, ...)
  leadLeague      GET  /business/leads/league                       converted answers per team member over 7 days
  leadConsent     GET  /lead-forms/{fid}/responses/{rid}/consent    when the person agreed to what, and when a welcome went
  leadFestival    GET  /lead-templates/festival               ready words for Diwali, Pongal, Onam, Eid, Christmas, Durga Puja
  leadCostAlert   GET|PUT /lead-forms/{fid}/cost-alert {maxPaise}  cost per lead so far against the owner's limit
Answers are never shown here; only ids, steps, times and counts. Admin: GET|PUT /admin/leads/next {waitHours} (marketing.*)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .kvutil import kv_put
from .perms import perm
from .realtime import feature
from .security import audit, current_user
from .config_resolver import BASE
from .feature_registry import META

router = APIRouter(tags=["leads-next"])
KEYS = ("leadCallback", "leadWaiting", "leadQuote", "leadBoard", "leadLeague", "leadConsent", "leadFestival", "leadCostAlert")
for _k in KEYS: BASE["features"].setdefault(_k, False); META.setdefault(_k, ("leads", "vibeloop4", "normal", []))
NS = "leadsNext"; HOUR = 3_600_000


def _kv(db: Session, key: str) -> dict: r = db.get(M.KV, (NS, key)); return dict(r.value) if r and isinstance(r.value, dict) else {}
def _need(db: Session, u: M.User, k: str) -> None:
    if feature(db, u, k) is not True: raise HTTPException(404, "Not available")


def _form(db: Session, fid: str, u: M.User, k: str):
    _need(db, u, k)
    from .routes_leadforms import _on, _own
    _on(db, u); return _own(db, fid, u)


def _resp(db: Session, f, rid: str):
    from .routes_leadforms import LeadResponse
    r = db.get(LeadResponse, rid)
    if not r or r.form_id != f.id: raise HTTPException(404, "No such answer")
    return r


class SlotsIn(BaseModel): slots: list[str] = Field(default_factory=list, max_length=12)


@router.put("/lead-forms/{fid}/callback")
def set_slots(fid: str, b: SlotsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    f = _form(db, fid, u, "leadCallback"); slots = [s.strip()[:40] for s in b.slots if s.strip()]
    kv_put(db, NS, "slots:" + f.id, {"slots": slots}); db.commit(); return {"slots": slots}


@router.get("/lead-forms/{fid}/callback")
def get_slots(fid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "leadCallback"); return {"slots": _kv(db, "slots:" + fid).get("slots", [])}


class PickIn(BaseModel): slot: str = Field(min_length=1, max_length=40)


@router.post("/lead-responses/{rid}/callback")
def pick_slot(rid: str, b: PickIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Only the person who answered picks; the time must be one the owner offered."""
    _need(db, u, "leadCallback")
    from .routes_leadforms import LeadResponse
    r = db.get(LeadResponse, rid)
    if not r or r.user_id != u.id: raise HTTPException(404, "No such answer")
    if b.slot not in _kv(db, "slots:" + r.form_id).get("slots", []): raise HTTPException(400, "Pick one of the offered times")
    kv_put(db, NS, "cb:" + rid, {"slot": b.slot, "at": M.now_ms()}); db.commit(); return {"slot": b.slot}


def _mine_ids(u: M.User):
    from .routes_leadforms import LeadForm
    return select(LeadForm.id).where(LeadForm.owner_id == u.id)


@router.get("/business/leads/waiting")
def waiting(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "leadWaiting")
    from .routes_leadforms import LeadResponse
    hours = int(_kv(db, "cfg").get("waitHours") or 2); cut = M.now_ms() - hours * HOUR
    rows = db.execute(select(LeadResponse.id, LeadResponse.form_id, LeadResponse.at).where(LeadResponse.form_id.in_(_mine_ids(u)), LeadResponse.status.in_(("new", "assigned")),
                                                                                       LeadResponse.at <= cut, LeadResponse.purge_at > M.now_ms()).order_by(LeadResponse.at).limit(100)).all()
    return {"hours": hours, "items": [{"id": i, "form": f, "at": a, "waitingHours": (M.now_ms() - a) // HOUR} for i, f, a in rows],
            "draft": "Hello, thank you for your interest. When is a good time to call you?"}


class Item(BaseModel): name: str = Field(min_length=1, max_length=80); qty: int = Field(ge=1, le=10000); price: int = Field(ge=0, le=100_000_000)
class QuoteIn(BaseModel): items: list[Item] = Field(min_length=1, max_length=30); gstPct: float = Field(0, ge=0, le=40); note: str = Field("", max_length=200)


@router.post("/lead-forms/{fid}/responses/{rid}/quote")
def quote(fid: str, rid: str, b: QuoteIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    f = _form(db, fid, u, "leadQuote"); r = _resp(db, f, rid)
    sub = sum(i.qty * i.price for i in b.items); gst = round(sub * b.gstPct / 100); total = sub + gst
    lines = [f"{i.name} x {i.qty}: ₹{i.qty * i.price / 100:,.2f}" for i in b.items]
    text = "\n".join([f"Quote from {f.name}", *lines, f"GST {b.gstPct:g}%: ₹{gst / 100:,.2f}", f"Total: ₹{total / 100:,.2f}", *([b.note.strip()] if b.note.strip() else [])])
    v = {"items": [i.model_dump() for i in b.items], "gstPct": b.gstPct, "subtotal": sub, "gst": gst, "total": total, "at": M.now_ms()}
    kv_put(db, NS, "q:" + r.id, v); audit(db, u.handle, "leads.quote", f"{r.id} {total}"); db.commit()
    return {**v, "text": text}


STEPS = ("new", "assigned", "contacted", "interested", "qualified", "converted", "no_interest", "closed")


@router.get("/lead-forms/{fid}/board")
def board(fid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    f = _form(db, fid, u, "leadBoard")
    from .routes_leadforms import LeadResponse
    rows = db.execute(select(LeadResponse.id, LeadResponse.status, LeadResponse.assignee, LeadResponse.at).where(LeadResponse.form_id == f.id, LeadResponse.purge_at > M.now_ms())
                      .order_by(LeadResponse.at.desc()).limit(500)).all()
    cols = {s: [] for s in STEPS}
    for i, s, a, at in rows: cols.setdefault(s, []).append({"id": i, "assignee": a, "at": at, "callback": _kv(db, "cb:" + i).get("slot")})
    return {"columns": [{"step": s, "items": cols[s][:100], "count": len(cols[s])} for s in cols]}


@router.get("/business/leads/league")
def league(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "leadLeague")
    from .routes_leadforms import LeadResponse
    rows = db.execute(select(LeadResponse.assignee, func.count()).where(LeadResponse.form_id.in_(_mine_ids(u)), LeadResponse.status == "converted",
                                                                        LeadResponse.at >= M.now_ms() - 7 * 24 * HOUR, LeadResponse.assignee.is_not(None)).group_by(LeadResponse.assignee).order_by(func.count().desc())).all()
    names = dict(db.execute(select(M.User.id, M.User.handle).where(M.User.id.in_([a for a, _ in rows]))).all()) if rows else {}
    return {"days": 7, "items": [{"rank": n + 1, "member": names.get(a, a), "won": c} for n, (a, c) in enumerate(rows)]}


@router.get("/lead-forms/{fid}/responses/{rid}/consent")
def consent(fid: str, rid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    f = _form(db, fid, u, "leadConsent"); r = _resp(db, f, rid)
    ev = [{"what": "Answered the form", "at": r.at}]
    if r.marketing_opt_in: ev.append({"what": "Agreed to messages from this business", "at": r.at})
    if (cb := _kv(db, "cb:" + r.id)): ev.append({"what": f"Picked a call-back time: {cb['slot']}", "at": cb["at"]})
    return {"canMessage": bool(r.marketing_opt_in), "events": ev}


FESTIVALS = [
    {"id": "diwali", "name": "Diwali", "purpose": "Diwali offers: tell us what you would like and we will call you", "thanks": "Happy Diwali! We will reach you soon."},
    {"id": "pongal", "name": "Pongal", "purpose": "Pongal specials for your family", "thanks": "Pongal greetings! We will reach you soon."},
    {"id": "onam", "name": "Onam", "purpose": "Onam sadya and offers: book your place", "thanks": "Happy Onam! We will reach you soon."},
    {"id": "eid", "name": "Eid", "purpose": "Eid offers: tell us what you need", "thanks": "Eid Mubarak! We will reach you soon."},
    {"id": "christmas", "name": "Christmas", "purpose": "Christmas orders and offers", "thanks": "Merry Christmas! We will reach you soon."},
    {"id": "durga_puja", "name": "Durga Puja", "purpose": "Puja specials: tell us your plan", "thanks": "Shubho Pujo! We will reach you soon."}]


@router.get("/lead-templates/festival")
def festival(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "leadFestival"); return {"items": FESTIVALS}


class CostIn(BaseModel): maxPaise: int = Field(ge=0, le=10_000_000)


def _cost(db: Session, f) -> dict:
    from .routes_leadforms import LeadResponse
    from .models_ads import AdWalletEntry
    n = db.scalar(select(func.count()).select_from(LeadResponse).where(LeadResponse.form_id == f.id)) or 0
    spent = -(db.scalar(select(func.coalesce(func.sum(AdWalletEntry.amount), 0)).where(AdWalletEntry.idem.in_(select(func.concat("lead:", LeadResponse.id)).where(LeadResponse.form_id == f.id)))) or 0)
    mx = int(_kv(db, "cost:" + f.id).get("maxPaise") or 0); per = spent // n if n else 0
    return {"leads": n, "spent": spent, "perLead": per, "maxPaise": mx, "over": bool(mx and per > mx)}


@router.get("/lead-forms/{fid}/cost-alert")
def cost_get(fid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _cost(db, _form(db, fid, u, "leadCostAlert"))


@router.put("/lead-forms/{fid}/cost-alert")
def cost_put(fid: str, b: CostIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    f = _form(db, fid, u, "leadCostAlert"); kv_put(db, NS, "cost:" + f.id, {"maxPaise": b.maxPaise}); db.commit(); return _cost(db, f)


class CfgIn(BaseModel): waitHours: int = Field(2, ge=1, le=72); reason: str = Field(min_length=3, max_length=300)


@router.get("/admin/leads/next")
def admin_get(a: M.User = Depends(perm("marketing.read")), db: Session = Depends(get_db)): return {"waitHours": 2, **_kv(db, "cfg")}


@router.put("/admin/leads/next")
def admin_put(b: CfgIn, a: M.User = Depends(perm("marketing.write")), db: Session = Depends(get_db)):
    kv_put(db, NS, "cfg", {"waitHours": b.waitHours}); audit(db, a.handle, "leads.next.cfg", b.reason[:200]); db.commit(); return admin_get(a, db)
