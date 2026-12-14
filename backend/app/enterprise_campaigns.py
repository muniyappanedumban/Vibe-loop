"""LoopVib for Enterprise, part 3: one campaign for a whole company, chosen brands, zones or branches (entCampaigns). Sending it makes ordinary campaigns, one per brand or per branch,
which LoopVib reviews, delivers and charges as always; this file only plans them together. All of them are made and sent, or none.

A budget over the company's limit for one person waits for somebody else (enterprise_budgets.ask); editing a waiting campaign takes the request back. Split by branch aims each one at
the branch's own surroundings (its radius, else its city). A person with part of the company plans, sends and reads only inside that part."""
import hashlib, json
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from . import models as M, models_ads as A
from .enterprise import Ctx, branch_where, company, empty, my_brands, names, rs, prefs
from .enterprise_budgets import EXEC, ask
from .enterprise_models import EntApproval, EntBranch, EntCampaign, EntCampaignItem

router = APIRouter(); MAX_PARTS = 300; MAX = 100_000_000_000
READ, WRITE = company("entCampaigns", "campaigns.read"), company("entCampaigns", "campaigns.write")

class ScopeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    all: bool = False; brandIds: list[str] = Field(default=[], max_length=200); branchIds: list[str] = Field(default=[], max_length=MAX_PARTS); zones: list[str] = Field(default=[], max_length=50)
class PlanIn(BaseModel):
    """What every part shares; the same fields an ordinary campaign has."""
    model_config = ConfigDict(extra="forbid")
    type: str = Field(default="profile_promotion", max_length=20); objective: str = Field(default="reach", max_length=16); postId: str | None = Field(None, max_length=40); creative: dict = {}; targeting: dict = {}
    placements: list[str] = Field(default=["feed"], min_length=1, max_length=12); startAt: int; endAt: int; dailyCap: int | None = Field(None, ge=100, le=MAX)
class CampIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=2, max_length=90); scope: ScopeIn; split: str = Field(default="brand", pattern="^(brand|branch)$"); budget: int = Field(ge=100, le=1_000_000_000)
    plan: PlanIn; shares: dict[str, int] | None = Field(None, max_length=MAX_PARTS)      # paise per brand or branch id; none = equal parts

def parts(x: Ctx, scope: dict, split: str) -> list[dict]:
    """What the campaign is cut into, inside this person's part of the company. An id that isn't theirs is refused, never skipped."""
    br, bn, zs = set(scope["brandIds"]), set(scope["branchIds"]), set(scope["zones"])
    if scope["all"] and (br or bn or zs): raise HTTPException(400, "Choose the whole company, or a part of it")
    if not (scope["all"] or br or bn or zs): raise HTTPException(400, "Choose brands, zones or branches")
    if scope["all"] and x.scope: raise HTTPException(403, "You work on part of this company. Choose your brands, zones or branches")
    mine = {b.id: b.name for b in my_brands(x)}
    if br - set(mine): raise HTTPException(404, "Brand not found")
    if split == "brand":
        if bn or zs: raise HTTPException(400, "For zones or branches, split by branch")
        if x.scope and (x.scope.zones or x.scope.branch_ids): raise HTTPException(403, "You work on some branches. Split by branch")
        out = [{"key": i, "name": n, "brandId": i, "branchId": "", "zone": ""} for i, n in mine.items() if scope["all"] or i in br]
    else:
        w = [*branch_where(x), EntBranch.status == "open"]
        if br: w.append(EntBranch.brand_id.in_(br))
        if zs: w.append(EntBranch.zone.in_(zs))
        if bn: w.append(EntBranch.id.in_(bn))
        rows = list(x.db.scalars(select(EntBranch).where(*w).order_by(EntBranch.name, EntBranch.id).limit(MAX_PARTS + 1)))
        if bn - {b.id for b in rows} and len(rows) <= MAX_PARTS: raise HTTPException(404, "A branch isn't open, or isn't in the brands and zones you chose")
        out = [{"key": b.id, "name": b.name, "brandId": b.brand_id, "branchId": b.id, "zone": b.zone, "_b": b} for b in rows if b.brand_id in mine]
    if not out: raise HTTPException(409, "There is nothing to advertise there yet: add brands or open branches")
    if len(out) > MAX_PARTS: raise HTTPException(409, f"That makes more than {MAX_PARTS} campaigns. Choose fewer branches, or split by brand")
    return out

