"""HGV2-25 (vlq #176) · Campaign wizard: templates, audience presets, creative library, versions + resubmit, appeals.
Paid ads only — Hush stays ad-free (owner decision 10). Builds on Adworks (routes_advertisers) and ADS-2 creatives.

  GET  /business/campaigns/templates               starting points per objective (admin-editable: PUT /admin/ads/templates)
  GET/POST /business/audiences, DELETE /business/audiences/{id}   saved targeting presets (≤ 20 per business, validated)
  GET  /business/creatives                         the creative library: every creative across this business's campaigns
  POST /business/creatives/{id}/copy {campaignId}  reuse one in another campaign (as a draft: it is reviewed again)
  GET  /business/campaigns/{id}/versions           what changed, when, by whom (create, edit, submit, review)
Resubmit = edit a rejected / sent-back campaign, then submit (already in Adworks). Appeals for a rejected campaign or
creative go through the one appeals queue (/appeals kind campaign | creative, routes_trust); reversing sends it back to
review — an appeal never approves an ad by itself."""
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import models_ads as A
from .kvutil import kv_lock
from .security import audit, current_user
from .perms import perm

router = APIRouter()
MAX_PRESETS = 20
MAX_VERSIONS = 50
TEMPLATES = {
    "reach": {"name": "Reach people nearby", "pricing": "cpm", "placements": ["feed", "explore"], "targeting": {"countries": ["IN"]}, "formats": ["image", "video"]},
    "engagement": {"name": "Get reactions and comments", "pricing": "cpm", "placements": ["feed"], "targeting": {"countries": ["IN"]}, "formats": ["image", "carousel"]},
    "profile_visits": {"name": "Grow your profile", "pricing": "cpm", "placements": ["feed", "explore"], "targeting": {"countries": ["IN"]}, "formats": ["image"]},
    "clicks": {"name": "Send people to your website", "pricing": "cpm", "placements": ["feed", "explore"], "targeting": {"countries": ["IN"]}, "formats": ["image", "carousel", "lead_form"]},
}


def templates(db: Session) -> dict:
    r = db.get(M.KV, ("ads", "templates")); return {**TEMPLATES, **((r.value if r else None) or {})}

