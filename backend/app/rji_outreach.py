"""RAJI Outreach (owner, 12 Dec): a person's offer, drafted for businesses on LoopVib whose public page has a gap. features.rjiOutreach OFF.

Nothing is sent without the person's tap ("approve all" is a tap too). The person's own switch is OFF until they turn it on, and their OFF wins.
  Source   only live, public business pages on LoopVib (business_page.visible: the same rule as opening the page). No outside lists, no
           scraping, no phone numbers or e-mail: an approved offer is an ordinary first message to the business, through the one send path,
           so blocks, message requests, "friends only" and trust limits all still apply. Never a person who is not a business.
  Gaps     read from the page itself: no opening hours, nothing about the business, no logo, no website, no enquiry or booking form.
  Draft    the free RAJI model on our own server (prefer="server", never an outside provider); when no model answers, a plain template, and
           the item says which it was. The draft is the person's to edit.
  Limits   admin settings: drafts a day, sends a day, office hours (India time) for sending, a business hears from one person once and from anybody at most once per N days.
  Opt-in   (owner, 12 Dec) a business hears from Outreach only while its owner switched on "Accept business offers"
           (POST /rji/outreach/accept); the default is no. Every message ends with how to switch it off, and off ends drafts, sends and follow-ups.
  Leads    GET /rji/outreach/leads: what was sent and whether the business wrote back (read from the chat itself). One follow-up per lead,
           a draft like any other, only after the admin's wait and only while there is no reply (module followUps).
  Admin    modules {drafts, followUps} each with its own switch, limits, states where it is open, a person's own limits or a hold.
  Audit    every scan, send, skip and opt-out is written to the audit log; staff read it at GET /admin/rji/outreach/log.
  GET/PUT /rji/outreach      POST /rji/outreach/scan      PUT /rji/outreach/items/{iid} {draft}      POST /rji/outreach/items/{iid}/skip
  POST /rji/outreach/approve {ids | all}      POST /rji/outreach/accept {on}      GET /rji/outreach/leads      POST /rji/outreach/items/{iid}/followup
  PUT /admin/rji/outreach/people/{uid}           GET/PUT /admin/rji/outreach      GET /admin/rji/outreach/log
KV ns "outreach": "cfg" · "me:<uid>" {on, offer, autoScan} · "q:<uid>" {items} · "seen:<uid>" {ids} · "day:<uid>" {day, drafts, sends};
"lim:<uid>" (staff: a person's own limits or hold); ns "outreach_ok"/<org id> (the business owner said yes) · "outreach_got"/<org id> {at} (the last offer it received)."""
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
META["rjiOutreach"] = ("rji", "vibeloop10", "high", ["rji"])
router = APIRouter()
log = logging.getLogger(__name__)
IST = timezone(timedelta(hours=5, minutes=30))
NS, OK, GOT, DAY = "outreach", "outreach_ok", "outreach_got", 86_400_000
DEFAULTS = {"draftsPerDay": 10, "sendsPerDay": 10, "perBusinessDays": 30, "queueMax": 50, "autoScan": True, "fromHour": 9, "toHour": 19,
            "modules": {"drafts": True, "followUps": False}, "followUpDays": 3, "regions": []}      # regions: state names; empty = every state
GAPS = {"hours": "no opening hours", "about": "nothing written about the business", "logo": "no logo", "website": "no website", "form": "no enquiry or booking form"}
STOP = "Don't want offers like this? Open RAJI, then Outreach, and switch off Accept business offers."


def cfg(db: Session) -> dict:
    r = db.get(M.KV, (NS, "cfg")); v = r.value if r else {}
    return {**DEFAULTS, **v, "modules": {**DEFAULTS["modules"], **(v.get("modules") or {})}}

def limits_of(db: Session, uid: str, c: dict) -> dict:
    """The admin's limits, or this person's own where staff set them. hold: staff stopped Outreach for this person."""
    r = db.get(M.KV, (NS, f"lim:{uid}")); v = r.value if r else {}
    return {"draftsPerDay": int(v.get("draftsPerDay", c["draftsPerDay"])), "sendsPerDay": int(v.get("sendsPerDay", c["sendsPerDay"])), "hold": v.get("hold") is True}

