"""Ads Desk review controls (R114 port of 7887bd914, made smaller): hold with a reason, archive, assign, two-person approval, staff edit of words. They extend the one review
(POST /admin/campaigns/{id}/review, which also ends a hold) and the one pause (ad_hold): no second status, no table. Notes about a campaign are KV adreview/<campaign>.
  GET /admin/ad-review/meta · GET …/queue?view= · GET …/creatives · PUT …/settings {secondApprovalAbove}   paise; off until it is set
  POST /admin/campaigns/{id}/hold {code, reason} · …/assign {to?} · …/unassign · …/archive {code, reason} · …/restore     archived: only off the desk's lists
  PUT  /admin/campaigns/{id}/modify {name?, title?, body?, code, reason}     always back to the reviewers; who edited it doesn't approve it
Everything takes the campaign's row first. Nobody decides an ad of a business they own or sit in."""
import hashlib, json
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M, models_ads as A, ad_hold as HOLD, ad_seen as SEEN, makerchecker as MC
from .kvutil import kv_put
from .perms import is_staff, perm, user_perms
from .security import audit

router = APIRouter(tags=["ads"])
REVIEW = perm("adreview")
SETTINGS = perm("config")
NS, SET = "adreview", "_settings"
CODES = {"policy": "Breaks the ad policy", "creative_quality": "Creative quality", "targeting": "Targeting not allowed", "misleading": "Misleading or unverifiable claim",
         "legal": "Legal or regulatory issue", "payment": "Payment or billing issue", "other": "Other"}
OPEN, ENDED = ("pending", "approved", "active", "paused"), ("draft", "rejected", "cancelled", "completed")
VIEWS = ("pending", "active", "approved", "paused", "changes", "rejected", "held", "mine", "archived", "all")

def notes(db: Session, cid: str) -> dict:
    r = db.get(M.KV, (NS, cid), populate_existing=True); return dict(r.value) if r and isinstance(r.value, dict) else {}
def _save(db: Session, key: str, v: dict) -> None: db.flush(); kv_put(db, NS, key, v)
def sent_at(db: Session, action: str, ids: list[str]) -> dict[str, int]:
    """When each of these was last sent for review ("campaign.submit", "creative.submit"): the age of the work, not of the draft. An ad nobody sent itself (a house ad) isn't here."""
    return dict(db.execute(select(M.Audit.detail, func.max(M.Audit.at)).where(M.Audit.action == action, M.Audit.detail.in_(ids)).group_by(M.Audit.detail)).all()) if ids else {}
def limit(db: Session) -> int | None:
    """From which budget two people approve. None: off. Set to something unreadable: from the first paisa."""
    r = db.get(M.KV, (NS, SET), populate_existing=True)
    if not r: return None
    v = r.value.get("secondApprovalAbove", 0) if isinstance(r.value, dict) else 0
    return v if v is None or (type(v) is int and v >= 0) else 0
def seen(db: Session, c: A.Campaign) -> str:
    """What the reviewer is shown: the post, the brand name, and the campaign's own words, places and money."""
    return hashlib.sha256(json.dumps([SEEN.mark(db, c), c.name, c.creative, c.targeting, c.placements, c.budget], sort_keys=True, default=str).encode()).hexdigest()

def mine(db: Session, u: M.User, aid: str) -> bool:
    adv = db.get(A.Advertiser, aid); org = db.get(M.KV, ("org", aid)); v = org.value if org else {}
    mem = v.get("members") or {} if isinstance(v, dict) else None
    return bool(adv and adv.owner_id == u.id) or not isinstance(mem, dict) or u.id in mem
def not_mine(db: Session, a: M.User, aid: str) -> None:
    if mine(db, a, aid): raise HTTPException(403, "This is your own business's campaign. Somebody else decides it")
def may(db: Session, u: M.User | None) -> bool:
    return bool(u) and not u.suspended and (u.role == "owner" or (is_staff(u) and bool({"adreview", "adreview.write"} & user_perms(db, u))))