@router.get("/business/campaigns/templates")
def get_templates(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import policy
    pol = policy(db)
    return {"templates": [{"objective": k, **v, "placements": [p for p in v["placements"] if p in pol["placements"]]} for k, v in templates(db).items()],
            "minBudget": pol["minBudget"], "note": "Ads never run in Hush."}

@router.put("/admin/ads/templates")
def put_templates(b: dict, a: M.User = Depends(perm("marketing")), db: Session = Depends(get_db)):
    for k, v in b.items():
        if k not in TEMPLATES or not isinstance(v, dict) or set(v) - {"name", "pricing", "placements", "targeting", "formats"}: raise HTTPException(400, f"Templates: {', '.join(TEMPLATES)} with name/pricing/placements/targeting/formats")
        if "chat_list" in (v.get("placements") or []): raise HTTPException(400, "Ads never run in Hush")
    db.merge(M.KV(ns="ads", key="templates", value={**(lambda r: (r.value if r else None) or {})(db.get(M.KV, ("ads", "templates"))), **b}))
    audit(db, a.handle, "ads.templates", ",".join(b)); db.commit(); return templates(db)

# ---------------- audience presets ----------------
def _presets(db: Session, adv: str) -> list[dict]:
    r = db.get(M.KV, ("adAudiences", adv)); return list((r.value if r else None) or [])

class PresetIn(BaseModel): name: str = Field(min_length=2, max_length=60); targeting: dict

from .realtime import feature  # noqa: E402


def _page(on: bool | None) -> None:
    """vibeloop7's switch audit: a released page with its own switch (ON by default); off answers as not found.
    Callers pass feature(db, None, "<the key>") so test_switches_closed checks every key by name."""
    if on is False: raise HTTPException(404, "Not found")


@router.get("/business/audiences")
def list_presets(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _page(feature(db, None, "adworks.audiences"))
    from .routes_advertisers import my_adv
    return _presets(db, my_adv(db, u).id)

@router.post("/business/audiences")
def add_preset(b: PresetIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _page(feature(db, None, "adworks.audiences"))
    from .routes_advertisers import my_adv, validate_targeting
    a = my_adv(db, u); r = kv_lock(db, "adAudiences", a.id); cur = list(r.value or [])      # the whole team saves in one list
    if len(cur) >= MAX_PRESETS: raise HTTPException(400, f"At most {MAX_PRESETS} saved audiences")
    t = validate_targeting(dict(b.targeting), db)
    row = {"id": "aud_" + uuid.uuid4().hex[:12], "name": b.name.strip(), "targeting": t, "at": M.now_ms()}
    r.value = [*cur, row]; audit(db, u.handle, "ads.audience_save", row["id"]); db.commit(); return row

@router.delete("/business/audiences/{pid}")
def del_preset(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):      # deleting never waits for the page switch (bg vibeloop8)
    from .routes_advertisers import my_adv
    a = my_adv(db, u); r = kv_lock(db, "adAudiences", a.id); cur = list(r.value or []); new = [x for x in cur if x["id"] != pid]
    if len(new) == len(cur): raise HTTPException(404, "Not found")
    r.value = new; audit(db, u.handle, "ads.audience_delete", pid); db.commit(); return {"ok": True}

# ---------------- creative library ----------------
@router.get("/business/creatives")
def library(before: str | None = Query(None, max_length=60, pattern=r"^\d{1,15}(:[A-Za-z0-9_-]{1,40})?$"), limit: int = Query(50, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """This business's own creatives, newest first, paged (vibeloop3's Ads Manager): pass `next` back as `before` (an "<at>:<id>" cursor, so rows sharing one `at` are never skipped)."""
    _page(feature(db, None, "adworks.creativeLibrary"))
    from .routes_advertisers import my_adv
    from .routes_ad_creatives import AdCreative, cr_json
    a = my_adv(db, u)
    q = select(AdCreative).where(AdCreative.advertiser_id == a.id)
    if before:
        at, _, cid = before.partition(":"); at = int(at)
        q = q.where(or_(AdCreative.at < at, and_(AdCreative.at == at, AdCreative.id < cid))) if cid else q.where(AdCreative.at < at)
    rows = db.scalars(q.order_by(AdCreative.at.desc(), AdCreative.id.desc()).limit(limit)).all()
    # status and date too: the page shows each one's review state (the real-user check found the page crashing without it); the review note and who reviewed stay on the campaign page
    return {"items": [{**cr_json(db, x, full=False), "status": x.status, "at": x.at} for x in rows], "next": f"{rows[-1].at}:{rows[-1].id}" if len(rows) == limit else None}

class CopyIn(BaseModel): campaignId: str = Field(max_length=40)

@router.post("/business/creatives/{crid}/copy")
def copy(crid: str, b: CopyIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_ad_creatives import AdCreative, _apply, _own, _own_creative, as_input, cr_json, room
    _, _, src = _own_creative(db, u, crid); a, c = _own(db, u, b.campaignId); room(db, c.id)
    if c.status in ("completed", "cancelled"): raise HTTPException(409, f"Campaign is {c.status}")
    new = AdCreative(campaign_id=c.id, advertiser_id=a.id, format=src.format)
    _apply(db, a, c, new, as_input(src))      # all of it: a text ad keeps its look, an event its date
    from .playable_ad import copied
    db.add(new); db.flush(); game = copied(db, u, src, new); audit(db, u.handle, "creative.copy", f"{src.id} -> {new.id} in {c.id}"); db.commit(); return {**cr_json(db, new), **game}

# ---------------- versions ----------------
REVIEW = {"approve", "reject", "request_changes"}   # legacy entries without "role": these were staff steps

def record(db: Session, c: A.Campaign, action: str, by: str, note: str = "", staff: bool = False):
    from .routes_advertisers import cmp_json
    r = db.get(M.KV, ("adCampaignVersions", c.id)); cur = list((r.value if r else None) or [])
    snap = {k: v for k, v in cmp_json(c, True).items() if k in ("name", "objective", "pricing", "budget", "dailyCap", "startAt", "endAt", "targeting", "placements", "creative", "status")}
    cur.append({"n": len(cur) + 1, "action": action, "by": by, "note": note[:300], "role": "staff" if staff else "team", "at": M.now_ms(), "snapshot": snap})
    db.merge(M.KV(ns="adCampaignVersions", key=c.id, value=cur[-MAX_VERSIONS:]))

@router.get("/business/campaigns/{cid}/versions")
def versions(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import owned_campaign
    owned_campaign(db, u, cid); r = db.get(M.KV, ("adCampaignVersions", cid))
    # staff names never go to the advertiser: a review step shows as "LoopVib review"; the business's own team keep their handles.
    # Entries written before "role" existed: only the review actions were staff's.
    def staff(v): return v.get("role") == "staff" if "role" in v else v.get("action") in REVIEW
    return [{**v, "by": "LoopVib review" if staff(v) else v.get("by")} for v in reversed((r.value if r else None) or [])]

# ---------------- appeals (wired into routes_trust) ----------------
def appeal_target_ok(db: Session, u: M.User, kind: str, target: str) -> bool:
    from .routes_ad_creatives import AdCreative
    if kind == "campaign":
        c = db.get(A.Campaign, target); adv = db.get(A.Advertiser, c.advertiser_id) if c else None
        return bool(c and adv and adv.owner_id == u.id and c.status == "rejected")
    cr = db.get(AdCreative, target); adv = db.get(A.Advertiser, cr.advertiser_id) if cr else None
    return bool(cr and adv and adv.owner_id == u.id and cr.status == "rejected")

def appeal_reverse(db: Session, kind: str, target: str, by: str):
    """Reversal sends it back to review with a note; staff approve it there like any other ad."""
    from .routes_ad_creatives import AdCreative
    if kind == "campaign" and (c := db.get(A.Campaign, target)) and c.status == "rejected":
        c.status = "pending"; c.review_note = "Back in review after an appeal"; record(db, c, "appeal", by, staff=True)
    elif kind == "creative" and (cr := db.get(AdCreative, target)) and cr.status == "rejected":
        cr.status, cr.review_note = "pending", "Back in review after an appeal"   # staff handle stays internal (audit log)