def accepts(db: Session, oid: str) -> bool: return db.get(M.KV, (OK, oid)) is not None

def me_of(db: Session, uid: str) -> dict:
    r = db.get(M.KV, (NS, f"me:{uid}")); return {"on": False, "offer": "", "autoScan": False, **(r.value if r else {})}

def _on(db: Session, u: M.User):
    from .rji_ai import on_for
    if feature(db, u, "rjiOutreach") is not True or not on_for(db, u): raise HTTPException(404, "Not available")

def _mine_on(db: Session, u: M.User) -> dict:
    _on(db, u); m = me_of(db, u.id)
    if not m["on"]: raise HTTPException(403, "Outreach is off in your RAJI settings")
    if len(m["offer"].strip()) < 10: raise HTTPException(422, "Say what you offer first, in a sentence or two")
    c = cfg(db)
    if limits_of(db, u.id, c)["hold"]: raise HTTPException(403, "Outreach is on hold for your account. Ask support.")
    if c["regions"] and ((u.profile or {}).get("state") or "").strip().lower() not in [x.lower() for x in c["regions"]]: raise HTTPException(403, "Outreach is not open in your state yet")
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
        if adv.id in seen or not accepts(db, adv.id): continue      # opt-in: only a business whose owner said yes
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
    return f"Hello {b['name']}, I noticed your LoopVib page has {gaps}. {offer.strip()} Would you like to hear more?"[:900], "template"

def scan(db: Session, u: M.User, m: dict) -> list[dict]:
    c = cfg(db); lim = limits_of(db, u.id, c); row, d = _day(db, u.id); q = kv_lock(db, NS, f"q:{u.id}", {"items": []}); items = deepcopy((q.value or {}).get("items") or [])
    waiting = sum(1 for i in items if i["status"] == "draft"); room = min(lim["draftsPerDay"] - d["drafts"], int(c["queueMax"]) - waiting) if c["modules"]["drafts"] else 0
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
class AcceptIn(BaseModel): on: bool
class FollowIn(BaseModel): draft: str | None = Field(default=None, min_length=10, max_length=900)
class PersonIn(BaseModel): draftsPerDay: int | None = Field(default=None, ge=0, le=100); sendsPerDay: int | None = Field(default=None, ge=0, le=100); hold: bool = False
class ModulesIn(BaseModel): drafts: bool = True; followUps: bool = False
class CfgIn(BaseModel):
    draftsPerDay: int = Field(ge=0, le=100); sendsPerDay: int = Field(ge=0, le=100); perBusinessDays: int = Field(ge=7, le=365)
    queueMax: int = Field(ge=1, le=200); autoScan: bool = True; fromHour: int = Field(default=9, ge=0, le=23); toHour: int = Field(default=19, ge=1, le=24)
    modules: ModulesIn = ModulesIn(); followUpDays: int = Field(default=3, ge=2, le=30); regions: list[str] = Field(default_factory=list, max_length=40)


@router.get("/rji/outreach")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); c = cfg(db); lim = limits_of(db, u.id, c); _, d = _day(db, u.id); db.rollback(); org = _my_org(db, u)
    return {"me": me_of(db, u.id), "items": _queue(db, u.id)[::-1], "gapWords": GAPS,
            "modules": c["modules"], "followUpDays": c["followUpDays"],
            "limits": {"draftsPerDay": lim["draftsPerDay"], "sendsPerDay": lim["sendsPerDay"], "hold": lim["hold"], "fromHour": c["fromHour"], "toHour": c["toHour"], "draftsToday": d["drafts"], "sendsToday": d["sends"]},
            "myBusiness": {"orgId": org.id, "name": org.business_name, "accepts": accepts(db, org.id)} if org else None,
            "note": "Only businesses on LoopVib that accept business offers. Nothing is sent until you approve it. Every message says how to stop."}