def _camp(db: Session, cid: str, a: M.User) -> A.Campaign:
    c = HOLD.locked(db, cid)
    if not c: raise HTTPException(404, "Campaign not found")
    not_mine(db, a, c.advertiser_id); return c
def _tell(db: Session, c: A.Campaign, title: str, body: str) -> None:
    if adv := db.get(A.Advertiser, c.advertiser_id): db.add(M.Notice(user_id=adv.owner_id, kind="business", title=f"{title}: {c.name}"[:120], body=body[:300], route="Business"))
def _done(db: Session, c: A.Campaign, a: M.User, action: str, note: str = "") -> dict:
    from .routes_advertisers import cmp_json
    audit(db, a.handle, f"campaign.{action}", f"{c.id} {note}"[:300]); db.commit(); return cmp_json(c, True)

class Why(BaseModel):
    code: Literal["policy", "creative_quality", "targeting", "misleading", "legal", "payment", "other"]; reason: str = Field(min_length=5, max_length=280)
    def text(self) -> str:
        if len(self.reason.strip()) < 5: raise HTTPException(400, "Write the reason (at least 5 characters): the business sees it")
        return f"{CODES[self.code]}: {self.reason.strip()}"

def forget(db: Session, c: A.Campaign, *what: str) -> None:
    n = notes(db, c.id); left = {k: v for k, v in n.items() if k not in what}
    if left != n: _save(db, c.id, left)

def approve(db: Session, c: A.Campaign, a: M.User, shown: str | None, note: str) -> bool:
    """Asked by the review before it approves, under the campaign's row. True: this was the first of two approvals. The second counts only for what the first was shown."""
    now_ = seen(db, c); n = notes(db, c.id); by = n.get("editedBy") or []
    if shown is not None and shown != now_: raise HTTPException(409, "This campaign changed since you opened it. Open it again")
    if a.id in by: raise HTTPException(409, "You edited this campaign, so somebody else approves it")
    lim = limit(db)
    if lim is not None and (c.budget or 0) >= lim:
        if shown is None: raise HTTPException(409, "Two people approve this one, each for what they were shown. Open it again")
        first = n.get("first") or {}; f = db.get(M.User, first.get("by") or ""); ok = first.get("seen") == now_ and may(db, f) and not mine(db, f, c.advertiser_id) and f.id not in by
        if ok and f.id == a.id: raise HTTPException(409, "You approved it already. A different person gives the second approval")
        if not ok: _save(db, c.id, {**n, "first": {"by": a.id, "seen": now_, "at": M.now_ms()}}); return True
    forget(db, c, "first", "editedBy"); return False

@router.get("/admin/ad-review/meta")
def meta(a: M.User = Depends(REVIEW), db: Session = Depends(get_db)): return {"reasonCodes": CODES, "views": VIEWS, "secondApprovalAbove": limit(db), "moreDays": __import__("app.ads_dates", fromlist=["x"]).more_on(db)}

class SettingsIn(BaseModel): secondApprovalAbove: int | None = Field(ge=100, le=10_000_000_000)
@router.put("/admin/ad-review/settings")
def put_settings(b: SettingsIn, a: M.User = Depends(SETTINGS), db: Session = Depends(get_db)):
    old, new = limit(db), b.secondApprovalAbove
    if old is not None and (new is None or new > old):      # fewer second looks: the owner, or two people. More of them: one.
        p, why = {"secondApprovalAbove": new, "from": old}, f"ads: two approvals from {old} paise -> {'never' if new is None else new}"
        if g := MC.stop_off(db, a, "adreview.settings", p, why) or MC.gate(db, a, "policy", "adreview.settings", p, 0, why): return g
    _save(db, SET, {"secondApprovalAbove": new}); audit(db, a.handle, "adreview.settings", f"secondApprovalAbove {old} -> {new}"); db.commit(); return {"secondApprovalAbove": new}

