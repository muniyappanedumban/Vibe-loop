"""RJI Outreach (owner, 12 Dec): a person's offer, drafted for businesses on VibeLoop whose public page has a gap. features.rjiOutreach OFF.

Nothing is sent without the person's tap ("approve all" is a tap too). The person's own switch is OFF until they turn it on, and their OFF wins.
  Source   only live, public business pages on VibeLoop (business_page.visible: the same rule as opening the page). No outside lists, no
           scraping, no phone numbers or e-mail: an approved offer is an ordinary first message to the business, through the one send path,
           so blocks, message requests, "friends only" and trust limits all still apply. Never a person who is not a business.
  Gaps     read from the page itself: no opening hours, nothing about the business, no logo, no website, no enquiry or booking form.
  Draft    the free RJI model on our own server (prefer="server", never an outside provider); when no model answers, a plain template, and
           the item says which it was. The draft is the person's to edit.
  Limits   admin settings: drafts a day, sends a day, office hours (India time) for sending, a business hears from one person once and from anybody at most once per N days.
  Opt-out  every message ends with how to stop; a business owner's stop (POST /rji/outreach/optout) ends drafts and sends to that business.
  Audit    every scan, send, skip and opt-out is written to the audit log; staff read it at GET /admin/rji/outreach/log.
  GET/PUT /rji/outreach      POST /rji/outreach/scan      PUT /rji/outreach/items/{iid} {draft}      POST /rji/outreach/items/{iid}/skip
  POST /rji/outreach/approve {ids | all}      POST /rji/outreach/optout {off}      GET/PUT /admin/rji/outreach      GET /admin/rji/outreach/log
KV ns "outreach": "cfg" · "me:<uid>" {on, offer, autoScan} · "q:<uid>" {items} · "seen:<uid>" {ids} · "day:<uid>" {day, drafts, sends};
ns "outreach_off"/<org id> (the business said stop) · "outreach_got"/<org id> {at} (the last offer it received)."""
import logging
from copy import deepcopy
import secrets
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_ads as A
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock, kv_put
from .perms import perm
from .ratelimit import client_ip, enforce_write
from .realtime import feature
from .security import audit, current_user

BASE["features"].setdefault("rjiOutreach", False)
META["rjiOutreach"] = ("rji", "vibeloop10", "high", [])
router = APIRouter()
log = logging.getLogger(__name__)
IST = timezone(timedelta(hours=5, minutes=30))
NS, OFF, GOT, DAY = "outreach", "outreach_off", "outreach_got", 86_400_000
DEFAULTS = {"draftsPerDay": 10, "sendsPerDay": 10, "perBusinessDays": 30, "queueMax": 50, "autoScan": True, "fromHour": 9, "toHour": 19}
GAPS = {"hours": "no opening hours", "about": "nothing written about the business", "logo": "no logo", "website": "no website", "form": "no enquiry or booking form"}
STOP = "Don't want offers like this? Open RJI AI, then Outreach, and switch off offers for your business."


def cfg(db: Session) -> dict:
    r = db.get(M.KV, (NS, "cfg")); return {**DEFAULTS, **(r.value if r else {})}

def me_of(db: Session, uid: str) -> dict:
    r = db.get(M.KV, (NS, f"me:{uid}")); return {"on": False, "offer": "", "autoScan": False, **(r.value if r else {})}

def _on(db: Session, u: M.User):
    from .rji_ai import on_for
    if feature(db, u, "rjiOutreach") is not True or not on_for(db, u): raise HTTPException(404, "Not available")

def _mine_on(db: Session, u: M.User) -> dict:
    _on(db, u); m = me_of(db, u.id)
    if not m["on"]: raise HTTPException(403, "Outreach is off in your RJI AI settings")
    if len(m["offer"].strip()) < 10: raise HTTPException(422, "Say what you offer first, in a sentence or two")
    return m

def _hour() -> int: return datetime.now(IST).hour      # office hours are India time

def _today() -> str: return datetime.now(timezone.utc).strftime("%Y-%m-%d")

