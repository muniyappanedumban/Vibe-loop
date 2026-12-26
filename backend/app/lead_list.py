"""A business's own customer list gets each new lead (page 99 E080; one ready connection on top of biz_webhooks). features.leadListLink, OFF.
  GET    /business/list-app                     {on, hasKey, hint, sent, state, log}
  PUT    /business/list-app {on, key?, agree}   the business OWNER only, with a fresh identity check (biz_access: like an export). agree: the business answers for these details in its own list
  DELETE /business/list-app                     the key goes at once, and what waits is dropped
The one connection is HubSpot: its documented contacts API, always at the fixed address below, through the same door as the webhooks (public addresses only, no redirect, 5 seconds).
What goes: name, phone, email and town the person gave to THIS business in its own form after ticking "share with this business". Never who they are on LoopVib. Only leads that come after it was switched on, and only when the form told the person so (leadForm.toList, sent back as listSeen).
Asked again just before sending: the switch, the key, the lead still there, the person not leaving. The queue holds only the lead's number. A list that refuses the key is switched off and the owner is told.
WAITS FOR: a key of the business's own list app (a private app with the right to write contacts). NOT TRIED AGAINST THE REAL SERVICE."""
import json, secrets, time
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import biz_webhooks as W, models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .security import audit, current_user

KEY, NS, QNS = "leadListLink", "lead_list", "lead_list_q"
BASE["features"].setdefault(KEY, False); META.setdefault(KEY, ("glow", "vibeloop15", "high", ["adsManager"]))
router = APIRouter(tags=["business-webhooks"])
HOST = "https://api.hubapi.com/crm/objects/2026-09/contacts"      # their dated version (read 26 Dec 2026)
NAME = "HubSpot"


def _on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, KEY) is True
def _cfg(db: Session, adv: str) -> dict:
    r = db.get(M.KV, (NS, adv)); return dict(r.value) if r and isinstance(r.value, dict) else {}

def _halted(db: Session, a) -> bool:
    """Staff stopped this business: nothing of it goes out."""
    from .ad_hold import OFF
    from .enterprise import stopped
    return a.status in OFF or stopped(db, a.id)
def told(db: Session, adv: str) -> bool:
    """Do new leads of this business go to its own list now? The form says so before the person agrees."""
    from .models_ads import Advertiser
    c = _cfg(db, adv); a = db.get(Advertiser, adv) if c.get("on") and c.get("key") else None
    return bool(a and (o := db.get(M.User, a.owner_id)) and _on(db, o) and not _halted(db, a))

def enqueue(db: Session, adv: str, lead: str, seen: bool = False) -> None:
    """In the caller's transaction, no commit. seen: the person read in the form that their details go there too."""
    if seen and told(db, adv): db.add(M.KV(ns=QNS, key="lst_" + secrets.token_hex(8), value={"adv": adv, "lead": lead, "tries": 0, "next": int(time.time())}))

def body_of(d: dict) -> tuple[str, dict] | None:
    """(address, body) for one lead's answers. With an email the same person is changed, not added twice; without one a new contact is made. None: nothing in it the list could hold."""
    p = {k: v for k, v in (("firstname", d.get("name")), ("phone", d.get("phone")), ("city", d.get("city"))) if v}
    if d.get("email"): return HOST + "/batch/upsert", {"inputs": [{"id": d["email"], "idProperty": "email", "properties": {"email": d["email"], **p}}]}
    return (HOST, {"properties": p}) if p.get("firstname") else None

def _log(db: Session, adv: str, say: str, ok: bool = False, lead: str | None = None, **more) -> None:
    r = kv_lock(db, NS, adv, {}); v = dict(r.value or {}); r.value = {**v, "sent": int(v.get("sent") or 0) + ok, "log": [{"at": int(time.time()), "say": say, "lead": lead}, *(v.get("log") or [])][:30], **more}

