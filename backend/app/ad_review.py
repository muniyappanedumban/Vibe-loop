"""Ads Desk review controls (owner 28 Nov 2026, Enterprise Ads spec §17; vlq — vibeloop6). Extends the existing
POST /admin/campaigns/{id}/review (approve / reject / request_changes / pause / resume / cancel); no second review system,
no migration (campaign.status is a string; holds, archive info and assignment live in KV ns "adreview").

  GET  /admin/ad-review/meta                         reason codes, two-person threshold, queue views
  PUT  /admin/ad-review/settings {secondApprovalAbove} paise; null = off. Campaigns with a budget ≥ it need TWO different
                                                     admins to approve (the first approval is recorded, the second activates)
  GET  /admin/ad-review/queue?view=pending|on_hold|mine|changes|archived|all
  POST /admin/campaigns/{id}/assign {to?}            claim (no body) or assign to another staff handle; DELETE to unassign
  POST /admin/campaigns/{id}/hold {code, reason, until?}  any live/pending state → on_hold (no delivery, no billing)
  POST /admin/campaigns/{id}/release {note?}         on_hold → the state it had before
  POST /admin/campaigns/{id}/archive {code, reason}  draft / rejected / cancelled / completed → archived (never a hard delete:
                                                     spend, invoices and the ledger are kept); POST …/restore undoes it
  PUT  /admin/campaigns/{id}/modify {name?, creative?, targeting?, placements?, code, reason}
                                                     staff edit with a reason; the advertiser is told; a live or approved campaign
                                                     goes back to review (pending) — material edits are never silent
Every action: adreview permission, mandatory reason where it changes the advertiser's campaign, a notice to the
advertiser, a version entry (campaign_wizard.record) and an audit row. Held campaigns can't serve: delivery only picks
approved/active campaigns and ad events only charge active ones."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import models_ads as A
from .perms import perm
from .security import audit

router = APIRouter(tags=["ads"])
MOD = perm("adreview")   # same permission as POST /admin/campaigns/{id}/review on develop (India-only §14 campaign_reviewer)
NS = "adreview"
REASON_CODES = {"policy": "Breaks the ad policy", "creative_quality": "Creative quality (blurry, unreadable, broken link)",
                "targeting": "Targeting not allowed (sensitive, minors, discriminatory)", "misleading": "Misleading or unverifiable claim",
                "legal": "Legal or regulatory issue", "payment": "Payment or billing issue", "other": "Other (explain in the reason)"}
HOLDABLE = ("pending", "approved", "active", "paused", "changes")
ARCHIVABLE = ("draft", "rejected", "cancelled", "completed")
EDITABLE = ("pending", "changes", "approved", "active", "paused")
VIEWS = ("pending", "on_hold", "mine", "changes", "archived", "all")


def _kv(db: Session, key: str) -> dict:
    r = db.get(M.KV, (NS, key)); return dict(r.value) if r else {}
def _save(db: Session, key: str, v: dict): db.merge(M.KV(ns=NS, key=key, value=v))
def settings(db: Session) -> dict: return {"secondApprovalAbove": None, **_kv(db, "_settings")}


def _camp(db: Session, cid: str) -> A.Campaign:
    from .ad_hold import locked
    c = locked(db, cid)
    if not c: raise HTTPException(404, "Campaign not found")
    return c

def _tell(db: Session, c: A.Campaign, title: str, body: str):
    adv = db.get(A.Advertiser, c.advertiser_id)
    if adv: db.add(M.Notice(user_id=adv.owner_id, kind="business", title=f"{title}: {c.name}"[:120], body=body[:300], route="Business"))

def _log(db: Session, c: A.Campaign, who: M.User, action: str, note: str):
    from .campaign_wizard import record
    record(db, c, action, who.handle, note, staff=True); audit(db, who.handle, f"campaign.{action}", f"{c.id} {note}"[:300])

def _reason(code: str, reason: str) -> str:
    if code not in REASON_CODES: raise HTTPException(400, f"Reason code must be one of: {', '.join(REASON_CODES)}")
    if len(reason.strip()) < 5: raise HTTPException(400, "Write the reason (at least 5 characters) — the business sees it")
    return f"[{code}] {reason.strip()}"


# ---------- two-person approval (hooked into the existing review endpoint) ----------
def _what(db: Session, c: A.Campaign) -> str:
    """What is being approved. Both people approve the same thing: after any change the first approval no longer counts."""
    import hashlib, json
    from .ad_seen import mark
    return hashlib.sha256(json.dumps([c.name, c.type, c.objective, c.post_id, c.creative, c.pricing, c.budget, c.daily_cap, c.start_at, c.end_at, c.targeting, c.placements, mark(db, c)],
                                     sort_keys=True, default=str).encode()).hexdigest()

def start_over(db: Session, c: A.Campaign) -> None:
    if (st := _kv(db, c.id)).get("approvals"): [st.pop(k, None) for k in ("approvals", "approvedBy", "what")]; _save(db, c.id, st)

def second_approval(db: Session, c: A.Campaign, who: M.User) -> dict | None:
    """Called by review() before an approve. None = go ahead. A dict = first approval recorded, waiting for a second admin."""
    lim = settings(db)["secondApprovalAbove"]
    if lim is None or (c.budget or 0) < int(lim): return None
    st = _kv(db, c.id); what = _what(db, c); appr = list(st.get("approvedBy") or []) if st.get("what") == what else []      # user ids: a handle can be changed
    if who.id in appr: raise HTTPException(409, "You already approved this one — a different admin has to give the second approval")
    if appr:                                     # this is the second, different admin
        start_over(db, c); return None      # the next review needs two people again; the versions and the audit keep both names
    st["approvals"] = [who.handle]; st["approvedBy"] = [who.id]; st["what"] = what; _save(db, c.id, st)
    _log(db, c, who, "approve_first", f"first approval; needs a second admin (budget ≥ ₹{int(lim) / 100:,.0f})")
    db.commit()
    return {"status": c.status, "awaitingSecondApproval": True, "approvals": [who.handle]}


# ---------- meta / settings / queue ----------
@router.get("/admin/ad-review/meta")
def meta(a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    return {"reasonCodes": REASON_CODES, "views": VIEWS, **settings(db)}

class SettingsIn(BaseModel): secondApprovalAbove: int | None = Field(default=None, ge=100, le=10_000_000_000)

@router.put("/admin/ad-review/settings")
def put_settings(b: SettingsIn, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    from . import makerchecker as MC
    old, new = settings(db)["secondApprovalAbove"], b.secondApprovalAbove
    if old is not None and (new is None or new > old):      # looser: the people it is for can't do that alone (vibeloop5)
        if (g := MC.gate(db, a, "policy", "adreview.settings", b.model_dump(), 0, f"Ads need two approvals from ₹{old / 100:,.0f} → {'never' if new is None else f'₹{new / 100:,.0f}'}", always=True)): return g
    _save(db, "_settings", {"secondApprovalAbove": b.secondApprovalAbove})
    audit(db, a.handle, "adreview.settings", f"secondApprovalAbove {old} → {b.secondApprovalAbove}"); db.commit(); return settings(db)

from . import makerchecker as _MC  # noqa: E402
@_MC.register("adreview.settings")
def _exec_settings(db, payload, approver): return put_settings(SettingsIn(**payload), approver, db)

@router.get("/admin/ad-review/queue")
def queue(view: str = Query("pending"), a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    if view not in VIEWS: raise HTTPException(400, f"view is one of {', '.join(VIEWS)}")
    from .routes_advertisers import cmp_json
    q = select(A.Campaign).order_by(A.Campaign.at.desc()).limit(500)
    if view in ("pending", "on_hold", "changes", "archived"): q = q.where(A.Campaign.status == view)
    elif view == "all": q = q.where(A.Campaign.status != "archived")
    rows = db.scalars(q).all()
    meta_rows = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_([c.id for c in rows] or [""])))}
    advs = {x.id: x.business_name for x in db.scalars(select(A.Advertiser).where(A.Advertiser.id.in_({c.advertiser_id for c in rows} or {""})))}
    out = []
    for c in rows:
        st = meta_rows.get(c.id) or {}
        if view == "mine" and st.get("assignee") != a.handle: continue
        out.append({**cmp_json(c, True), "advertiser": advs.get(c.advertiser_id, ""), "assignee": st.get("assignee"), "hold": st.get("hold"),
                    "archived": st.get("archived"), "approvals": st.get("approvals") or []})
    return out


# ---------- assignment ----------
class AssignIn(BaseModel): to: str | None = Field(default=None, max_length=60)

@router.post("/admin/campaigns/{cid}/assign")
def assign(cid: str, b: AssignIn | None = None, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    c = _camp(db, cid); to = (b.to if b and b.to else a.handle)
    if to != a.handle:
        from .perms import is_staff
        u = db.scalar(select(M.User).where(M.User.handle == to))
        if not u or not is_staff(u): raise HTTPException(400, "Assign to a staff member's handle")
    st = _kv(db, cid); st["assignee"] = to; st["assignedAt"] = M.now_ms(); _save(db, cid, st)
    audit(db, a.handle, "campaign.assign", f"{cid} → {to}"); db.commit(); return {"id": cid, "assignee": to}

@router.delete("/admin/campaigns/{cid}/assign")
def unassign(cid: str, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    _camp(db, cid); st = _kv(db, cid); st.pop("assignee", None); _save(db, cid, st)
    audit(db, a.handle, "campaign.unassign", cid); db.commit(); return {"id": cid, "assignee": None}


# ---------- hold / release ----------
class HoldIn(BaseModel):
    code: str = Field(max_length=30); reason: str = Field(max_length=300); until: int | None = None

@router.post("/admin/campaigns/{cid}/hold")
def hold(cid: str, b: HoldIn, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    from .routes_advertisers import cmp_json
    c = _camp(db, cid); why = _reason(b.code, b.reason)
    if c.status not in HOLDABLE: raise HTTPException(409, f"Can't hold a {c.status} campaign")
    if b.until is not None and b.until <= M.now_ms(): raise HTTPException(400, "'until' must be in the future")
    st = _kv(db, cid); st["hold"] = {"prev": c.status, "code": b.code, "reason": b.reason.strip(), "until": b.until, "by": a.handle, "at": M.now_ms()}
    _save(db, cid, st); c.status = "on_hold"; c.review_note = why
    _tell(db, c, "Campaign on hold", why); _log(db, c, a, "hold", why); db.commit(); return cmp_json(c, True)

class NoteIn(BaseModel): note: str = Field(default="", max_length=300)

@router.post("/admin/campaigns/{cid}/release")
def release(cid: str, b: NoteIn | None = None, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    from .routes_advertisers import cmp_json
    c = _camp(db, cid)
    if c.status != "on_hold": raise HTTPException(409, "Only held campaigns can be released")
    st = _kv(db, cid); h = st.pop("hold", None) or {}; _save(db, cid, st)
    c.status = h.get("prev") or "pending"; note = (b.note if b else "") or "Hold released"
    _tell(db, c, "Hold released", note); _log(db, c, a, "release", note); db.commit(); return cmp_json(c, True)


# ---------- archive (delete) / restore ----------
class ArchiveIn(BaseModel): code: str = Field(max_length=30); reason: str = Field(max_length=300)

@router.post("/admin/campaigns/{cid}/archive")
def archive(cid: str, b: ArchiveIn, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    from .routes_advertisers import cmp_json
    c = _camp(db, cid); why = _reason(b.code, b.reason)
    if c.status not in ARCHIVABLE: raise HTTPException(409, f"Only {', '.join(ARCHIVABLE)} campaigns can be archived — pause or cancel it first")
    st = _kv(db, cid); st["archived"] = {"prev": c.status, "code": b.code, "reason": b.reason.strip(), "by": a.handle, "at": M.now_ms()}
    _save(db, cid, st); c.status = "archived"
    _tell(db, c, "Campaign archived", why); _log(db, c, a, "archive", why); db.commit(); return cmp_json(c, True)

@router.post("/admin/campaigns/{cid}/restore")
def restore(cid: str, b: NoteIn | None = None, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    from .routes_advertisers import cmp_json
    c = _camp(db, cid)
    if c.status != "archived": raise HTTPException(409, "Only archived campaigns can be restored")
    st = _kv(db, cid); arc = st.pop("archived", None) or {}; _save(db, cid, st)
    c.status = arc.get("prev") or "draft"; note = (b.note if b else "") or "Restored from the archive"
    _log(db, c, a, "restore", note); db.commit(); return cmp_json(c, True)


# ---------- staff modify ----------
class ModifyIn(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    creative: dict | None = None; targeting: dict | None = None
    placements: list[Literal["feed", "explore", "flicks", "blinks", "hush_inbox", "hush_moods", "hush_channels", "hush_directory"]] | None = None
    code: str = Field(max_length=30); reason: str = Field(max_length=300)

@router.put("/admin/campaigns/{cid}/modify")
def modify(cid: str, b: ModifyIn, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    from .routes_advertisers import cmp_json, validate_targeting, policy, hush_on
    from .ads_auction import HUSH_PLACEMENTS
    c = _camp(db, cid); why = _reason(b.code, b.reason)
    if c.status not in EDITABLE: raise HTTPException(409, f"Can't modify a {c.status} campaign")
    changed = []
    if b.name is not None and b.name != c.name: c.name = b.name.strip(); changed.append("name")
    if b.creative is not None:
        cr = dict(b.creative)
        if cr.get("url") and not str(cr["url"]).startswith("https://"): raise HTTPException(400, "Landing page must be https://")
        c.creative = cr; changed.append("creative")
    if b.targeting is not None: c.targeting = validate_targeting(dict(b.targeting), db); changed.append("targeting")
    if b.placements is not None:
        pol = policy(db); allowed = [*pol["placements"], *(x for x in HUSH_PLACEMENTS if hush_on(pol, x))]
        if not b.placements or any(p not in allowed for p in b.placements): raise HTTPException(400, f"Allowed placements: {', '.join(allowed)}")
        c.placements = list(b.placements); changed.append("placements")
    if not changed: raise HTTPException(400, "Nothing to change")
    if c.status in ("approved", "active", "paused"): c.status = "pending"     # material edit → re-review, never silent
    c.review_note = why
    _tell(db, c, "Campaign edited by VibeLoop", f"Changed {', '.join(changed)}. {why}")
    _log(db, c, a, "staff_modify", f"{','.join(changed)} {why}"); db.commit(); return cmp_json(c, True)