def _day(db: Session, uid: str):
    row = kv_lock(db, NS, f"day:{uid}", {}); v = dict(row.value or {})
    if v.get("day") != _today(): v = {"day": _today(), "drafts": 0, "sends": 0}
    return row, v

def _my_org(db: Session, u: M.User) -> A.Advertiser | None: return db.scalar(select(A.Advertiser).where(A.Advertiser.owner_id == u.id))

def gaps_of(db: Session, adv: A.Advertiser, p: dict) -> list[str]:
    from .routes_leadforms import LeadForm
    g = [k for k in ("hours", "about", "logo") if not p.get(k) or (k == "hours" and not any(p["hours"]))]
    if not (adv.website or "").strip(): g.append("website")
    if not db.scalar(select(LeadForm.id).where(LeadForm.owner_id == adv.owner_id, LeadForm.status == "active").limit(1)): g.append("form")
    return g

def find(db: Session, u: M.User, n: int, c: dict) -> list[dict]:
    """Up to n businesses this person may see, with a gap, that did not say stop, did not hear from this person and not from anybody lately."""
    from .business_page import CLOSED, visible
    seen = set((db.get(M.KV, (NS, f"seen:{u.id}")) or M.KV(value={})).value.get("ids") or []); out, since = [], M.now_ms() - int(c["perBusinessDays"]) * DAY
    for adv in db.scalars(select(A.Advertiser).where(A.Advertiser.status.notin_(CLOSED), A.Advertiser.owner_id != u.id).order_by(A.Advertiser.at.desc()).limit(400)):
        if len(out) >= n: break
        if adv.id in seen or db.get(M.KV, (OFF, adv.id)): continue
        got = db.get(M.KV, (GOT, adv.id))
        if got and int((got.value or {}).get("at") or 0) > since: continue
        p = visible(db, adv, u)
        if not p: continue
        g = gaps_of(db, adv, p)
        if g: out.append({"orgId": adv.id, "name": adv.business_name, "handle": "@" + p["handle"], "gaps": g})
    return out

def draft_for(db: Session, u: M.User, offer: str, b: dict) -> tuple[str, str]:
    """(text, source). The free server model only; a plain template when none answers. Never an outside provider."""
    gaps = ", ".join(GAPS[g] for g in b["gaps"])
    try:
        from .rji_models import generate
        from .rji_plans import tier_of
        r = generate(db, u, tier_of(db, u), [
            {"role": "system", "text": "Write one short, polite first message from a person to a business, under 60 words, plain text, no emoji, no promises, no prices "
                                       "that were not given, no claims about the business beyond the gaps listed. Offer help once and ask if they would like to hear more."},
            {"role": "user", "text": f"Business: {b['name']}. Its public page has: {gaps}. What I offer: {offer}"}], prefer="server")
        if r and (t := (r.get("text") or "").strip()): return t[:900], "model"
    except Exception: log.exception("rji outreach draft")
    return f"Hello {b['name']}, I noticed your VibeLoop page has {gaps}. {offer.strip()} Would you like to hear more?"[:900], "template"

def scan(db: Session, u: M.User, m: dict) -> list[dict]:
    c = cfg(db); row, d = _day(db, u.id); q = kv_lock(db, NS, f"q:{u.id}", {"items": []}); items = deepcopy((q.value or {}).get("items") or [])
    waiting = sum(1 for i in items if i["status"] == "draft"); room = min(int(c["draftsPerDay"]) - d["drafts"], int(c["queueMax"]) - waiting)
    new = []
    for b in find(db, u, max(room, 0), c):
        text, src = draft_for(db, u, m["offer"], b)
        new.append({**b, "id": "or_" + secrets.token_hex(6), "draft": text, "source": src, "status": "draft", "at": M.now_ms()})
    if new:
        s = kv_lock(db, NS, f"seen:{u.id}", {"ids": []}); s.value = {"ids": (list((s.value or {}).get("ids") or []) + [b["orgId"] for b in new])[-2000:]}
        q.value = {"items": (items + new)[-200:]}; d["drafts"] += len(new); row.value = d
    audit(db, u.handle, "rji.outreach.scan", f"{len(new)} drafts"); db.commit(); return new