def send_due(db: Session, post=None, now: int | None = None, budget_s: float = 10.0) -> int:
    """On the schedule loop, beside the webhooks. Each row is leased while it is sent."""
    from .crypto_store import decrypt
    from .leaving import gone_for
    from .models_ads import Advertiser
    from .routes_ad_creatives import AdLead
    post = post or W._post; n = 0; began = time.monotonic()
    while time.monotonic() - began < budget_s:
        t = now or int(time.time()); row = db.scalars(select(M.KV).where(M.KV.ns == QNS, M.KV.value["next"].as_integer() <= t).order_by(M.KV.key).limit(1).with_for_update(skip_locked=True)).first()
        if not row: break
        v = dict(row.value); key = row.key; row.value = {**v, "next": t + W.LEASE, "began": t}; db.commit(); c = _cfg(db, v["adv"]); x = db.get(AdLead, v["lead"]); a = db.get(Advertiser, v["adv"]); owner = db.get(M.User, a.owner_id) if a else None
        def over(say, ok=False, **more):
            if r := db.get(M.KV, (QNS, key)): db.delete(r)
            if a and _cfg(db, v["adv"]): _log(db, v["adv"], say, ok, v["lead"], **more)
            db.commit()
        if not (c.get("on") and c.get("key")) or not owner or gone_for(None, owner) or not _on(db, owner): over("Not sent: the link is off"); continue
        if _halted(db, a): over("Not sent: the business is stopped"); continue
        if not x or x.advertiser_id != v["adv"] or not x.consent or gone_for(None, db.get(M.User, x.user_id)): over("Not sent: the lead is no longer there"); continue
        d = json.loads(decrypt(x.data) or "{}"); b = body_of(d)
        if not b: over("Not sent: the form asked for no name and no email"); continue
        once = not d.get("email")      # nothing there to know the person by: a second try could add them twice
        if once and v.get("began"): over("It stopped half-way. Look in your list, it may be there already"); continue
        head = {"Content-Type": "application/json", "Authorization": f"Bearer {decrypt(c['key'])}"}; db.commit()
        try: code = post(b[0], head, json.dumps(b[1], separators=(",", ":")).encode())
        except Exception: code = 0
        if code in (200, 201): over("Sent", True); n += 1; continue
        if code in (401, 403):
            over(f"{NAME} refused the key. The link is off", on=False); db.add(M.Notice(user_id=a.owner_id, kind="business", title="Your customer list refused the key", body="New leads no longer go there. Make a new key and switch it on again.", route="Business")); db.commit(); continue
        if once and (code in (0, 408) or code >= 500): over("No good answer came. Look in your list, it may be there already"); continue
        if code not in (0, 408, 429) and code < 500: over(f"{NAME} did not take it (answer {code})"); continue
        if v["tries"] >= len(W.BACKOFF): over("Given up: no good answer after six tries"); continue
        if r := db.get(M.KV, (QNS, key)): r.value = {**{k: x for k, x in v.items() if k != "began"}, "tries": v["tries"] + 1, "next": t + W.BACKOFF[v["tries"]]}
        _log(db, v["adv"], "No good answer. Tried again later", lead=v["lead"]); db.commit()
    return n


def _mine(db: Session, u: M.User, owner: bool = False):
    from .routes_advertisers import my_adv
    if not _on(db, u): raise HTTPException(404, "Not available")
    a = my_adv(db, u)
    if owner and a.owner_id != u.id: raise HTTPException(403, "Only the owner of the business can do this")
    return a

@router.get("/business/list-app")
def get_link(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = _mine(db, u); c = _cfg(db, a.id); log = c.get("log") or []
    return {"app": NAME, "owner": a.owner_id == u.id, "on": bool(c.get("on")), "hasKey": bool(c.get("key")), "hint": c.get("hint"), "sent": int(c.get("sent") or 0), "log": log,
            "state": "Needs a key" if not c.get("key") else "Off" if not c.get("on") else "Works" if log and log[0]["say"] == "Sent" else "On, nothing arrived there yet" if not c.get("sent") else log[0]["say"],
            "waits": [] if c.get("key") else [f"A key of your own {NAME} account: a private app there with the right to write contacts (crm.objects.contacts.write)"],
            "note": "Name, phone, email and town go to your own list, only for people who send your form after you switch this on. The form tells them so before they agree. There they are your responsibility: delete them when somebody asks. An email that is in your list already gets the new details."}

class LinkIn(BaseModel): on: bool; key: str | None = Field(None, min_length=8, max_length=300, pattern=r"^[A-Za-z0-9._\-]+$"); agree: bool = False

@router.put("/business/list-app")
def put_link(b: LinkIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .crypto_store import encrypt
    a = _mine(db, u, owner=True); r = kv_lock(db, NS, a.id, {}); v = dict(r.value or {})
    if b.key: v.update(key=encrypt(b.key), hint=b.key[-4:])
    if b.on and not v.get("key"): db.rollback(); raise HTTPException(409, "Add the key of your list first")
    if b.on and not v.get("on") and not b.agree: db.rollback(); raise HTTPException(409, "Say yes first: you answer for these details in your own list")
    r.value = {**v, "on": b.on, "owner": u.id}; audit(db, u.handle, "business.list_app", f"{a.id} on={b.on}{' new key' if b.key else ''}"); db.commit(); return get_link(u, db)

@router.delete("/business/list-app")
def drop_link(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = _mine(db, u, owner=True)
    if r := db.get(M.KV, (NS, a.id)): db.delete(r)
    for q in db.scalars(select(M.KV).where(M.KV.ns == QNS, M.KV.value["adv"].as_string() == a.id)): db.delete(q)
    audit(db, u.handle, "business.list_app", f"{a.id} removed"); db.commit(); return get_link(u, db)