@MC.register("adreview.settings")
def _apply(db: Session, p: dict, ap: M.User):
    if limit(db) != p.get("from"): raise HTTPException(409, "The limit was changed since this was asked for. Ask again")
    return put_settings(SettingsIn(secondApprovalAbove=p.get("secondApprovalAbove")), ap, db)

@router.get("/admin/ad-review/queue")
def queue(view: Literal[VIEWS] = Query("pending"), a: M.User = Depends(REVIEW), db: Session = Depends(get_db)):  # type: ignore[valid-type]
    from .ad_place_rules import of_campaign
    from .media_links import link
    from .routes_advertisers import cmp_json
    files = lambda p: [link(db, x, p.author_id) for x in dict.fromkeys([p.media_url, *((m or {}).get("url") for m in p.media or [] if isinstance(m, dict))]) if x]  # noqa: E731  everything the approval covers
    q = select(A.Campaign).order_by(A.Campaign.at.desc()); K = lambda *path: select(M.KV.key).where(M.KV.ns == NS, M.KV.value[path].as_string().is_not(None))  # noqa: E731
    gone = A.Campaign.id.in_(K("archived", "code")) & A.Campaign.status.in_(ENDED)
    if view == "held": q = q.where(A.Campaign.status == "paused", A.Campaign.id.in_(K("hold", "code")))
    elif view == "mine": q = q.where(A.Campaign.id.in_(select(M.KV.key).where(M.KV.ns == NS, M.KV.value["assignee"].as_string() == a.id)))
    elif view not in ("all", "archived"): q = q.where(A.Campaign.status == view)
    rows = db.scalars(q.where(gone if view == "archived" else ~gone).limit(200)).all(); ids = [c.id for c in rows]
    kept = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_(ids))) if isinstance(r.value, dict)}
    advs = dict(db.execute(select(A.Advertiser.id, A.Advertiser.business_name).where(A.Advertiser.id.in_({c.advertiser_id for c in rows}))).all())
    who = dict(db.execute(select(M.User.id, M.User.handle).where(M.User.id.in_({x for n in kept.values() for x in (n.get("assignee"), (n.get("first") or {}).get("by")) if x}))).all())
    posts = {p.id: p for p in db.scalars(select(M.Post).where(M.Post.id.in_({c.post_id for c in rows if c.post_id})))}; out = []
    sent = sent_at(db, "campaign.submit", [c.id for c in rows if c.status == "pending"])
    for c in rows:
        n = kept.get(c.id) or {}; f = n.get("first") or {}; p = posts.get(c.post_id); s = seen(db, c) if c.status == "pending" else None
        out.append({**cmp_json(c, True), "advertiser": advs.get(c.advertiser_id, ""), "seen": s, "sentAt": sent.get(c.id), "post": {"text": p.text, "media": files(p)} if p else None, "assignee": who.get(n.get("assignee")),
                    "hold": n.get("hold") if c.status == "paused" else None, "firstApproval": who.get(f.get("by")) if s and f.get("seen") == s else None,
                    "look": list(dict.fromkeys(x["detail"] for _, got in of_campaign(db, c) for x in got)) if s else []})      # its areas as they are now (adsPictureArea, OFF)
    return out

@router.get("/admin/ad-review/creatives")
def creatives(a: M.User = Depends(REVIEW), db: Session = Depends(get_db)):
    from .routes_ad_creatives import review_queue
    return review_queue("pending", a, db)      # a campaign reviewer has no moderation right, and the same list

class AssignIn(BaseModel): to: str | None = Field(default=None, max_length=60)
@router.post("/admin/campaigns/{cid}/assign")
def assign(cid: str, b: AssignIn, a: M.User = Depends(REVIEW), db: Session = Depends(get_db)):
    c = _camp(db, cid, a); u = db.scalar(select(M.User).where(M.User.handle == b.to)) if b.to else a
    if not may(db, u) or mine(db, u, c.advertiser_id): raise HTTPException(400, "Assign it to somebody who may review this campaign")
    _save(db, cid, {**notes(db, cid), "assignee": u.id}); return {**_done(db, c, a, "assign", u.handle), "assignee": u.handle}