def _queue(db: Session, uid: str) -> list[dict]:
    r = db.get(M.KV, (NS, f"q:{uid}"), populate_existing=True); return list((r.value or {}).get("items") or []) if r else []


class MeIn(BaseModel): on: bool; offer: str = Field(default="", max_length=300); autoScan: bool = False
class DraftIn(BaseModel): draft: str = Field(min_length=10, max_length=900)
class ApproveIn(BaseModel): ids: list[str] = Field(default_factory=list, max_length=50); all: bool = False
class OptIn(BaseModel): off: bool
class CfgIn(BaseModel):
    draftsPerDay: int = Field(ge=0, le=100); sendsPerDay: int = Field(ge=0, le=100); perBusinessDays: int = Field(ge=7, le=365)
    queueMax: int = Field(ge=1, le=200); autoScan: bool = True; fromHour: int = Field(default=9, ge=0, le=23); toHour: int = Field(default=19, ge=1, le=24)


@router.get("/rji/outreach")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); c = cfg(db); _, d = _day(db, u.id); db.rollback(); org = _my_org(db, u)
    return {"me": me_of(db, u.id), "items": _queue(db, u.id)[::-1], "gapWords": GAPS,
            "limits": {"draftsPerDay": c["draftsPerDay"], "sendsPerDay": c["sendsPerDay"], "draftsToday": d["drafts"], "sendsToday": d["sends"]},
            "myBusiness": {"orgId": org.id, "name": org.business_name, "offersOff": db.get(M.KV, (OFF, org.id)) is not None} if org else None,
            "note": "Only businesses on VibeLoop with a public page. Nothing is sent until you approve it. Every message says how to stop."}

@router.put("/rji/outreach")
def put_mine(b: MeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); kv_put(db, NS, f"me:{u.id}", {"on": b.on, "offer": b.offer.strip(), "autoScan": b.autoScan and b.on})
    audit(db, u.handle, "rji.outreach.me", "on" if b.on else "off"); db.commit(); return me_of(db, u.id)

