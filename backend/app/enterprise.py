"""LoopVib for Enterprise, part 1: companies, branches from a file, who sees what, requests, activity (features.enterprise and its parts, all OFF).
The company is always the signed-in person's own (biz_access.role_in), never one named in the request; an id of another company answers 404 like one that
doesn't exist. Off, globally or for the company: every route answers 404. Contract: .coord/ENTERPRISE_PREVIEW_13DEC.md. The admin desk is enterprise_admin.py."""
import csv, io, math
from dataclasses import dataclass
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import false, func, or_, select, tuple_
from sqlalchemy.orm import Session
from . import models as M, models_ads as A, biz_access as BA, csv_safe
from .brands import Brand
from .config_resolver import BASE
from .db import get_db
from .enterprise_models import EntActivity, EntBatch, EntBranch, EntCampaignItem, EntBudget, EntCompany, EntRequest, EntScope
from .feature_registry import META
from .ratelimit import limiter
from .security import audit, current_user

PARTS = {"entBulkSetup": "bulkSetup", "entCampaigns": "campaigns", "entBudgets": "budgets", "entPayments": "payments", "entDeals": "deals", "entBranchMap": "branchMap", "entRji": "rji"}
BASE["features"].setdefault("enterprise", False); META["enterprise"] = ("core", "vibeloop4", "high", ["adsManager"])
for _k in (*PARTS, "entSlabs", "entRequestForm", "entHelp", "entSso"): BASE["features"].setdefault(_k, False); META[_k] = ("core", "vibeloop4", "high" if _k in ("entPayments", "entSlabs", "entBudgets") else "normal", ["enterprise"])

TYPES = ("food", "retail", "travel", "other")
COMPANY_FEATURES = ("panel", "hush", "glow", "campaigns", "budgets", "payments", "deals", "branchMap", "rji", "bulkSetup")
LIMITS = {"brands": (1, 200), "branches": (1, 20_000), "people": (1, 2_000), "monthlySpend": (0, 100_000_000_000), "approvalAbove": (0, 100_000_000_000)}   # money in paise; monthlySpend 0 = nothing may be spent
MAX_ROWS, MAX_CSV, DAY = 2_000, 1_000_000, 86_400_000
COLS = ("code", "name", "brand", "zone", "address", "city", "state", "pincode", "lat", "lng", "radius_m", "status")
router = APIRouter()

def on(db: Session, u, key: str = "enterprise") -> bool:
    from .realtime import feature
    return bool(feature(db, u, "adsManager") is not False and feature(db, u, "enterprise") is True and (key == "enterprise" or feature(db, u, key) is True))

@dataclass
class Ctx:
    db: Session; u: M.User; adv: A.Advertiser; co: EntCompany; role: str; scope: EntScope | None
    @property
    def id(self) -> str: return self.co.id
    @property
    def can(self) -> set: return BA.GRANTS.get(self.role, set())
    def act(self, action: str, target: str = "", note: str = ""): note_act(self.db, self.id, self.u, action, target, note)
    def lock(self):
        """Counts and limits are decided one request at a time for a company."""
        self.co = self.db.scalar(select(EntCompany).where(EntCompany.id == self.id).with_for_update().execution_options(populate_existing=True)); return self.co