@router.put("/rji/outreach")
def put_mine(b: MeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); kv_put(db, NS, f"me:{u.id}", {"on": b.on, "offer": b.offer.strip(), "autoScan": b.autoScan and b.on})
    audit(db, u.handle, "rji.outreach.me", "on" if b.on else "off"); db.commit(); return me_of(db, u.id)

@router.post("/rji/outreach/scan")
def scan_now(req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    m = _mine_on(db, u); enforce_write("assistant", u.id, client_ip(req), db, u); new = scan(db, u, m)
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
    if not accepts(db, adv.id): return "This business does not take offers"
    got = kv_lock(db, GOT, adv.id, {})
    if it.get("kind") == "followup":
        if not c["modules"]["followUps"]: return "Follow-ups are switched off"
        if _replied(db, it.get("convId"), t.id, int(it.get("after") or 0)): return "They already wrote back: answer in the chat"
    elif int((got.value or {}).get("at") or 0) > M.now_ms() - int(c["perBusinessDays"]) * DAY: return "This business had an offer recently"
    try:
        with db.begin_nested():
            conv = open_dm(db, u, t); send_into(db, conv, MsgIn(text=f"{it['draft']}\n\n{STOP}"), u, ref={"type": "outreach"}, defer=True)
    except HTTPException as e: return str(e.detail)
    it["convId"] = conv.id; got.value = {"at": M.now_ms()}; return None

def _replied(db: Session, conv_id: str | None, owner_id: str, after: int) -> bool:
    return bool(conv_id and db.scalar(select(M.ChatMsg.id).where(M.ChatMsg.conv_id == conv_id, M.ChatMsg.sender == owner_id, M.ChatMsg.at > after).limit(1)))

@router.post("/rji/outreach/approve")
def approve(b: ApproveIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _mine_on(db, u); enforce_write("assistant", u.id, client_ip(req), db, u); c = cfg(db); lim = limits_of(db, u.id, c)
    if not b.all and not b.ids: raise HTTPException(422, "Pick the drafts to send")
    if not int(c["fromHour"]) <= _hour() < int(c["toHour"]): raise HTTPException(409, f"Offers go out between {c['fromHour']}:00 and {c['toHour']}:00 India time. Your drafts are kept.")
    row, d = _day(db, u.id); q = kv_lock(db, NS, f"q:{u.id}", {"items": []}); items = deepcopy((q.value or {}).get("items") or []); sent = failed = left = 0
    for it in items:
        if it["status"] != "draft" or not (b.all or it["id"] in b.ids): continue
        if d["sends"] >= lim["sendsPerDay"]: left += 1; continue
        why = _send(db, u, it, c)
        if why: it["status"], it["why"] = "failed", why[:200]; failed += 1
        else: it["status"], it["sentAt"] = "sent", M.now_ms(); d["sends"] += 1; sent += 1
        audit(db, u.handle, "rji.outreach.send", f"{it['orgId']} {it['status']}")
    q.value = {"items": items}; row.value = d; db.commit()
    return {"sent": sent, "failed": failed, "overLimit": left, "items": items[::-1]}

@router.post("/rji/outreach/accept")
def accept(b: AcceptIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The business owner's yes or no to Outreach offers; the default is no. Works even when their own Outreach is off."""
    if feature(db, u, "rjiOutreach") is not True: raise HTTPException(404, "Not available")
    org = _my_org(db, u)
    if not org: raise HTTPException(404, "You have no business here")
    if b.on: kv_put(db, OK, org.id, {"by": u.id, "at": M.now_ms()})
    elif r := db.get(M.KV, (OK, org.id)): db.delete(r)
    audit(db, u.handle, "rji.outreach.accept", f"{org.id} {'on' if b.on else 'off'}"); db.commit(); return {"accepts": b.on}

def _stage(db: Session, it: dict) -> str:
    adv = db.get(A.Advertiser, it["orgId"])
    if not adv or not accepts(db, adv.id): return "stopped"
    return "replied" if _replied(db, it.get("convId"), adv.owner_id, int(it.get("sentAt") or 0)) else "waiting"

@router.get("/rji/outreach/leads")
def leads(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Everybody this person reached, newest first, and where each stands: replied (they wrote in the chat), waiting, or stopped."""
    _on(db, u); c = cfg(db); out = []; wait = int(c["followUpDays"]) * DAY
    for it in _queue(db, u.id)[::-1]:
        if it["status"] != "sent" or it.get("kind") == "followup": continue
        st = _stage(db, it)
        out.append({"id": it["id"], "orgId": it["orgId"], "name": it["name"], "handle": it["handle"], "convId": it.get("convId"), "sentAt": it["sentAt"], "stage": st, "followed": it.get("followed") is True,
                    "canFollowUp": c["modules"]["followUps"] and st == "waiting" and not it.get("followed") and M.now_ms() - it["sentAt"] >= wait})
    return {"items": out, "followUps": c["modules"]["followUps"], "followUpDays": c["followUpDays"]}

@router.post("/rji/outreach/items/{iid}/followup")
def followup(iid: str, b: FollowIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """One follow-up per lead, as a draft: it still waits for the person's approval and goes through the same send checks."""
    _mine_on(db, u); c = cfg(db)
    if not c["modules"]["followUps"]: raise HTTPException(403, "Follow-ups are switched off")
    q = kv_lock(db, NS, f"q:{u.id}", {"items": []}); items = deepcopy((q.value or {}).get("items") or [])
    it = next((i for i in items if i["id"] == iid and i["status"] == "sent" and i.get("kind") != "followup"), None)
    if not it: raise HTTPException(404, "Not found")
    if it.get("followed"): raise HTTPException(409, "You already followed up once")
    if M.now_ms() - it["sentAt"] < int(c["followUpDays"]) * DAY: raise HTTPException(409, f"Wait {c['followUpDays']} days before a follow-up")
    if _stage(db, it) != "waiting": raise HTTPException(409, "No follow-up: they replied or stopped offers")
    text = (b.draft or f"Hello {it['name']}, I wrote a few days ago about my offer. If it is not for you, no problem. Would you like to hear more?").strip()
    it["followed"] = True
    new = {"id": "or_" + secrets.token_hex(6), "kind": "followup", "orgId": it["orgId"], "name": it["name"], "handle": it["handle"], "gaps": [], "convId": it.get("convId"), "after": it["sentAt"],
           "draft": text, "source": "edited" if b.draft else "template", "status": "draft", "at": M.now_ms()}
    q.value = {"items": (items + [new])[-200:]}; audit(db, u.handle, "rji.outreach.followup", it["orgId"]); db.commit(); return new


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
    return {"settings": cfg(db), "on": feature(db, None, "rjiOutreach") is True, "accepting": len(list(db.scalars(select(M.KV.key).where(M.KV.ns == OK)))),
            "people": sum(1 for k in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like("me:%"))) if (k.value or {}).get("on"))}

@router.put("/admin/rji/outreach")
def admin_put(b: CfgIn, db: Session = Depends(get_db), staff=Depends(perm("config"))):
    kv_put(db, NS, "cfg", b.model_dump()); audit(db, staff.handle, "rji.outreach.settings", str(b.model_dump())); db.commit(); return {"settings": cfg(db)}

@router.put("/admin/rji/outreach/people/{uid}")
def admin_person(uid: str, b: PersonIn, db: Session = Depends(get_db), staff=Depends(perm("config"))):
    """A person's own limits, or a hold. It can only limit: it never switches Outreach on for somebody."""
    if not db.get(M.User, uid): raise HTTPException(404, "Not found")
    kv_put(db, NS, f"lim:{uid}", {k: v for k, v in b.model_dump().items() if v is not None})
    audit(db, staff.handle, "rji.outreach.person", f"{uid} {b.model_dump()}"); db.commit(); return {"limits": limits_of(db, uid, cfg(db))}

@router.get("/admin/rji/outreach/log")
def admin_log(db: Session = Depends(get_db), _=Depends(perm("config"))):
    rows = db.scalars(select(M.Audit).where(M.Audit.action.like("rji.outreach.%")).order_by(M.Audit.id.desc()).limit(200))
    return {"items": [{"actor": r.actor, "action": r.action, "detail": r.detail, "at": getattr(r, "at", None)} for r in rows]}