@router.post("/rji/outreach/scan")
def scan_now(req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    m = _mine_on(db, u); enforce_write("assistant", u.id, client_ip(req)); new = scan(db, u, m)
    return {"added": len(new), "items": _queue(db, u.id)[::-1]}

def _item(db: Session, u: M.User, iid: str):
    q = kv_lock(db, NS, f"q:{u.id}", {"items": []}); items = deepcopy((q.value or {}).get("items") or [])
    it = next((i for i in items if i["id"] == iid), None)
    if not it: raise HTTPException(404, "Not found")
    if it["status"] != "draft": raise HTTPException(409, "This one is already " + it["status"])
    return q, items, it

@router.put("/rji/outreach/items/{iid}")
def edit(iid: str, b: DraftIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); q, items, it = _item(db, u, iid); it["draft"], it["source"] = b.draft.strip(), "edited"; q.value = {"items": items}; db.commit(); return it

@router.post("/rji/outreach/items/{iid}/skip")
def skip(iid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); q, items, it = _item(db, u, iid); it["status"] = "skipped"; q.value = {"items": items}
    audit(db, u.handle, "rji.outreach.skip", it["orgId"]); db.commit(); return it

def _send(db: Session, u: M.User, it: dict, c: dict) -> str | None:
    """None when sent, else why not (the server's own words). The business may have said stop, or heard from somebody, since the draft."""
    from .business_page import visible
    from .routes_chat import MsgIn, open_dm, send_into
    adv = db.get(A.Advertiser, it["orgId"]); t = db.get(M.User, adv.owner_id) if adv else None
    if not adv or not t or not visible(db, adv, u): return "This business page is no longer open"
    if db.get(M.KV, (OFF, adv.id)): return "This business does not take offers"
    got = kv_lock(db, GOT, adv.id, {})
    if int((got.value or {}).get("at") or 0) > M.now_ms() - int(c["perBusinessDays"]) * DAY: return "This business had an offer recently"
    try:
        with db.begin_nested():
            conv = open_dm(db, u, t); send_into(db, conv, MsgIn(text=f"{it['draft']}\n\n{STOP}"), u, ref={"type": "outreach"}, defer=True)
    except HTTPException as e: return str(e.detail)
    got.value = {"at": M.now_ms()}; return None

@router.post("/rji/outreach/approve")
def approve(b: ApproveIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _mine_on(db, u); enforce_write("assistant", u.id, client_ip(req)); c = cfg(db)
    if not b.all and not b.ids: raise HTTPException(422, "Pick the drafts to send")
    if not int(c["fromHour"]) <= _hour() < int(c["toHour"]): raise HTTPException(409, f"Offers go out between {c['fromHour']}:00 and {c['toHour']}:00 India time. Your drafts are kept.")
    row, d = _day(db, u.id); q = kv_lock(db, NS, f"q:{u.id}", {"items": []}); items = deepcopy((q.value or {}).get("items") or []); sent = failed = left = 0
    for it in items:
        if it["status"] != "draft" or not (b.all or it["id"] in b.ids): continue
        if d["sends"] >= int(c["sendsPerDay"]): left += 1; continue
        why = _send(db, u, it, c)
        if why: it["status"], it["why"] = "failed", why[:200]; failed += 1
        else: it["status"], it["sentAt"] = "sent", M.now_ms(); d["sends"] += 1; sent += 1
        audit(db, u.handle, "rji.outreach.send", f"{it['orgId']} {it['status']}")
    q.value = {"items": items}; row.value = d; db.commit()
    return {"sent": sent, "failed": failed, "overLimit": left, "items": items[::-1]}

@router.post("/rji/outreach/optout")
def optout(b: OptIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The business owner's stop. Works even when their own Outreach is off, and while the module is on at all."""
    if feature(db, u, "rjiOutreach") is not True: raise HTTPException(404, "Not available")
    org = _my_org(db, u)
    if not org: raise HTTPException(404, "You have no business here")
    if b.off: kv_put(db, OFF, org.id, {"by": u.id, "at": M.now_ms()})
    elif r := db.get(M.KV, (OFF, org.id)): db.delete(r)
    audit(db, u.handle, "rji.outreach.optout", f"{org.id} {'off' if b.off else 'on'}"); db.commit(); return {"offersOff": b.off}


def run_auto(db: Session) -> int:
    """From the rji loop, hourly: a scan for everybody who asked for it (autoScan). It only drafts; sending always waits for the person."""
    c = cfg(db); n = 0
    if not c["autoScan"]: return 0
    for key in list(db.scalars(select(M.KV.key).where(M.KV.ns == NS, M.KV.key.like("me:%")))):
        try:
            u = db.get(M.User, key[3:]); m = me_of(db, key[3:])
            if not u or not (m["on"] and m["autoScan"]) or len(m["offer"]) < 10: continue
            from .rji_ai import on_for
            if feature(db, u, "rjiOutreach") is not True or not on_for(db, u): continue
            n += len(scan(db, u, m))
        except Exception: db.rollback(); log.exception("rji outreach auto %s", key)
    return n


@router.get("/admin/rji/outreach")
def admin_get(db: Session = Depends(get_db), _=Depends(perm("config"))):
    return {"settings": cfg(db), "on": BASE["features"].get("rjiOutreach") is True, "optedOut": len(list(db.scalars(select(M.KV.key).where(M.KV.ns == OFF)))),
            "people": sum(1 for k in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like("me:%"))) if (k.value or {}).get("on"))}

@router.put("/admin/rji/outreach")
def admin_put(b: CfgIn, db: Session = Depends(get_db), staff=Depends(perm("config"))):
    kv_put(db, NS, "cfg", b.model_dump()); audit(db, staff.handle, "rji.outreach.settings", str(b.model_dump())); db.commit(); return {"settings": cfg(db)}

@router.get("/admin/rji/outreach/log")
def admin_log(db: Session = Depends(get_db), _=Depends(perm("config"))):
    rows = db.scalars(select(M.Audit).where(M.Audit.action.like("rji.outreach.%")).order_by(M.Audit.id.desc()).limit(200))
    return {"items": [{"actor": r.actor, "action": r.action, "detail": r.detail, "at": getattr(r, "at", None)} for r in rows]}
