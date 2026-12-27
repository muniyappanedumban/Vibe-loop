"""The eight plans the owner asked for (26 Dec 2026), one card each on the Payments page. Not a second engine: each is an ordinary M.Plan with a fixed id
(std_<slot>), saved by routes_money.put_plans, bought with /money/subscribe, ended and renewed by routes_subs. No price is filled in here, and a plan without one can't be on sale.
Complete access (std_all) always holds every feature a plan can unlock, also ones added later (routes_subs.plan_features, entitlements.has).
  GET /admin/money/plan-slots            finance.read
  PUT /admin/money/plan-slots/{slot}     {name, price, features, perks, active, trialDays, period?}   the owner at once; other finance staff need a second person for what people pay"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm

router = APIRouter(tags=["money"]); PRE = "std_"; ALL_ID = "std_all"
# slot: (name, period, may its length be chosen, what it is)
SLOTS = {"single": ("Single plan", "1d", True, "A short pass, paid once."), "weekly": ("Weekly plan", "week", False, "For 7 days."), "monthly": ("Monthly plan", "month", False, "For 30 days."),
         "two_months": ("2-month plan", "60d", False, "For 60 days."), "six_months": ("6-month plan", "180d", False, "For 180 days."), "yearly": ("1-year plan", "year", False, "For 365 days."),
         "individual": ("Individual plan", "month", True, "For one person, only the features you tick."), "all": ("Complete plan", "month", True, "Every paid feature, also new ones.")}
LENGTHS = ("1d", "week", "month", "60d", "quarter", "180d", "year")
NAMES = {"auto_edits": "Automatic edits", "hd_download": "HD downloads", "watermark_free": "No watermark", "uhd_download": "4K downloads", "extra_storage": "More storage", "advanced_filters": "Advanced filters",
         "magic_filters": "Magic filters", "story_analytics": "Story numbers", "longer_moments": "Longer stories", "custom_moment_labels": "Own story labels", "priority_support": "Faster support", "creator_tools_pro": "Creator tools",
         "ad_free_glow": "Glow without ads", "business_team": "Business team", "business_updates": "More business updates", "ads_manager": "Ads Manager", "watch_party": "Watch Party", "rji:plus": "RAJI Plus", "rji:pro": "RAJI Pro", "rji:business": "RAJI Business", "myday": "The My Day plan"}

def names(keys) -> list[str]: return [NAMES.get(k, k.replace("_", " ").capitalize()) for k in keys]

def view(db: Session) -> dict:
    from .routes_money import admin_plan_json
    from .routes_subs import FEATURE_KEYS, GIVES
    n = dict(db.execute(select(M.Subscription.plan_id, func.count()).where(M.Subscription.status.in_(("active", "past_due")), M.Subscription.plan_id.startswith(PRE, autoescape=True)).group_by(M.Subscription.plan_id)).all()); out = []
    for k, (name, period, free, what) in SLOTS.items():
        p = db.get(M.Plan, PRE + k); j = admin_plan_json(p, db) if p else {}
        out.append({"slot": k, "id": PRE + k, "saved": bool(p), "name": j.get("name", name), "what": what, "period": j.get("period", period), "lengths": list(LENGTHS) if free else [], "price": (j.get("prices") or {}).get("IN"),
                    "active": bool(j.get("active")), "features": list(FEATURE_KEYS) if k == "all" else j.get("features", []), "all": k == "all", "perks": j.get("perks", []), "trialDays": j.get("trialDays", 0), "people": n.get(PRE + k, 0)})
    others = [{"id": p.id, "name": p.name} for p in db.scalars(select(M.Plan).where(M.Plan.active.is_(True), M.Plan.id.not_like("std\\_%"), M.Plan.id.not_like("%--%")).order_by(M.Plan.sort))]
    return {"plans": out, "features": [{"key": k, "name": x} for k, x in zip(GIVES, names(GIVES))], "others": others}

@router.get("/admin/money/plan-slots")
def slots(a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)): return view(db)

class SlotIn(BaseModel):
    name: str = Field(min_length=1, max_length=80); price: int | None = Field(None, ge=100, le=100_000_000); features: list[str] = Field(default_factory=list, max_length=30)
    perks: list[str] = Field(default_factory=list, max_length=10); active: bool = False; trialDays: int = Field(0, ge=0, le=30); period: str | None = None

@router.put("/admin/money/plan-slots/{slot}")
def save(slot: str, b: SlotIn, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    from .routes_money import PlanIn, admin_plan_json, lock_plans, put_plans
    if slot not in SLOTS: raise HTTPException(404, "Not found")
    if b.active and b.price is None: raise HTTPException(422, "Type a price first, then put the plan on sale")
    if b.active and slot != "all" and not b.features: raise HTTPException(422, "Tick at least one feature, so people get something for their money")
    _, period, free, _ = SLOTS[slot]
    if b.period and b.period != period and not (free and b.period in LENGTHS): raise HTTPException(422, "This plan has a fixed length")
    lock_plans(db); pid = PRE + slot; rows = [admin_plan_json(p, db) for p in db.scalars(select(M.Plan).order_by(M.Plan.sort, M.Plan.at))]; old = next((r for r in rows if r["id"] == pid), None)
    mine = PlanIn(id=pid, name=b.name.strip() or SLOTS[slot][0], perks=b.perks, period=b.period or (old or {}).get("period") or period, prices={"IN": b.price} if b.price is not None else {}, active=b.active, sort=100 + list(SLOTS).index(slot), trialDays=b.trialDays, features=[] if slot == "all" else b.features)
    got = put_plans([*(PlanIn(**{k: r[k] for k in PlanIn.model_fields}) for r in rows if r["id"] != pid), mine], a, db)
    return got if hasattr(got, "status_code") else view(db)      # 202: waits for a second person