def shares(ps: list[dict], budget: int, given: dict | None) -> dict[str, int]:
    if given is None: n = len(ps); return {p["key"]: budget // n + (i < budget % n) for i, p in enumerate(ps)}
    if set(given) != {p["key"] for p in ps}: raise HTTPException(400, "Give a budget for each brand or branch of this campaign")
    if any(v < 100 for v in given.values()) or sum(given.values()) != budget: raise HTTPException(400, "The parts must add up to the whole budget")
    return given

def _inputs(x: Ctx, c: dict) -> list[tuple]:
    from .ads_auction import HUSH_PLACEMENTS
    from .routes_advertisers import CampaignIn, radius_policy
    ps = parts(x, c["scope"], c["split"])
    if not within(x, c["scope"]): raise HTTPException(403, "Part of this is outside your part of the company. Choose your own brands, zones or branches")
    sh = shares(ps, c["budget"], c.get("shares")); pl = c["plan"]; out = []; f = x.co.features or {}; rp = radius_policy(x.db); default = int(prefs(x.co).get("radiusM") or 5000)
    hush = [p for p in pl["placements"] if p in HUSH_PLACEMENTS]
    if hush and not f.get("hush"): raise HTTPException(403, "Hush ads are not switched on for your company")
    if len(hush) < len(pl["placements"]) and not f.get("glow"): raise HTTPException(403, "Glow ads are not switched on for your company")
    for p in ps:
        t = dict(pl["targeting"] or {})
        if b := p.get("_b"):
            for k in ("radius", "polygon", "zone", "zones", "cities"): t.pop(k, None)      # a branch is aimed at its own surroundings
            if b.lat is not None and rp["enabled"]: t["radius"] = {"lat": b.lat, "lng": b.lng, "km": min(rp["maxKm"], max(rp["minKm"], (b.radius_m or default) / 1000)), "label": b.name[:80]}
            elif b.city: t["cities"] = [b.city]
            else: raise HTTPException(409, f"{b.name} needs a position or a city first")
        cap = pl["dailyCap"]
        try: i = CampaignIn(name=f"{c['name']} · {p['name']}"[:120], type=pl["type"], objective=pl["objective"], postId=pl["postId"], creative={**(pl["creative"] or {}), "brandId": p["brandId"]}, budget=sh[p["key"]],
                            dailyCap=max(100, min(sh[p["key"]], cap * sh[p["key"]] // c["budget"])) if cap else None, startAt=pl["startAt"], endAt=pl["endAt"], targeting=t, placements=pl["placements"])
        except ValueError: raise HTTPException(400, f"{p['name']}: check the goal, the dates, the budget (at least ₹1 each) and where it shows")
        out.append((p, i))
    return out

def plain(b: CampIn) -> dict: return b.model_dump()
def seal(d: dict) -> str: return hashlib.sha256(json.dumps(d, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
def body(c: EntCampaign) -> dict: return {"name": c.name, "scope": c.scope, "split": c.split, "budget": c.budget, "plan": {k: v for k, v in c.plan.items() if k != "_shares"}, "shares": c.plan.get("_shares")}

def within(x: Ctx, scope: dict) -> bool:
    """Is all of this campaign in the person's part of the company? Never narrowed to it: whoever approves it later would send more than the author could see."""
    s = x.scope
    if not s: return True
    if empty(s) or scope["all"]: return False
    if not (scope["zones"] or scope["branchIds"] or s.zones or s.branch_ids): return set(scope["brandIds"]) <= set(s.brand_ids)
    w = [EntBranch.company_id == x.id, EntBranch.status != "removed"]
    for k, c in (("brandIds", EntBranch.brand_id), ("zones", EntBranch.zone), ("branchIds", EntBranch.id)):
        if scope[k]: w.append(c.in_(scope[k]))
    ids = set(x.db.scalars(select(EntBranch.id).where(*w))); return bool(ids) and ids <= set(x.db.scalars(select(EntBranch.id).where(*branch_where(x))))

def waiting(x: Ctx, ids: list[str]) -> dict:
    return dict(x.db.execute(select(EntApproval.ref, EntApproval.id).where(EntApproval.company_id == x.id, EntApproval.kind == "campaign", EntApproval.ref.in_(ids), EntApproval.status == "waiting")).all())

def _one(x: Ctx, i: str, lock: bool = False) -> EntCampaign:
    q = select(EntCampaign).where(EntCampaign.id == i, EntCampaign.company_id == x.id); c = x.db.scalar(q.with_for_update() if lock else q)
    if not c or not within(x, c.scope): raise HTTPException(404, "Campaign not found")
    return c

def children(x: Ctx, i: str) -> list:
    return list(x.db.execute(select(EntCampaignItem, A.Campaign).join(A.Campaign, A.Campaign.id == EntCampaignItem.campaign_id).where(EntCampaignItem.ent_id == i, EntCampaignItem.company_id == x.id).order_by(A.Campaign.name, A.Campaign.id)).all())

def cj(x: Ctx, c: EntCampaign, full: bool = False, ask_: dict | None = None, n: int = 0) -> dict:
    w = (waiting(x, [c.id]) if ask_ is None else ask_).get(c.id)      # refused or taken back: it can be sent again
    d = {"id": c.id, **body(c), "approvalId": w, "status": "draft" if c.status == "waiting" and not w else c.status, "at": c.at, "mine": c.user_id == x.u.id}
    if not full: return {**d, "parts": n}
    from .ad_numbers import load
    from .routes_advertisers import cmp_json
    rows = children(x, c.id); load(x.db, [k for _, k in rows])
    return {**d, "parts": [{"brandId": i.brand_id, "branchId": i.branch_id, "zone": i.zone, **{k: v for k, v in cmp_json(k_).items() if k in ("id", "name", "status", "budget", "spent", "impressions", "clicks", "reviewNote", "zone")}} for i, k_ in rows]}

@router.get("/ent/campaigns")
def listing(before: int | None = Query(None, ge=1), x: Ctx = Depends(READ)):
    q = select(EntCampaign).where(EntCampaign.company_id == x.id).order_by(EntCampaign.at.desc(), EntCampaign.id).limit(100); rows = list(x.db.scalars(q.where(EntCampaign.at < before) if before else q))
    ids = [c.id for c in rows]; w = waiting(x, ids); n = dict(x.db.execute(select(EntCampaignItem.ent_id, func.count()).where(EntCampaignItem.ent_id.in_(ids)).group_by(EntCampaignItem.ent_id)).all())
    return {"items": [cj(x, c, False, w, n.get(c.id, 0)) for c in rows if within(x, c.scope)], "next": rows[-1].at if len(rows) == 100 else None}

@router.post("/ent/campaigns/check")
def check(b: CampIn, x: Ctx = Depends(WRITE)):
    """What sending it would make. Writes nothing."""
    from .routes_advertisers import validate_campaign
    out = []
    for p, i in _inputs(x, plain(b)):
        try: validate_campaign(x.db, x.adv, i); err = None
        except HTTPException as e: err = e.detail
        out.append({"name": i.name, "brandId": p["brandId"], "branchId": p["branchId"], "zone": p["zone"], "budget": i.budget, "error": err})
    return {"parts": out, "errors": sum(bool(o["error"]) for o in out)}

def _write(c: EntCampaign, b: CampIn):
    from .ads_auction import HUSH_PLACEMENTS as H
    c.name, c.scope, c.split, c.budget, c.plan = b.name.strip(), b.scope.model_dump(), b.split, b.budget, {**b.plan.model_dump(), "_shares": b.shares}; c.modules = sorted({"hush" if p in H else "glow" for p in b.plan.placements})

@router.post("/ent/campaigns")
def create(b: CampIn, x: Ctx = Depends(WRITE)):
    _inputs(x, plain(b)); c = EntCampaign(company_id=x.id, user_id=x.u.id, status="draft"); _write(c, b); x.db.add(c); x.db.flush(); x.act("campaign.create", c.id, c.name); x.db.commit(); return cj(x, c, True)

@router.get("/ent/campaigns/{i}")
def one(i: str, x: Ctx = Depends(READ)): return cj(x, _one(x, i), True)

@router.put("/ent/campaigns/{i}")
def edit(i: str, b: CampIn, x: Ctx = Depends(WRITE)):
    """Only before it is sent. A request that was waiting is void: nobody approves something else than they read."""
    x.lock(); c = _one(x, i, True)
    if c.status not in ("draft", "waiting"): raise HTTPException(409, "This campaign was sent. Change its parts, or make a new one")
    _inputs(x, plain(b)); _write(c, b)
    for r in x.db.scalars(select(EntApproval).where(EntApproval.company_id == x.id, EntApproval.kind == "campaign", EntApproval.ref == c.id, EntApproval.status == "waiting").with_for_update()): r.status, r.note, r.decided_at = "void", "The campaign was changed after this was asked", M.now_ms()
    c.status = "draft"; x.act("campaign.edit", c.id, c.name); x.db.commit(); return cj(x, c, True)

def _send(x: Ctx, d: dict) -> str | None:
    """Makes the parts and sends each for review, in this one transaction."""
    from . import ad_hold as HOLD, routes_ad_billing as BILL
    from .routes_advertisers import act_campaign, drafts_open, make_campaign
    c = x.db.scalar(select(EntCampaign).where(EntCampaign.id == d["id"], EntCampaign.company_id == x.id).with_for_update().execution_options(populate_existing=True))
    if not c or c.status not in ("draft", "waiting") or seal(body(c)) != d["seal"]: return "The campaign was changed after this was asked"
    drafts_open(x.db, x.u); made = [(p, make_campaign(x.db, x.u, x.adv, i)) for p, i in _inputs(x, body(c))]
    if BILL.spendable(x.db, x.id) < c.budget: raise HTTPException(402, f"Add money first: the company's wallet needs {rs(c.budget)} for this campaign")
    for p, k in made:
        x.db.add(EntCampaignItem(campaign_id=k.id, ent_id=c.id, company_id=x.id, brand_id=p["brandId"], branch_id=p["branchId"], zone=p["zone"]))
        __import__("app.ad_people", fromlist=["x"]).check_submit(x.db, k)
        act_campaign(x.db, x.u, x.adv, HOLD.locked(x.db, k.id), "submit")
    c.status = "sent"; c.approved_by = x.u.id if d.get("by") != x.u.id else None; x.act("campaign.send", c.id, f"{len(made)} parts, {rs(c.budget)}"); return None

EXEC["campaign"] = (_send, lambda x, d: bool(c := x.db.get(EntCampaign, d["id"])) and c.company_id == x.id and within(x, c.scope))

@router.post("/ent/campaigns/{i}/send")
def send(i: str, x: Ctx = Depends(WRITE)):
    x.lock(); c = _one(x, i, True)
    if c.status not in ("draft", "waiting"): raise HTTPException(409, "This campaign is already sent")
    if waiting(x, [c.id]): raise HTTPException(409, "This campaign is waiting for approval")
    _inputs(x, body(c)); r = ask(x, "campaign", c.budget, {"id": c.id, "seal": seal(body(c)), "by": x.u.id, "name": c.name, "budget": c.budget}, ref=c.id)
    if r: c.status = "waiting"
    x.db.commit(); return {"status": c.status, "approvalId": r.id if r else None}

@router.post("/ent/campaigns/{i}/{what}")
def all_at_once(i: str, what: str, x: Ctx = Depends(WRITE)):
    """stop: running parts pause, parts still in review are cancelled. resume: the paused ones go on."""
    from . import ad_hold as HOLD
    from .routes_advertisers import act_campaign
    if what not in ("stop", "resume"): raise HTTPException(404, "Not found")
    x.lock(); c = _one(x, i, True); n = 0
    if c.status not in ("sent", "stopped"): raise HTTPException(409, "This campaign isn't running")
    for k in sorted(k.id for _, k in children(x, c.id)):
        p = HOLD.locked(x.db, k); do = ({"approved": "pause", "active": "pause", "pending": "cancel", "changes": "cancel"} if what == "stop" else {"paused": "resume"}).get(p.status)
        if do == "resume" and HOLD.by(x.db, p) not in HOLD.BUSINESS_MAY: continue      # our team paused this one: the others still go on
        if do: act_campaign(x.db, x.u, x.adv, p, do); n += 1
    c.status = "stopped" if what == "stop" else "sent"; x.act(f"campaign.{what}", c.id, f"{n} parts"); x.db.commit(); return cj(x, c, True)

@router.get("/ent/campaigns/{i}/report")
def report(i: str, by: str = Query("brand", pattern="^(brand|branch|zone)$"), x: Ctx = Depends(company("entCampaigns", "reports.read"))):
    c = cj(x, _one(x, i), True); n = names(x); bn = dict(x.db.execute(select(EntBranch.id, EntBranch.name).where(EntBranch.company_id == x.id, EntBranch.id.in_([p["branchId"] for p in c["parts"]]))).all()); g: dict = {}
    for p in c["parts"]:
        k = p[{"brand": "brandId", "branch": "branchId", "zone": "zone"}[by]]; r = g.setdefault(k, {"key": k, "name": {"brand": n, "branch": bn}.get(by, {}).get(k) or k or "No " + by, "budget": 0, "spent": 0, "impressions": 0, "clicks": 0, "parts": 0})
        r["parts"] += 1
        for f in ("budget", "spent", "impressions", "clicks"): r[f] += p[f] if isinstance(p[f], (int, float)) else 0
    return {"id": i, "name": c["name"], "by": by, "rows": sorted(g.values(), key=lambda r: (-r["spent"], r["name"]))}