@router.post("/admin/campaigns/{cid}/unassign")
def unassign(cid: str, a: M.User = Depends(REVIEW), db: Session = Depends(get_db)):
    c = _camp(db, cid, a); forget(db, c, "assignee"); return _done(db, c, a, "unassign")

@router.post("/admin/campaigns/{cid}/hold")
def hold(cid: str, b: Why, a: M.User = Depends(REVIEW), db: Session = Depends(get_db)):
    c = _camp(db, cid, a); why = b.text()
    if c.status not in OPEN: raise HTTPException(409, f"Can't hold a {c.status} campaign")
    HOLD.pause(db, c, "staff"); c.review_note = why; forget(db, c, "first")
    _save(db, cid, {**notes(db, cid), "hold": {"code": b.code, "at": M.now_ms()}}); _tell(db, c, "Campaign on hold", why); return _done(db, c, a, "hold", why)

@router.post("/admin/campaigns/{cid}/archive")
def archive(cid: str, b: Why, a: M.User = Depends(REVIEW), db: Session = Depends(get_db)):
    c = _camp(db, cid, a); why = b.text()
    if c.status not in ENDED: raise HTTPException(409, "Only a draft or an ended campaign is archived. Cancel it first")
    _save(db, cid, {**notes(db, cid), "archived": {"code": b.code, "at": M.now_ms()}}); return _done(db, c, a, "staff_archive", why)

@router.post("/admin/campaigns/{cid}/restore")
def restore(cid: str, a: M.User = Depends(REVIEW), db: Session = Depends(get_db)):
    c = _camp(db, cid, a)
    if "archived" not in notes(db, cid): raise HTTPException(409, "It isn't archived")
    forget(db, c, "archived"); return _done(db, c, a, "staff_restore")

class ModifyIn(Why):
    name: str | None = Field(default=None, min_length=2, max_length=120); title: str | None = Field(default=None, max_length=120); body: str | None = Field(default=None, max_length=500)
@router.put("/admin/campaigns/{cid}/modify")
def modify(cid: str, b: ModifyIn, a: M.User = Depends(REVIEW), db: Session = Depends(get_db)):
    """Words only. Where it goes, to whom and for how much is the business's decision."""
    from . import campaign_wizard as WZ
    c = _camp(db, cid, a); why = b.text()
    if c.status not in OPEN: raise HTTPException(409, f"Can't edit a {c.status} campaign")
    was = {"name": c.name, **(c.creative or {})}; new = {k: v.strip() for k in ("name", "title", "body") if (v := getattr(b, k)) is not None and v.strip() != (was.get(k) or "")}
    if not new or new.get("name") == "": raise HTTPException(400, "Nothing to change")
    c.name = new.get("name", c.name); c.creative = {**(c.creative or {}), **{k: v for k, v in new.items() if k != "name"}}; c.review_note = why[:300]
    if c.status == "paused": kv_put(db, HOLD.NS, cid, {"by": HOLD.by(db, c), "from": "pending"})      # stays paused, and is reviewed after it
    else: c.status = "pending"
    n = notes(db, cid); n.pop("first", None); _save(db, cid, {**n, "editedBy": sorted({*(n.get("editedBy") or []), a.id})})
    for k, v in new.items(): audit(db, a.handle, "campaign.staff_words", f"{cid} {k}: {was.get(k)!r} -> {v!r}"[:1000])      # what the business had written, for a dispute
    WZ.record(db, c, "staff_edit", a.handle, why, staff=True); _tell(db, c, "Campaign edited by LoopVib", f"Changed: {', '.join(new)}. {why}"); return _done(db, c, a, "staff_modify", why)