def rs(p: int | None) -> str:
    """Whole paise as people read them: ₹12,50,000 or ₹0.50. (":g" turns ten lakh into 1e+06.)"""
    if p is None: return "no limit"
    n = str(abs(p) // 100); head, tail = n[:-3], n[-3:]; g = []
    while head: g.insert(0, head[-2:]); head = head[:-2]
    return ("-" if p < 0 else "") + "₹" + ",".join([*g, tail]) + (f".{abs(p) % 100:02}" if p % 100 else "")

def note_act(db: Session, cid: str, u, action: str, target: str = "", note: str = ""):
    db.add(EntActivity(company_id=cid, user_id=u.id, who=(u.name or u.handle)[:120], action=action, target=target[:60], note=note[:300])); audit(db, u.handle, f"ent.{action}", f"{cid} {target} {note}"[:500])

def scope_of(db: Session, cid: str, uid: str, role: str) -> EntScope | None:
    """None: the whole company (owner, admin, or somebody given all of it). No saved row: an empty part, which shows nothing."""
    if role in ("owner", "admin"): return None
    s = db.get(EntScope, (cid, uid)); return None if s and s.all else s or EntScope(company_id=cid, user_id=uid, all=False, brand_ids=[], branch_ids=[], zones=[])

def empty(s: EntScope | None) -> bool: return bool(s) and not (s.brand_ids or s.branch_ids or s.zones)

def drop_scope(db: Session, adv_id: str, uid: str):
    """Left, removed, or moved into or out of the admin role: what they were given before never comes back by itself."""
    db.execute(EntScope.__table__.delete().where(EntScope.company_id == adv_id, EntScope.user_id == uid))

def ctx_of(db: Session, u: M.User, part: str = "", need: str = "", authorization: str = "", x_step_up: str = "") -> Ctx:
    """The caller's own company, or 404. need: a biz_access permission, or "manage" (owner/admin). Money and exports also ask for a fresh sign-in (step-up)."""
    if not on(db, u, part or "enterprise"): raise HTTPException(404, "Not found")
    adv, role = BA.membership(db, u); co = db.get(EntCompany, adv.id) if adv else None
    if not co or co.status == "closed" or not (co.features or {}).get("panel") or (part in PARTS and not co.features.get(PARTS[part])): raise HTTPException(404, "Not found")
    if co.status != "on" and need: raise HTTPException(403, "This company is frozen. Ask LoopVib support.")
    x = Ctx(db, u, adv, co, role, scope_of(db, co.id, u.id, role))
    if need == "manage":
        if role not in ("owner", "admin"): raise HTTPException(403, "Only the company owner or an admin can do that")
    elif need and need not in x.can: raise HTTPException(403, f"Your role ({role.replace('_', ' ')}) can't do this. Ask the company owner")
    if need in BA.STEP_UP: BA._step_up(db, u, BA.STEP_UP[need], authorization, x_step_up)
    return x

def company(part: str = "", need: str = ""):
    """FastAPI dependency: ctx_of for this request."""
    def dep(u: M.User = Depends(current_user), db: Session = Depends(get_db), authorization: str = Header(default=""), x_step_up: str = Header(default="")) -> Ctx:
        return ctx_of(db, u, part, need, authorization, x_step_up)
    return dep

def stopped(db: Session, adv_id: str) -> bool:
    """Frozen or closed by staff: nothing of this business is shown or charged, whatever the switches say."""
    return db.scalar(select(EntCompany.status).where(EntCompany.id == adv_id)) in ("frozen", "closed")

def limited(db: Session, adv_id: str, uid: str, role: str) -> bool:
    """This person sees only part of the company, so everything that shows the whole business is closed to them (biz_access.role_in, routes_org.my_org, poster_org)."""
    return db.get(EntCompany, adv_id) is not None and scope_of(db, adv_id, uid, role) is not None

def brand_limit(db: Session, adv_id: str) -> int | None:
    co = db.get(EntCompany, adv_id); return int(co.limits["brands"]) if co and (co.limits or {}).get("brands") else None

def branch_where(x: Ctx):
    """Every read of branches goes through here: this company, and this person's part of it."""
    w = [EntBranch.company_id == x.id, EntBranch.status != "removed"]
    if empty(x.scope): w.append(false())
    if s := x.scope:
        if s.brand_ids: w.append(EntBranch.brand_id.in_(s.brand_ids))
        if s.zones: w.append(EntBranch.zone.in_(s.zones))
        if s.branch_ids: w.append(EntBranch.id.in_(s.branch_ids))
    return w

def may_place(x: Ctx, brand_id: str, zone: str) -> bool:
    s = x.scope; return not s or (not empty(s) and not s.branch_ids and (not s.brand_ids or brand_id in s.brand_ids) and (not s.zones or zone in s.zones))

def my_brands(x: Ctx) -> list[Brand]:
    q = select(Brand).where(Brand.advertiser_id == x.id, Brand.ownership == "external", Brand.status == "active").order_by(Brand.name)
    if x.scope and (x.scope.brand_ids or empty(x.scope)): q = q.where(Brand.id.in_(x.scope.brand_ids))
    elif x.scope: q = q.where(Brand.id.in_(select(EntBranch.brand_id).where(*branch_where(x))))      # zones or branches only: the brands they are of
    return list(x.db.scalars(q))

def bj(b: EntBranch, names: dict) -> dict:
    return {"id": b.id, "code": b.code, "name": b.name, "brandId": b.brand_id, "brand": names.get(b.brand_id, ""), "zone": b.zone, "address": b.address, "city": b.city, "state": b.state,
            "pincode": b.pincode, "lat": b.lat, "lng": b.lng, "radiusM": b.radius_m, "status": b.status}

def names(x: Ctx) -> dict: return dict(x.db.execute(select(Brand.id, Brand.name).where(Brand.advertiser_id == x.id)).all())
def prefs(co: EntCompany) -> dict:
    """The company's own settings (not a person's: those are users.settings)."""
    return {**(co.settings or {})}

def co_json(x: Ctx) -> dict: return {"id": x.id, "name": x.adv.business_name, "type": x.co.type, "status": x.co.status, "settings": prefs(x.co), "contract": x.co.contract or {}}

SECTIONS = (("dashboard", "", "reports.read"), ("brands", "", "brands.read"), ("branches", "", "campaigns.read"), ("people", "", "manage"), ("ads", "entCampaigns", "campaigns.read"), ("budgets", "entBudgets", "billing.read"),
            ("deals", "entDeals", "campaigns.read"), ("payments", "entPayments", "billing.read"), ("invoices", "entPayments", "billing.read"), ("map", "entBranchMap", "campaigns.read"), ("rji", "entRji", "campaigns.read"), ("activity", "", "audit"), ("settings", "", "manage"))

def allowed(x: Ctx, need: str) -> bool:
    if need == "manage": return x.role in ("owner", "admin")
    if need == "audit": return x.role in ("owner", "admin") or (x.role in ("read_only", "viewer") and not x.scope)
    return need in x.can

@router.get("/ent/me")
def me(x: Ctx = Depends(company())):
    from .map_shapes import map_tiles
    f = {p: on(x.db, x.u, p) and bool(x.co.features.get(c)) for p, c in PARTS.items()}
    s = x.scope; live = x.co.status == "on"
    return {"company": co_json(x), "role": x.role, "scope": sj(s) if s else None, "can": sorted(x.can),
            "features": f, "hush": bool(x.co.features.get("hush")), "glow": bool(x.co.features.get("glow")), "map": map_tiles(x.db) if f["entBranchMap"] else None, "sections": [k for k, p, n in SECTIONS if live and (not p or f[p]) and allowed(x, n)] + (["help"] if live and on(x.db, x.u, "entHelp") else [])}      # help: everyone in the company, while entHelp is on (pages: enterprise_help.py)

@router.get("/ent/dashboard")
def dashboard(x: Ctx = Depends(company(need="reports.read"))):
    bs = my_brands(x); n = dict(x.db.execute(select(EntBranch.brand_id, func.count()).where(*branch_where(x)).group_by(EntBranch.brand_id)).all())
    return {"brands": len(bs), "branches": sum(n.values()), **_sum(x), "byBrand": [{"brandId": b.id, "name": b.name, "logoUrl": b.logo_url, "verified": b.verified, "branches": n.get(b.id, 0)} for b in bs]}

def _sum(x: Ctx) -> dict: from .enterprise_budgets import summary; return summary(x)

# ---------------- branches ----------------
class RowError(ValueError):
    """What is wrong with one row, in our own words (`say`). Only these reach the person; the words of any other fault stay on the server."""
    def __init__(self, say: str): super().__init__(say); self.say = say

def _num(v, lo, hi, what):
    if v in (None, ""): return None
    try: n = float(v)
    except ValueError: raise RowError(f"{what} must be a number")
    if not math.isfinite(n) or not lo <= n <= hi: raise RowError(f"{what} must be between {lo} and {hi}")
    return n

def clean(x: Ctx, r: dict, brands: dict) -> dict:
    """One branch as it will be stored; RowError says what to fix. Brands are looked up among this company's own only."""
    t = lambda k, n: " ".join(str(r.get(k) or "").replace("\x00", "").split())[:n + 1]      # noqa: E731
    v = {"code": t("code", 40), "name": t("name", 120), "zone": t("zone", 60), "address": t("address", 300), "city": t("city", 80), "state": t("state", 60), "pincode": t("pincode", 6)}
    for k, n in (("code", 40), ("name", 120), ("zone", 60), ("address", 300), ("city", 80), ("state", 60)):
        if len(v[k]) > n: raise RowError(f"{k} is longer than {n} characters")
    if not v["code"]: raise RowError("Add a branch code")
    if len(v["name"]) < 2: raise RowError("Add a branch name")
    b = str(r.get("brand") or "").strip()
    if not (bid := brands.get(b) or brands.get(b.lower())): raise RowError("Brand not found")
    if v["pincode"] and not (len(v["pincode"]) == 6 and v["pincode"].isascii() and v["pincode"].isdigit() and v["pincode"][0] != "0"): raise RowError("PIN code must have 6 digits")
    lat, lng = _num(r.get("lat"), 6, 38, "lat"), _num(r.get("lng"), 68, 98, "lng")
    if (lat is None) != (lng is None): raise RowError("Give both lat and lng, or neither")
    if not may_place(x, bid, v["zone"]): raise RowError("This brand or zone is outside your part of the company")
    st = str(r.get("status") or "open").strip().lower()
    if st not in ("open", "closed"): raise RowError("status must be open or closed")
    return {**v, "brand_id": bid, "lat": lat, "lng": lng, "radius_m": int(_num(r.get("radius_m"), 0, 100_000, "radius_m") or 0), "status": st}

def brand_map(x: Ctx) -> dict:
    bs = my_brands(x); return {**{b.name.strip().lower(): b.id for b in bs}, **{b.id: b.id for b in bs}}

def read_csv(text: str) -> list[dict]:
    if len(text.encode()) > MAX_CSV: raise HTTPException(413, "The file is larger than 1 MB")
    try:
        rd = csv.DictReader(io.StringIO(text.lstrip("﻿")), strict=True); heads = [(h or "").strip().lower() for h in rd.fieldnames or []]; rd.fieldnames = heads
        if miss := [c for c in ("code", "name", "brand") if c not in heads]: raise HTTPException(400, f"The file needs these columns: {', '.join(miss)}")
        if len(set(heads)) != len(heads): raise HTTPException(400, "A column is there twice")
        out = []
        for r in rd:
            if len(out) >= MAX_ROWS: raise HTTPException(413, f"At most {MAX_ROWS} rows in one file")
            out.append({k: (v[1:] if isinstance(v, str) and v[:1] == "'" and v[1:2] in ("=", "+", "-", "@") else v) for k, v in r.items() if k in COLS})      # our own export puts the ' there
    except csv.Error: raise HTTPException(400, "The file isn't a valid CSV")
    if not out: raise HTTPException(400, "The file has no rows")
    return out

def check_rows(x: Ctx, rows: list[dict]) -> list[dict]:
    bm = brand_map(x); codes = {str(r.get("code") or "").strip() for r in rows}
    taken = set(x.db.scalars(select(EntBranch.code).where(EntBranch.company_id == x.id, EntBranch.code.in_(codes)))); seen, out = {}, []
    for i, r in enumerate(rows, 1):
        try:
            v = clean(x, r, bm)
            if v["code"] in seen: raise RowError(f"Same code as row {seen[v['code']]}")
            if v["code"] in taken: raise RowError("You already have a branch with this code")
            seen[v["code"]] = i; out.append({"row": i, "ok": True, "error": None, "value": v})
        except RowError as e: out.append({"row": i, "ok": False, "error": e.say, "value": {k: str(r.get(k) or "")[:120] for k in ("code", "name", "brand")}})
    return out

def room_for(x: Ctx, n: int):
    have = x.db.scalar(select(func.count()).select_from(EntBranch).where(EntBranch.company_id == x.id, EntBranch.status != "removed")) or 0
    if have + n > int((x.co.limits or {}).get("branches") or 0): raise HTTPException(409, f"Your plan has room for {x.co.limits.get('branches') or 0} branches. You have {have}")

class CsvIn(BaseModel): csv: str = Field(min_length=1, max_length=MAX_CSV)
class ImportIn(CsvIn): idem: str = Field(min_length=8, max_length=60, pattern=r"^[\w.-]+$")
class BranchIn(BaseModel):
    code: str = Field(min_length=1, max_length=40); name: str = Field(min_length=2, max_length=120); brandId: str = Field(max_length=40); zone: str = Field(default="", max_length=60)
    address: str = Field(default="", max_length=300); city: str = Field(default="", max_length=80); state: str = Field(default="", max_length=60); pincode: str = Field(default="", max_length=6)
    lat: float | None = None; lng: float | None = None; radiusM: int = Field(default=0, ge=0, le=100_000); status: str = Field(default="open", pattern="^(open|closed)$")

BULK = company("entBulkSetup", "brands.write")

@router.get("/ent/brands")
def list_brands(x: Ctx = Depends(company(need="brands.read"))):
    return {"items": [{"id": b.id, "name": b.name, "logoUrl": b.logo_url, "verified": b.verified} for b in my_brands(x)]}      # adding and editing stay /business/brands

@router.get("/ent/branches")
def branches(brand: str = Query("", max_length=40), zone: str = Query("", max_length=60), q: str = Query("", max_length=60), cursor: str = Query("", max_length=40), limit: int = Query(100, ge=1, le=500),
             x: Ctx = Depends(company(need="campaigns.read"))):
    w = branch_where(x)
    if brand: w.append(EntBranch.brand_id == brand)
    if zone: w.append(EntBranch.zone == zone)
    if q.strip(): w.append(or_(EntBranch.name.icontains(q.strip(), autoescape=True), EntBranch.code.icontains(q.strip(), autoescape=True), EntBranch.city.icontains(q.strip(), autoescape=True)))
    if cursor:
        c = x.db.scalar(select(EntBranch).where(EntBranch.id == cursor, *branch_where(x)))
        if not c: raise HTTPException(400, "Start the list again")
        w.append(tuple_(EntBranch.name, EntBranch.id) > (c.name, c.id))
    rows = list(x.db.scalars(select(EntBranch).where(*w).order_by(EntBranch.name, EntBranch.id).limit(limit + 1))); n = names(x)
    zones = [z for z in x.db.scalars(select(EntBranch.zone).where(*branch_where(x)).distinct().order_by(EntBranch.zone)) if z]
    return {"items": [bj(b, n) for b in rows[:limit]], "next": rows[limit - 1].id if len(rows) > limit else None, "zones": zones}

@router.get("/ent/branches.csv")
def export(x: Ctx = Depends(company(need="reports.export"))):
    n = names(x); f = io.StringIO(); w = csv.writer(f); w.writerow(COLS)
    for b in x.db.scalars(select(EntBranch).where(*branch_where(x)).order_by(EntBranch.name, EntBranch.id).limit(20_000)):
        w.writerow(csv_safe.row([b.code, b.name, n.get(b.brand_id, ""), b.zone, b.address, b.city, b.state, b.pincode, b.lat, b.lng, b.radius_m, b.status]))
    x.act("branches.export"); x.db.commit()
    return Response(f.getvalue(), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="branches.csv"', "Cache-Control": "no-store"})

def _raw(b: BranchIn) -> dict: return {**b.model_dump(), "brand": b.brandId, "radius_m": b.radiusM}

@router.post("/ent/branches")
def add_branch(b: BranchIn, x: Ctx = Depends(company(need="brands.write"))):
    x.lock(); r = check_rows(x, [_raw(b)])[0]
    if not r["ok"]: raise HTTPException(409 if "already" in r["error"] else 400, r["error"])
    room_for(x, 1); e = EntBranch(company_id=x.id, **r["value"]); x.db.add(e); x.db.flush(); x.act("branch.add", e.id, e.name); x.db.commit(); return bj(e, names(x))

@router.put("/ent/branches/{bid}")
def edit_branch(bid: str, b: BranchIn, x: Ctx = Depends(company(need="brands.write"))):
    x.lock(); e = x.db.scalar(select(EntBranch).where(EntBranch.id == bid, *branch_where(x)))
    if not e: raise HTTPException(404, "Branch not found")
    if x.scope and x.scope.branch_ids and (b.brandId, b.zone.strip()) != (e.brand_id, e.zone): raise HTTPException(403, "You can't move a branch to another brand or zone")
    try: v = clean(x if not (x.scope and x.scope.branch_ids) else Ctx(x.db, x.u, x.adv, x.co, x.role, None), _raw(b), brand_map(x))
    except RowError as er: raise HTTPException(400, er.say)
    if x.db.scalar(select(EntBranch.id).where(EntBranch.company_id == x.id, EntBranch.code == v["code"], EntBranch.id != bid)): raise HTTPException(409, "You already have a branch with this code")
    for k, val in v.items(): setattr(e, k, val)
    x.act("branch.edit", e.id, e.name); x.db.commit(); return bj(e, names(x))

@router.post("/ent/branches/check")
def check(b: CsvIn, x: Ctx = Depends(BULK)):
    r = check_rows(x, read_csv(b.csv)); return {"rows": r, "ready": sum(i["ok"] for i in r), "errors": sum(not i["ok"] for i in r)}

@router.post("/ent/branches/import")
def import_(b: ImportIn, x: Ctx = Depends(BULK)):
    """All rows or none. The same idem sent again answers what the first one did."""
    x.lock()
    if old := x.db.scalar(select(EntBatch).where(EntBatch.company_id == x.id, EntBatch.idem == b.idem)):
        if x.scope and old.user_id != x.u.id: raise HTTPException(409, "This file was already sent. Choose it again")      # says nothing about somebody else's
        return {"batchId": old.id, "saved": old.saved, "undone": bool(old.undone_at)}
    rows = check_rows(x, read_csv(b.csv))
    if bad := [r for r in rows if not r["ok"]]: raise HTTPException(400, {"message": f"{len(bad)} rows need fixing. Nothing was saved.", "rows": bad[:200]})
    room_for(x, len(rows)); bt = EntBatch(company_id=x.id, idem=b.idem, rows=len(rows), saved=len(rows), user_id=x.u.id); x.db.add(bt); x.db.flush()
    x.db.add_all([EntBranch(company_id=x.id, batch_id=bt.id, **r["value"]) for r in rows]); x.act("branches.import", bt.id, f"{len(rows)} branches"); x.db.commit()
    return {"batchId": bt.id, "saved": bt.saved, "undone": False}

@router.get("/ent/batches")
def batches(x: Ctx = Depends(BULK)):
    return {"items": [{"id": b.id, "saved": b.saved, "at": b.at, "undone": bool(b.undone_at), "canUndo": not b.undone_at and M.now_ms() - b.at < DAY} for b in x.db.scalars(select(EntBatch).where(EntBatch.company_id == x.id, *((EntBatch.user_id == x.u.id,) if x.scope else ())).order_by(EntBatch.at.desc()).limit(20))]}

@router.post("/ent/batches/{bid}/undo")
def undo(bid: str, x: Ctx = Depends(BULK)):
    x.lock(); bt = x.db.scalar(select(EntBatch).where(EntBatch.id == bid, EntBatch.company_id == x.id))
    if not bt or (x.scope and bt.user_id != x.u.id): raise HTTPException(404, "Not found")
    if bt.undone_at: return {"undone": True}
    if M.now_ms() - bt.at >= DAY: raise HTTPException(409, "This can be undone for 24 hours only")
    ids = list(x.db.scalars(select(EntBranch.id).where(EntBranch.company_id == x.id, EntBranch.batch_id == bid).order_by(EntBranch.id).with_for_update()))      # a budget, campaign or charge for one of them waits, then finds it gone
    if x.db.scalar(select(EntCampaignItem.campaign_id).where(EntCampaignItem.company_id == x.id, EntCampaignItem.branch_id.in_(ids)).limit(1)) or x.db.scalar(select(EntBudget.id).where(EntBudget.company_id == x.id, EntBudget.level == "branch", EntBudget.ref.in_(ids)).limit(1)):
        raise HTTPException(409, "A campaign or budget already uses one of these branches")
    x.db.execute(EntBranch.__table__.delete().where(EntBranch.company_id == x.id, EntBranch.batch_id == bid)); bt.undone_at = M.now_ms(); x.act("branches.undo", bid, f"{bt.saved} branches"); x.db.commit(); return {"undone": True}

# ---------------- people, settings, activity ----------------
class ScopeIn(BaseModel): all: bool = False; brandIds: list[str] = Field(default=[], max_length=200); branchIds: list[str] = Field(default=[], max_length=500); zones: list[str] = Field(default=[], max_length=50)

NOTHING = {"all": False, "brandIds": [], "branchIds": [], "zones": []}
def sj(s: EntScope) -> dict: return {"all": s.all, "brandIds": s.brand_ids, "branchIds": s.branch_ids, "zones": s.zones}

@router.get("/ent/people")
def people(x: Ctx = Depends(company(need="manage"))):
    from .routes_org import _org, _view
    v = _view(x.db, x.adv, _org(x.db, x.id), x.role); sc = {s.user_id: sj(s) for s in x.db.scalars(select(EntScope).where(EntScope.company_id == x.id))}
    return {"seats": v["seats"], "seatsUsed": v["seatsUsed"], "invites": v["invites"], "items": [{**m, "scope": sc.get(m["userId"], NOTHING) if m["role"] not in ("owner", "admin") else {**NOTHING, "all": True}} for m in v["members"]]}

@router.put("/ent/people/{uid}/scope")
def set_scope(uid: str, b: ScopeIn, x: Ctx = Depends(company(need="manage"))):
    from .routes_org import _org, lock
    lock(x.db, x.id); m = _org(x.db, x.id)["members"].get(uid)      # the workspace lock: never saved for somebody leaving at this moment
    if not m: raise HTTPException(404, "Not in this company")
    if m["role"] == "admin": raise HTTPException(400, "An admin sees the whole company. Change the role first")
    br, bn, zs = sorted(set(b.brandIds)), sorted(set(b.branchIds)), sorted({z.strip() for z in b.zones if z.strip()})
    if len(br) != len(set(x.db.scalars(select(Brand.id).where(Brand.advertiser_id == x.id, Brand.id.in_(br))))): raise HTTPException(404, "Brand not found")
    if len(bn) != len(set(x.db.scalars(select(EntBranch.id).where(EntBranch.company_id == x.id, EntBranch.id.in_(bn))))): raise HTTPException(404, "Branch not found")
    if b.all and (br or bn or zs): raise HTTPException(400, "Choose the whole company, or a part of it")
    s = EntScope(company_id=x.id, user_id=uid, all=b.all, brand_ids=br, branch_ids=bn, zones=zs, at=M.now_ms()); x.db.merge(s)
    x.act("people.scope", uid, "whole company" if b.all else f"{len(br)} brands, {len(bn)} branches, {len(zs)} zones" if br or bn or zs else "nothing"); x.db.commit(); return {"userId": uid, "scope": {"all": b.all, "brandIds": br, "branchIds": bn, "zones": zs}}

class SettingsIn(BaseModel):
    logoUrl: str = Field(default="", max_length=300, pattern=r"^(https://\S{4,290}|/media/[\w.-]+)?$"); colour: str = Field(default="", pattern=r"^(#[0-9a-fA-F]{6})?$"); languages: list[str] = Field(default=[], max_length=25)
    zones: list[str] = Field(default=[], max_length=50); radiusM: int = Field(default=5000, ge=0, le=100_000); lowBalance: int = Field(default=0, ge=0, le=100_000_000_000); alerts: bool = True; dailySummary: bool = False

@router.put("/ent/settings")
def put_settings(b: SettingsIn, x: Ctx = Depends(company(need="manage"))):
    from .media_publish import goes_live; goes_live(x.db, b.logoUrl, x.u.id, "The logo")
    new = b.model_copy(update={"languages": [l[:8] for l in b.languages], "zones": [z.strip()[:60] for z in b.zones if z.strip()]})
    x.lock(); x.co.settings = new.model_dump(); x.act("settings"); x.db.commit(); return co_json(x)

def activity_page(db: Session, cid: str, before: int | None) -> dict:
    q = select(EntActivity).where(EntActivity.company_id == cid).order_by(EntActivity.id.desc()).limit(51)
    rows = list(db.scalars(q.where(EntActivity.id < before) if before else q))
    return {"items": [{"id": a.id, "who": a.who, "action": a.action, "target": a.target, "note": a.note, "at": a.at} for a in rows[:50]], "next": rows[49].id if len(rows) > 50 else None}

@router.get("/ent/activity")
def activity(before: int | None = Query(None, ge=1), x: Ctx = Depends(company(need="campaigns.read"))):
    if not allowed(x, "audit"): raise HTTPException(403, "Only the owner, an admin or an auditor sees this")
    return activity_page(x.db, x.id, before)

# ---------------- asking for a company panel ----------------
class RequestIn(BaseModel):
    companyName: str = Field(min_length=2, max_length=120); type: str = Field(pattern="^(food|retail|travel|other)$"); brands: int = Field(ge=1, le=200); branches: int = Field(ge=1, le=20_000)
    gstin: str = Field(default="", max_length=15); email: str = Field(min_length=5, max_length=200, pattern=r"^[^@\s]+@[^@\s.]+(\.[^@\s.]+)+$"); need: str = Field(default="", max_length=2000)

def rj(r: EntRequest) -> dict: return {"id": r.id, "companyName": r.company_name, "type": r.type, "brands": r.brands, "branches": r.branches, "gstin": r.gstin, "email": r.email, "need": r.need, "status": r.status, "note": r.note, "companyId": r.company_id, "at": r.at}

@router.post("/ent/requests")
def ask(b: RequestIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on(db, u, "entRequestForm"): raise HTTPException(404, "Not found")
    from .adult import need_adult; need_adult(u, "Company accounts are for adults")
    from .routes_org import LEAVE_FIRST, gstin_ok, member_of
    if (wait := limiter.hit(f"entreq:{u.id}", 3, 86_400)): raise HTTPException(429, "You can send 3 requests a day", headers={"Retry-After": str(wait)})
    g = b.gstin.strip().upper()
    if g and not gstin_ok(g): raise HTTPException(400, "GSTIN is not valid (format or check digit)")
    if member_of(db, u.id): raise HTTPException(409, LEAVE_FIRST)
    db.get(M.User, u.id, with_for_update=True)
    adv = db.scalar(select(A.Advertiser.id).where(A.Advertiser.owner_id == u.id))
    if adv and db.get(EntCompany, adv): raise HTTPException(409, "You already have a company panel")
    r = db.scalar(select(EntRequest).where(EntRequest.user_id == u.id, EntRequest.status.in_(("new", "more"))))      # answering "we need more" changes the same request
    if r and r.status == "new": raise HTTPException(409, "Your request is already waiting")
    if not r: r = EntRequest(user_id=u.id); db.add(r)
    r.company_name, r.type, r.brands, r.branches, r.gstin, r.email, r.need, r.status, r.note = b.companyName.strip(), b.type, b.brands, b.branches, g, b.email.strip(), b.need.strip(), "new", ""
    db.flush(); audit(db, u.handle, "ent.request", r.id); db.commit(); return rj(r)

@router.get("/ent/requests/mine")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on(db, u, "entRequestForm"): raise HTTPException(404, "Not found")
    return {"items": [rj(r) for r in db.scalars(select(EntRequest).where(EntRequest.user_id == u.id).order_by(EntRequest.at.desc()).limit(10))]}
