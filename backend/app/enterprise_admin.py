"""LoopVib for Enterprise, the admin desk: requests, companies, templates (marketing; spending limits need finance). features.enterprise OFF: every route answers 404.
Freezing is at once and stops ads and the panel; nothing is deleted. Approving a request opens the panel; it never verifies the business for ads: that stays its own check."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import makerchecker as MC, models as M, models_ads as A
from .db import get_db
from .enterprise import COMPANY_FEATURES, LIMITS, activity_page, note_act, on, rj
from .enterprise_models import EntBranch, EntCompany, EntRequest, EntScope
from .perms import perm, user_perms

router = APIRouter(); MKT = perm("marketing")
_ON = ["panel", "glow", "campaigns", "budgets", "bulkSetup"]
TEMPLATES = {"food": {"features": [*_ON, "hush", "deals", "branchMap"], "radiusM": 5000}, "retail": {"features": [*_ON, "hush", "deals", "branchMap"], "radiusM": 10000},
             "travel": {"features": [*_ON, "branchMap"], "radiusM": 25000}, "other": {"features": ["panel", "glow"], "radiusM": 5000}}
DEFAULT_LIMITS = {"brands": 5, "branches": 100, "people": 20, "monthlySpend": 0, "approvalAbove": 0}      # 0: nothing may be spent, and everything needs a second person, until staff set it

def staff(a: M.User = Depends(MKT), db: Session = Depends(get_db)) -> M.User:
    if not on(db, a): raise HTTPException(404, "Not found")
    return a

def templates(db: Session) -> dict:
    r = db.get(M.KV, ("entdesk", "templates")); return {t: {**d, "limits": DEFAULT_LIMITS, **((r.value or {}).get(t) or {} if r else {})} for t, d in TEMPLATES.items()}

class Limits(BaseModel):
    model_config = ConfigDict(extra="forbid")
    brands: int | None = Field(None, ge=1, le=LIMITS["brands"][1]); branches: int | None = Field(None, ge=1, le=LIMITS["branches"][1]); people: int | None = Field(None, ge=1, le=LIMITS["people"][1])
    monthlySpend: int | None = Field(None, ge=0, le=LIMITS["monthlySpend"][1]); approvalAbove: int | None = Field(None, ge=0, le=LIMITS["approvalAbove"][1])
class TemplateIn(BaseModel): features: list[str] = Field(max_length=20); radiusM: int = Field(ge=0, le=100_000); limits: Limits; reason: str = Field(min_length=3, max_length=200)
class DecideIn(BaseModel): decision: str = Field(pattern="^(approve|more|reject)$"); note: str = Field(default="", max_length=300); template: str = Field(default="", pattern="^(food|retail|travel|other)?$")
class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")
    startAt: int | None = Field(None, ge=0, le=4_102_444_800_000); endAt: int | None = Field(None, ge=0, le=4_102_444_800_000); po: str = Field(default="", max_length=40)
class CompanyIn(BaseModel):
    features: dict[str, bool] | None = None; limits: Limits | None = None; contract: Contract | None = None; supportUser: str | None = Field(None, max_length=40); type: str | None = Field(None, pattern="^(food|retail|travel|other)$"); reason: str = Field(min_length=3, max_length=200)
class ReasonIn(BaseModel): reason: str = Field(min_length=3, max_length=200)

def _known(f):
    if bad := [k for k in f if k not in COMPANY_FEATURES]: raise HTTPException(400, f"Unknown feature: {bad[0]}")

def _locked(db: Session, cid: str) -> EntCompany:
    c = db.scalar(select(EntCompany).where(EntCompany.id == cid).with_for_update().execution_options(populate_existing=True))
    if not c: raise HTTPException(404, "Company not found")
    return c

def _seats(db: Session, cid: str, n: int):
    from .routes_org import _org, _save, lock
    lock(db, cid); o = _org(db, cid); o["seats"] = n; _save(db, cid, o)

def cj(db: Session, c: EntCompany) -> dict:
    a = db.get(A.Advertiser, c.id); n = db.scalar(select(func.count()).select_from(EntBranch).where(EntBranch.company_id == c.id, EntBranch.status != "removed")) or 0
    return {"id": c.id, "name": a.business_name if a else "", "businessStatus": a.status if a else None, "type": c.type, "status": c.status, "features": {k: bool((c.features or {}).get(k)) for k in COMPANY_FEATURES},
            "limits": c.limits, "settings": c.settings or {}, "contract": c.contract or {}, "supportUser": c.support_user, "branches": n, "at": c.at}

@router.get("/admin/ent/requests")
def requests(status: str = Query("new", pattern="^(new|more|approved|rejected|all)$"), a: M.User = Depends(staff), db: Session = Depends(get_db)):
    q = select(EntRequest).order_by(EntRequest.at.desc()).limit(200); rows = list(db.scalars(q if status == "all" else q.where(EntRequest.status == status)))
    hs = dict(db.execute(select(M.User.id, M.User.handle).where(M.User.id.in_([r.user_id for r in rows]))).all())
    own = dict(db.execute(select(A.Advertiser.owner_id, A.Advertiser.business_name).where(A.Advertiser.owner_id.in_([r.user_id for r in rows]))).all())      # the panel keeps this name
    return {"items": [{**rj(r), "handle": hs.get(r.user_id), "business": own.get(r.user_id)} for r in rows], "waiting": db.scalar(select(func.count()).select_from(EntRequest).where(EntRequest.status == "new")) or 0}

@router.post("/admin/ent/requests/{rid}")
def decide(rid: str, b: DecideIn, a: M.User = Depends(staff), db: Session = Depends(get_db)):
    r = db.scalar(select(EntRequest).where(EntRequest.id == rid).with_for_update().execution_options(populate_existing=True))
    if not r: raise HTTPException(404, "Request not found")
    if r.status not in ("new", "more"): raise HTTPException(409, f"This request is already {r.status}")
    if b.decision != "approve" and len(b.note.strip()) < 3: raise HTTPException(400, "Write what is missing, or why not")
    if b.decision == "approve":
        from .routes_org import member_of
        u = db.get(M.User, r.user_id, with_for_update=True)
        if not u or u.suspended: raise HTTPException(409, "This person's account is not active")
        if member_of(db, u.id): raise HTTPException(409, "This person joined another company's workspace")
        adv = db.scalar(select(A.Advertiser).where(A.Advertiser.owner_id == u.id))
        if not adv: adv = A.Advertiser(owner_id=u.id, business_name=r.company_name, email=r.email, category=r.type, tax_id=r.gstin); db.add(adv); db.flush()
        if db.get(EntCompany, adv.id): raise HTTPException(409, "This business already has a company panel")
        t = templates(db)[b.template or r.type]
        c = EntCompany(id=adv.id, type=b.template or r.type, status="on", features={k: True for k in t["features"]}, limits={**DEFAULT_LIMITS, **t["limits"], "monthlySpend": 0, "approvalAbove": 0}, settings={"radiusM": t["radiusM"]}, contract={})
        db.add(c); _seats(db, adv.id, c.limits["people"])
        from .routes_org import _org
        for uid in _org(db, adv.id)["members"]: db.merge(EntScope(company_id=adv.id, user_id=uid, all=True, brand_ids=[], branch_ids=[], zones=[]))      # people already in the business keep what they have; anyone later starts with nothing
        r.company_id = adv.id; note_act(db, adv.id, a, "company.open", r.id, b.note)
    r.status = {"approve": "approved", "more": "more", "reject": "rejected"}[b.decision]; r.note = b.note.strip(); r.by = a.handle
    words = {"approve": ("Your company panel is open", "Open Ads Manager to set up your brands and branches."), "more": ("We need a little more for your company request", r.note), "reject": ("Your company request wasn't approved", r.note)}[b.decision]
    db.add(M.Notice(user_id=r.user_id, kind="business", title=words[0], body=words[1], route="Business"))
    from .security import audit; audit(db, a.handle, f"ent.request.{b.decision}", f"{r.id} {b.note}"[:500]); db.commit(); return rj(r)

@router.get("/admin/ent/companies")
def companies(q: str = Query("", max_length=60), a: M.User = Depends(staff), db: Session = Depends(get_db)):
    s = select(EntCompany).join(A.Advertiser, A.Advertiser.id == EntCompany.id).order_by(A.Advertiser.business_name).limit(200)
    if q.strip(): s = s.where(A.Advertiser.business_name.icontains(q.strip(), autoescape=True))
    return {"items": [cj(db, c) for c in db.scalars(s)]}

@router.get("/admin/ent/companies/{cid}")
def one(cid: str, a: M.User = Depends(staff), db: Session = Depends(get_db)):
    c = db.get(EntCompany, cid)
    if not c: raise HTTPException(404, "Company not found")
    return cj(db, c)

@router.get("/admin/ent/companies/{cid}/activity")
def company_activity(cid: str, before: int | None = Query(None, ge=1), a: M.User = Depends(staff), db: Session = Depends(get_db)): one(cid, a, db); return activity_page(db, cid, before)

@router.put("/admin/ent/companies/{cid}")
def change(cid: str, b: CompanyIn, a: M.User = Depends(staff), db: Session = Depends(get_db)):
    c = _locked(db, cid)
    if c.status == "closed": raise HTTPException(409, "This company is closed")
    lim = b.limits.model_dump(exclude_none=True) if b.limits else {}
    money = {k: v for k, v in lim.items() if k in ("monthlySpend", "approvalAbove") and v != (c.limits or {}).get(k)}
    if money:
        if a.role != "owner" and "finance.write" not in user_perms(db, a): raise HTTPException(403, "Finance staff set the spending limits")
        if (g := MC.gate(db, a, "policy", "ent.company", {"cid": cid, "body": b.model_dump(exclude_none=True)}, max(0, money.get("monthlySpend", 0) - int((c.limits or {}).get("monthlySpend") or 0)), f"Company limits {cid}: {b.reason}")): return g
    if b.features is not None: _known(b.features); c.features = {**(c.features or {}), **b.features}
    if lim:
        c.limits = {**(c.limits or {}), **lim}
        if "people" in lim: _seats(db, cid, lim["people"])
    if b.contract:
        if b.contract.startAt and b.contract.endAt and b.contract.endAt <= b.contract.startAt: raise HTTPException(400, "The contract must end after it starts")
        c.contract = b.contract.model_dump()
    if b.type: c.type = b.type
    if b.supportUser is not None:
        from .perms import STAFF_ROLES
        s = db.get(M.User, b.supportUser) if b.supportUser else None
        if b.supportUser and (not s or s.role not in STAFF_ROLES): raise HTTPException(400, "The support contact must be a staff account")
        c.support_user = b.supportUser or None
    note_act(db, cid, a, "company.change", ",".join(k for k in ("features", "limits", "contract", "type", "supportUser") if getattr(b, k) is not None), b.reason); db.commit(); return cj(db, c)

@MC.register("ent.company")
def _exec(db, p, approver): return change(p["cid"], CompanyIn(**p["body"]), approver, db)

@router.post("/admin/ent/companies/{cid}/{what}")
def state(cid: str, what: str, b: ReasonIn, a: M.User = Depends(staff), db: Session = Depends(get_db)):
    to = {"freeze": "frozen", "resume": "on", "close": "closed"}.get(what)
    if not to: raise HTTPException(404, "Not found")
    c = _locked(db, cid)
    if c.status == to: return cj(db, c)
    if c.status == "closed": raise HTTPException(409, "This company is closed")
    if to == "closed" and c.status != "frozen": raise HTTPException(409, "Freeze the company first. Closing comes after the final invoice and the data export")
    c.status = to; note_act(db, cid, a, f"company.{what}", "", b.reason)
    if (adv := db.get(A.Advertiser, cid)): db.add(M.Notice(user_id=adv.owner_id, kind="business", title={"on": "Your company panel is open again", "frozen": "Your company panel is frozen", "closed": "Your company panel is closed"}[to], body=b.reason, route="Business"))
    db.commit(); return cj(db, c)

@router.get("/admin/ent/templates")
def get_templates(a: M.User = Depends(staff), db: Session = Depends(get_db)): return {"items": templates(db), "features": COMPANY_FEATURES, "limits": LIMITS}

@router.put("/admin/ent/templates/{t}")
def put_template(t: str, b: TemplateIn, a: M.User = Depends(staff), db: Session = Depends(get_db)):
    if t not in TEMPLATES: raise HTTPException(404, "No such template")
    _known(b.features); lim = b.limits.model_dump(exclude_none=True)
    if lim.get("monthlySpend") or lim.get("approvalAbove"): raise HTTPException(400, "Spending limits are set on each company by finance staff. A new company starts at 0")
    from .kvutil import kv_lock
    r = kv_lock(db, "entdesk", "templates"); r.value = {**(r.value or {}), t: {"features": sorted(set(b.features)), "radiusM": b.radiusM, "limits": {**DEFAULT_LIMITS, **lim}}}
    from .security import audit; audit(db, a.handle, "ent.template", f"{t} {b.reason}"); db.commit(); return templates(db)[t]
