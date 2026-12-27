"""My Day (owner's final yes, 14 Dec; contract in .coord/DAILY_LIFE_14DEC.md): one page in Tools with parts for moving, food, sleep, focus, a
calendar, quick actions and RAJI. features.myDay and one switch per part, all OFF.

What the server holds, and what it never holds:
  * HEALTH DATA STAYS ON THE PHONE. No route here accepts steps, meals, sleep, mood, medicine or a route on the map. The server keeps the
    switches, each part's access and price, the plan periods a person paid for (order ids and end times), a COUNT of uses of a priced part
    per day (a number, never what was done) and the recipes.
  * No ads on any My Day screen in step 1 (ADS is fixed False), and nothing here is read by ads or by RAJI's learning.
  * Calories are for known adults only (ADULT_PARTS): fixed in code, no switch widens it.
  * Recipes are shown only when PUBLISHED and CHECKED by a named person; any edit removes the check (a different staff member checks again).

  GET  /me/myday                       404 while off. Each part: on, access (free | paid | plan), allowed, why, uses left today, price
  POST /myday/use/{part}               counts one use of a priced part; 402 with the price when today's free uses are gone
  POST /myday/trial                    once per person, when the admin set trial days
  POST /myday/subscribe                the plan (month | year) or one part for a day: a payment link (create_order, kind "myday"). Adults only
  GET  /myday/recipes · /myday/recipes/{slug}?servings= · /public/myday/recipes/{slug}
  GET  /admin/myday · PUT /admin/myday/parts (config) · PUT /admin/myday/prices (finance)
  GET/PUT/DELETE /admin/myday/recipes[/{slug}] (content) · POST …/check · POST …/publish
Staff accounts are never asked to pay. Nothing renews by itself."""
import re
from datetime import datetime
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["my-day"])
NS, ENT, USE, RECIPE = "myday", "myday_ent", "myday_use", "myday_recipe"
DAY = 86_400_000
PERIOD_MS = {"month": 30 * DAY, "quarter": 91 * DAY, "year": 365 * DAY}      # quarter: plan_terms planLengths (OFF)
ADS = False                                   # step 1: no ads in My Day. Health data never chooses an ad (Google and Apple rules); not a setting
# part id -> (its switch, the switches it also needs)
PARTS = {
    "move": ("myDayMove", []), "workouts": ("myDayWorkouts", []), "yoga": ("myDayYoga", []), "activities": ("myDayActivities", []),
    "activityView": ("myDayActivityView", []), "food": ("myDayFood", []), "planner": ("myDayPlanner", ["myDayFood"]),
    "calories": ("myDayCalories", ["myDayFood"]), "recipes": ("myDayRecipes", []), "habits": ("myDayHabits", []),
    "reminders": ("myDayReminders", []), "vibe": ("myDayVibe", []), "calendar": ("myDayCalendar", []), "sleep": ("myDaySleep", []),
    "focus": ("myDayFocus", []), "quick": ("myDayQuick", []), "raji": ("myDayRaji", ["rji"]), "nearMe": ("myDayNearMe", []),
    # the owner's 37 parts, 16 Dec: all kept on the phone like the rest
    "rings": ("myDayRings", ["myDayHabits"]), "garden": ("myDayGarden", ["myDayVibe"]), "routines": ("myDayRoutines", []), "friend": ("myDayFriend", []), "jars": ("myDayJars", []),
    "timer": ("myDayTimer", []), "head": ("myDayHead", ["rji"]), "energy": ("myDayEnergy", ["rji"]), "brief": ("myDayBrief", ["rji"]),
    # ideas, 21 Dec: on the phone like the rest
    "gratitude": ("myDayGratitude", []), "study": ("myDayStudy", []), "budget": ("myDayBudget", []), "weekend": ("myDayWeekend", []), "commute": ("myDayCommute", []), "times": ("myDayTimes", []),
}
ADULT_PARTS = frozenset({"calories"})         # owner: calorie numbers for adults only
AGES = (13, 16, 18)
BASE["features"].setdefault("myDayMonthPdf", False); META["myDayMonthPdf"] = ("core", "vibeloop10", "low", ["myDayActivityView"])   # month as a PDF, made on the phone (expo-print, next app build)
BASE["features"].setdefault("myDay", False); META["myDay"] = ("core", "vibeloop-myday", "medium", [])
for _id, (_sw, _needs) in PARTS.items():
    BASE["features"].setdefault(_sw, False); META[_sw] = ("core", "vibeloop-myday", "medium", ["myDay", *_needs])

NOT_DOCTOR = "My Day gives general tips only. It is not a doctor. For pain, pregnancy, illness or any medicine, see a doctor."
DEFAULT_PART = {"access": "free", "freeUses": 0, "price": 0, "minAge": 18}      # owner 14 Dec: 18 to start, as sign-up is today; the admin may lower a part (never calories)
DEFAULT = {"parts": {p: dict(DEFAULT_PART) for p in PARTS},
           "plan": {"on": False, "month": 0, "quarter": 0, "year": 0, "trialDays": 0, "discountPct": 0},
           "pinHome": False, "tradition": "thirukanitha", "notDoctor": NOT_DOCTOR}


def config(db: Session) -> dict:
    r = db.get(M.KV, (NS, "config")); v = (r.value if r else None) or {}
    parts = {p: {**DEFAULT["parts"][p], **{k: x for k, x in ((v.get("parts") or {}).get(p) or {}).items() if k in DEFAULT_PART}} for p in PARTS}
    for p in ADULT_PARTS: parts[p]["minAge"] = 18
    return {"parts": parts, "plan": {**DEFAULT["plan"], **{k: x for k, x in (v.get("plan") or {}).items() if k in DEFAULT["plan"]}},
            "pinHome": bool(v.get("pinHome", False)), "tradition": v.get("tradition") if v.get("tradition") in ("thirukanitha", "vakya") else "thirukanitha",
            "notDoctor": str(v.get("notDoctor") or NOT_DOCTOR)[:300]}


def on(db: Session, u: M.User | None, part: str | None = None) -> bool:
    """Is My Day (or one part of it) switched on for this person? The switch system already applies place, plan, age group and chosen people."""
    from .realtime import feature
    if not feature(db, u, "myDay"): return False
    if part is None: return True
    sw, needs = PARTS[part]
    return feature(db, u, sw) and all(feature(db, u, n) for n in needs)

def need(db: Session, u: M.User | None, part: str | None = None) -> None:
    if not on(db, u, part): raise HTTPException(404, "Not available")

def today_ist() -> str:
    from .activity import IST
    return datetime.now(IST).strftime("%Y%m%d")

def age(u: M.User) -> int | None:
    from .adult import birth_of
    from .routes_trust import age_of
    b = birth_of(u)
    return age_of(b) if b else None

def old_enough(u: M.User, min_age: int) -> bool:
    """18 needs a KNOWN adult (adult.py: no date of birth is not an adult). Below that, a person marked as a teen or without a date passes 13 and 16 only by their date."""
    from .adult import is_known_adult
    if min_age >= 18: return is_known_adult(u)
    a = age(u)
    return a is not None and a >= min_age


# ---------------------------------------------------------------- what a person has paid for (ids and end times only)
def _ent(db: Session, uid: str) -> dict:
    r = db.get(M.KV, (ENT, uid)); return (r.value if r else None) or {}

def _until(orders: dict) -> int:
    return max([int(x) for x in orders.values()] or [0])

def bundled(db: Session, u: M.User) -> bool:
    """"myday" among the features of the person's LoopVib plan (the existing plan page), while that plan is entitled."""
    from .routes_subs import current_sub, entitled, plan_features
    s = current_sub(db, u.id)
    return bool(s and entitled(s) and "myday" in plan_features(db, s.plan_id))

def plan_of(db: Session, u: M.User) -> dict | None:
    """{until, source} while the person holds the My Day plan: staff always, then paid or trial periods, then a LoopVib plan that carries it."""
    from .perms import is_staff
    if is_staff(u): return {"until": None, "source": "staff"}
    e = _ent(db, u.id); now = M.now_ms()
    paid = _until((e.get("plan") or {}).get("orders") or {}); trial = int((e.get("trial") or {}).get("until") or 0)
    if paid > now: return {"until": paid, "source": "paid"}
    if trial > now: return {"until": trial, "source": "trial"}
    if bundled(db, u): return {"until": None, "source": "plan"}
    return None

def pass_until(db: Session, uid: str, part: str) -> int:
    return _until((((_ent(db, uid).get("parts") or {}).get(part)) or {}).get("orders") or {})

def used_today(db: Session, uid: str, part: str) -> int:
    r = db.get(M.KV, (USE, f"{uid}:{today_ist()}")); return int(((r.value if r else None) or {}).get(part) or 0)

def part_state(db: Session, u: M.User, part: str, cfg: dict, mine: dict | None) -> dict:
    from .place_prices import price_at
    c = cfg["parts"][part]; is_on = on(db, u, part)
    out = {"on": is_on, "access": c["access"], "freeUses": c["freeUses"], "price": price_at(db, u, f"myday:part:{part}", c["price"]), "usesLeft": None, "allowed": False, "why": None}
    if not is_on: out["why"] = "off"; return out
    if not old_enough(u, c["minAge"]): out["why"] = "age"; return out
    if c["access"] == "free" or (mine and mine["source"] == "staff"): out["allowed"] = True; return out
    if mine: out["allowed"] = True; return out                              # the My Day plan includes every part
    if c["access"] == "plan": out["why"] = "plan"; return out
    if pass_until(db, u.id, part) > M.now_ms(): out["allowed"] = True; return out
    left = max(0, c["freeUses"] - used_today(db, u.id, part)); out["usesLeft"] = left
    out["allowed"] = left > 0; out["why"] = None if left > 0 else "uses"
    return out


@router.get("/me/myday")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u)
    from .adult import is_known_adult
    cfg = config(db); m = plan_of(db, u); e = _ent(db, u.id)
    return {"parts": {p: part_state(db, u, p, cfg, m) for p in PARTS}, "plan": {**_plan_here(db, u, cfg["plan"]), "mine": m, "trialUsed": bool(e.get("trial"))},
            "adult": is_known_adult(u), "pinHome": cfg["pinHome"], "tradition": cfg["tradition"], "notDoctor": cfg["notDoctor"], "ads": ADS,
            "healthData": "on this phone only", "renewsItself": False}


@router.post("/myday/use/{part}")
def use(part: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if part not in PARTS: raise HTTPException(404, "Not available")
    need(db, u, part)
    cfg = config(db); st = part_state(db, u, part, cfg, plan_of(db, u))
    if st["why"] == "age": raise HTTPException(403, "This part is for adults (18+)" if cfg["parts"][part]["minAge"] >= 18 else "This part is not for your age yet")
    if st["why"] == "plan": raise HTTPException(402, "This part is in the My Day plan")
    if st["usesLeft"] is None: return {"allowed": True, "usesLeft": None}   # free, plan, day pass or staff: nothing is counted
    r = kv_lock(db, USE, f"{u.id}:{today_ist()}"); v = dict(r.value or {}); n = int(v.get(part) or 0)
    if n >= cfg["parts"][part]["freeUses"]:
        raise HTTPException(402, {"message": "Today's free uses are used up", "price": st["price"], "plan": cfg["plan"]["on"]})
    v[part] = n + 1; r.value = v; db.commit()
    return {"allowed": True, "usesLeft": cfg["parts"][part]["freeUses"] - n - 1}


@router.post("/myday/trial")
def trial(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u)
    p = config(db)["plan"]
    if not p["on"] or not p["trialDays"]: raise HTTPException(404, "No trial right now")
    r = kv_lock(db, ENT, u.id); v = dict(r.value or {})
    if v.get("trial"): raise HTTPException(409, "You have already had the trial")
    if (m := plan_of(db, u)) and m["source"] != "trial": raise HTTPException(409, "You already have the My Day plan")
    v["trial"] = {"until": M.now_ms() + p["trialDays"] * DAY, "at": M.now_ms()}; r.value = v
    audit(db, u.handle, "myday.trial", f"{p['trialDays']}d"); db.commit()
    return {"mine": plan_of(db, u)}


class SubscribeIn(BaseModel):
    what: Literal["plan", "part"]; period: Literal["month", "quarter", "year"] = "month"; part: str | None = Field(default=None, max_length=20)
    provider: Literal["razorpay", "cashfree"] | None = None

def plan_price(p: dict, period: str) -> int:
    """The yearly price with the admin's discount taken off, in whole paise."""
    amount = int(p[period] or 0)
    return amount - amount * int(p["discountPct"]) // 100 if period == "year" else amount

def _plan_here(db: Session, u: M.User, p: dict) -> dict:
    """The plan with the prices of where this person lives. A yearly price for a place has the discount in it already."""
    from .place_prices import price_at
    from .plan_terms import periods
    p = {**p, "quarter": price_at(db, u, "myday:plan:quarter", p["quarter"])} if "quarter" in periods(db) else {k: v for k, v in p.items() if k != "quarter"}
    base = plan_price(p, "year"); year = price_at(db, u, "myday:plan:year", base); m = price_at(db, u, "myday:plan:month", p["month"])
    return {**p, "month": m} if year == base else {**p, "month": m, "year": year, "discountPct": 0}

@router.post("/myday/subscribe")
def subscribe(b: SubscribeIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u)
    from .adult import need_adult; need_adult(u, "Paid services are for adults (18+)")
    from .place_prices import price_at
    cfg = config(db)
    if b.what == "plan":
        from .plan_terms import periods
        if not cfg["plan"]["on"] or b.period not in periods(db): raise HTTPException(404, "The My Day plan is not offered right now")
        amount = price_at(db, u, f"myday:plan:{b.period}", plan_price(cfg["plan"], b.period)); ref = f"plan:{b.period}"; words = f"My Day plan ({b.period})"
    else:
        if b.part not in PARTS or cfg["parts"][b.part]["access"] != "paid": raise HTTPException(404, "Not available")
        need(db, u, b.part)
        amount = price_at(db, u, f"myday:part:{b.part}", int(cfg["parts"][b.part]["price"] or 0)); ref = f"part:{b.part}"; words = f"My Day: {b.part}, one day"
    if amount <= 0: raise HTTPException(409, "This has no price yet")
    from .routes_money import create_order, gate
    gate(db, u, "subscriptions")
    return create_order(db, u, kind="myday", ref_id=ref, creator_id=None, amount=amount, currency="INR", provider=b.provider, description=words)


def on_paid(db: Session, o: M.Order) -> bool:
    """routes_money.mark_paid (verified provider message only): an order of kind "myday" starts or extends the plan, or opens one part for a day.
    Idempotent per order; an order whose money went back is never given again."""
    if o.kind != "myday": return False
    what, _, x = (o.ref_id or "").partition(":")
    r = kv_lock(db, ENT, o.user_id); v = dict(r.value or {})
    if o.id in (v.get("refunded") or []): return False
    now = M.now_ms()
    if what == "plan" and x in PERIOD_MS:
        slot = dict(v.get("plan") or {}); orders = dict(slot.get("orders") or {})
        if o.id in orders: return True
        orders[o.id] = max(now, _until(orders)) + PERIOD_MS[x]; v["plan"] = {**slot, "orders": orders}
    elif what == "part" and x in PARTS:
        parts = dict(v.get("parts") or {}); slot = dict(parts.get(x) or {}); orders = dict(slot.get("orders") or {})
        if o.id in orders: return True
        orders[o.id] = max(now, _until(orders)) + DAY; parts[x] = {**slot, "orders": orders}; v["parts"] = parts
    else: return False
    r.value = v; audit(db, f"order:{o.id}", "myday.paid", f"{o.user_id} {o.ref_id}"); return True


def on_money_back(db: Session, o: M.Order) -> int:
    """All of a "myday" order went back (a full refund or a lost chargeback): what it bought ends now."""
    if o.kind != "myday": return 0
    r = kv_lock(db, ENT, o.user_id); v = dict(r.value or {}); n = 0
    slots = [v.get("plan") or {}, *((v.get("parts") or {}).values())]
    for slot in slots:
        if o.id in (slot.get("orders") or {}): slot["orders"] = {k: x for k, x in slot["orders"].items() if k != o.id}; n += 1
    v["refunded"] = [*(v.get("refunded") or []), o.id][-200:]; r.value = dict(v)
    from sqlalchemy.orm.attributes import flag_modified; flag_modified(r, "value")
    if n: audit(db, f"order:{o.id}", "myday.ended", f"{o.user_id} money went back")
    return n


# ---------------------------------------------------------------- recipes: our own texts, hidden until a named person has checked them
DIETS = ("veg", "egg", "nonveg", "jain"); GOALS = ("balanced", "protein", "vegetables", "light")
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{1,58}[a-z0-9]$")
CLAIM = re.compile(r"\b(cures?|treats?|heals?|prevents?|detox|fat[- ]?burn\w*|weight[- ]?loss|lose weight|diabet\w*|cancer|blood pressure|cholesterol|thyroid|pcos|medicine)\b", re.I)

class Ingredient(BaseModel):
    name: str = Field(min_length=1, max_length=60); qty: float | None = Field(default=None, ge=0, le=10_000); unit: str = Field(default="", max_length=16)

class RecipeIn(BaseModel):
    title: str = Field(min_length=2, max_length=80); diet: Literal["veg", "egg", "nonveg", "jain"]; region: str = Field(default="", max_length=40)
    minutes: int = Field(ge=1, le=600); goals: list[Literal["balanced", "protein", "vegetables", "light"]] = Field(default_factory=list, max_length=4)
    servings: int = Field(default=2, ge=1, le=20); ingredients: list[Ingredient] = Field(min_length=1, max_length=40)
    steps: list[str] = Field(min_length=1, max_length=30); picture: str | None = Field(default=None, max_length=300)
    energyLow: int | None = Field(default=None, ge=0, le=3000); energyHigh: int | None = Field(default=None, ge=0, le=3000)   # kcal for ONE serving, a range
    energySource: str = Field(default="", max_length=120)

def checked_only(items: list[dict]) -> list[dict]:
    """The rule for every My Day text people read (recipes, workouts, yoga, festival dates): published AND checked by a named person."""
    return [x for x in items if x.get("published") and (x.get("checkedBy") or {}).get("name")]

def _all(db: Session) -> list[dict]:
    return sorted((r.value for r in db.scalars(select(M.KV).where(M.KV.ns == RECIPE)) if isinstance(r.value, dict) and r.value.get("slug")), key=lambda x: x["title"].lower())

def _qty(q: float | None, k: float) -> float | None:
    if q is None: return None
    x = q * k
    return round(x, 2) if x < 10 else round(x, 1)

def shown(x: dict, energy: bool, servings: int | None = None, full: bool = True) -> dict:
    n = servings or x["servings"]; k = n / x["servings"]
    out = {"slug": x["slug"], "title": x["title"], "diet": x["diet"], "region": x["region"], "minutes": x["minutes"], "goals": x["goals"], "picture": x.get("picture"),
           "servings": n, "checkedBy": {"name": x["checkedBy"]["name"], "role": x["checkedBy"].get("role", "")},
           "energy": {"low": x["energyLow"], "high": x["energyHigh"], "per": "serving", "estimate": True, "source": x.get("energySource") or ""}
                     if energy and x.get("energyLow") is not None and x.get("energyHigh") is not None else None}
    if full: out |= {"ingredients": [{**i, "qty": _qty(i.get("qty"), k)} for i in x["ingredients"]], "steps": x["steps"]}
    return out

def may_see_energy(db: Session, u: M.User | None) -> bool:
    from .adult import is_known_adult
    return bool(u) and is_known_adult(u) and on(db, u, "calories") and part_state(db, u, "calories", config(db), plan_of(db, u))["allowed"]

@router.get("/myday/recipes")
def recipes(diet: str | None = Query(None, max_length=8), region: str | None = Query(None, max_length=40), maxMinutes: int | None = Query(None, ge=1, le=600),
            goal: str | None = Query(None, max_length=12), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "recipes")
    e = may_see_energy(db, u)
    items = [x for x in checked_only(_all(db)) if (not diet or x["diet"] == diet) and (not region or x["region"].lower() == region.lower())
             and (not maxMinutes or x["minutes"] <= maxMinutes) and (not goal or goal in x["goals"])]
    from .realtime import feature
    names = feature(db, u, "fridgeLight") is True      # live engine: what goes into each, names only
    return {"items": [{**shown(x, e, full=False), **({"has": [i["name"] for i in x["ingredients"]]} if names else {})} for x in items], "diets": DIETS, "goals": GOALS, "regions": sorted({x["region"] for x in checked_only(_all(db)) if x["region"]})}

def _one(db: Session, slug: str) -> dict:
    r = db.get(M.KV, (RECIPE, slug)) if SLUG.match(slug) else None
    if not r or not checked_only([r.value]): raise HTTPException(404, "Not found")
    return r.value

@router.get("/myday/recipes/{slug}")
def recipe(slug: str, servings: int | None = Query(None, ge=1, le=20), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "recipes")
    return shown(_one(db, slug), may_see_energy(db, u), servings)

class CardIn(BaseModel): png: str = Field(min_length=100, max_length=8_000_000)

@router.post("/myday/recipes/{slug}/pdf")
def recipe_pdf(slug: str, b: CardIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    """The recipe picture the phone drew, on an A4 page. Keeps nothing. Not tied to the Design maker's switch."""
    import base64, binascii
    from .maker import design_pdf
    need(db, u, "recipes"); _one(db, slug)
    try: raw = base64.b64decode(b.png, validate=True)
    except (binascii.Error, ValueError): raise HTTPException(422, "That picture can't be made into a PDF")
    return {"pdf": base64.b64encode(design_pdf("resume", [raw])).decode()}

@router.get("/public/myday/recipes/{slug}")
def public_recipe(slug: str, db: Session = Depends(get_db)):
    """The share link. Open only while recipes are on for everyone; never an energy number (the reader's age is not known)."""
    need(db, None, "recipes")
    return shown(_one(db, slug), False)


# ---------------------------------------------------------------- admin
CFG = perm("config")
FIN = perm("finance")
CONTENT = perm("content")

@router.get("/admin/myday")
def admin_get(a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    rs = _all(db)
    return {**config(db), "switches": {"myDay": "myDay", **{p: sw for p, (sw, _) in PARTS.items()}}, "needs": {p: n for p, (_, n) in PARTS.items() if n},
            "adultOnly": sorted(ADULT_PARTS), "ages": AGES, "ads": ADS, "paymentsOpen": _payments_open(),
            "recipes": {"all": len(rs), "shown": len(checked_only(rs)), "waiting": len([x for x in rs if not (x.get("checkedBy") or {}).get("name")])},
            "note": "Health data stays on people's phones: this page never shows a person's steps, food, sleep or mood. No ads in My Day."}

def _payments_open() -> bool:
    from .first_release import no_payments
    return not no_payments()

class PartIn(BaseModel):
    access: Literal["free", "paid", "plan"] | None = None; freeUses: int | None = Field(default=None, ge=0, le=1000); minAge: Literal[13, 16, 18] | None = None

class PartsIn(BaseModel):
    parts: dict[str, PartIn] = Field(default_factory=dict); pinHome: bool | None = None; tradition: Literal["thirukanitha", "vakya"] | None = None
    notDoctor: str | None = Field(default=None, min_length=20, max_length=300); reason: str = Field(min_length=5, max_length=300)

@router.put("/admin/myday/parts")
def put_parts(b: PartsIn, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    if bad := [p for p in b.parts if p not in PARTS]: raise HTTPException(400, f"Unknown part: {bad[0]}")
    for p in ADULT_PARTS:
        if p in b.parts and b.parts[p].minAge not in (None, 18): raise HTTPException(400, "Calories are for adults only; the age cannot be lowered")
    r = kv_lock(db, NS, "config"); v = dict(r.value or {}); parts = dict(v.get("parts") or {})
    for p, x in b.parts.items(): parts[p] = {**(parts.get(p) or {}), **x.model_dump(exclude_none=True)}
    v["parts"] = parts
    for k in ("pinHome", "tradition", "notDoctor"):
        if getattr(b, k) is not None: v[k] = getattr(b, k)
    r.value = v; audit(db, a.handle, "myday.parts", f"{sorted(b.parts)} {b.reason}"[:300]); db.commit()
    return config(db)

class PriceIn(BaseModel):
    price: int = Field(ge=0, le=10_000_000)        # paise, for one day of one part

class PlanIn(BaseModel):
    on: bool | None = None; month: int | None = Field(default=None, ge=0, le=100_000_000); quarter: int | None = Field(default=None, ge=0, le=300_000_000); year: int | None = Field(default=None, ge=0, le=1_000_000_000)
    trialDays: int | None = Field(default=None, ge=0, le=90); discountPct: int | None = Field(default=None, ge=0, le=90)

class PricesIn(BaseModel):
    parts: dict[str, PriceIn] = Field(default_factory=dict); plan: PlanIn | None = None; reason: str = Field(min_length=5, max_length=300)

@router.put("/admin/myday/prices")
def put_prices(b: PricesIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Prices are typed by the admin; none is built in. A change never touches a period somebody already paid for (those keep their own end time)."""
    if bad := [p for p in b.parts if p not in PARTS]: raise HTTPException(400, f"Unknown part: {bad[0]}")
    r = kv_lock(db, NS, "config"); v = dict(r.value or {}); parts = dict(v.get("parts") or {})
    for p, x in b.parts.items(): parts[p] = {**(parts.get(p) or {}), "price": x.price}
    v["parts"] = parts
    if b.plan: v["plan"] = {**(v.get("plan") or {}), **b.plan.model_dump(exclude_none=True)}
    new = {**DEFAULT["plan"], **(v.get("plan") or {})}
    if new["on"] and not (new["month"] or new["quarter"] or new["year"]): raise HTTPException(400, "Give the plan a price before offering it")
    r.value = v; audit(db, a.handle, "myday.prices", f"parts {sorted(b.parts)} plan {b.plan.model_dump(exclude_none=True) if b.plan else '-'} {b.reason}"[:300]); db.commit()
    return config(db)


@router.get("/admin/myday/recipes")
def admin_recipes(a: M.User = Depends(CONTENT), db: Session = Depends(get_db)): return {"items": _all(db), "diets": DIETS, "goals": GOALS}

@router.put("/admin/myday/recipes/{slug}")
def put_recipe(slug: str, b: RecipeIn, a: M.User = Depends(CONTENT), db: Session = Depends(get_db)):
    if not SLUG.match(slug): raise HTTPException(400, "The short name: small letters, numbers and dashes, 3 to 60 long")
    text = " ".join([b.title, *b.steps, *(i.name for i in b.ingredients)])
    if m := CLAIM.search(text): raise HTTPException(400, f"A recipe may not make a health claim (“{m.group(0)}”). Say what it is and how to cook it")
    if (b.energyLow is None) != (b.energyHigh is None) or (b.energyLow is not None and b.energyLow > b.energyHigh): raise HTTPException(400, "Energy is a range for one serving: give both numbers, low first")
    if b.energyLow is not None and not b.energySource.strip(): raise HTTPException(400, "Say where the energy numbers come from")
    r = kv_lock(db, RECIPE, slug); old = dict(r.value or {})
    r.value = {**b.model_dump(), "slug": slug, "steps": [s.strip() for s in b.steps if s.strip()], "author": old.get("author") or a.handle, "editedBy": a.handle,
               "updatedAt": M.now_ms(), "checkedBy": None, "published": bool(old.get("published"))}       # any edit removes the check: it is hidden until checked again
    audit(db, a.handle, "myday.recipe.save", slug); db.commit()
    return r.value

class CheckIn(BaseModel):
    name: str = Field(min_length=3, max_length=80); role: str = Field(min_length=3, max_length=60)      # the person who read and cooked it, and what they are (nutritionist, cook)

@router.post("/admin/myday/recipes/{slug}/check")
def check_recipe(slug: str, b: CheckIn, a: M.User = Depends(CONTENT), db: Session = Depends(get_db)):
    r = db.get(M.KV, (RECIPE, slug), with_for_update=True)
    if not r: raise HTTPException(404, "Not found")
    if r.value.get("editedBy") == a.handle: raise HTTPException(409, "Somebody other than the person who last changed it must record the check")
    r.value = {**r.value, "checkedBy": {"name": b.name.strip(), "role": b.role.strip(), "by": a.handle, "at": M.now_ms()}}
    audit(db, a.handle, "myday.recipe.check", f"{slug} by {b.name.strip()} ({b.role.strip()})"[:300]); db.commit()
    return r.value

class PublishIn(BaseModel): on: bool

@router.post("/admin/myday/recipes/{slug}/publish")
def publish_recipe(slug: str, b: PublishIn, a: M.User = Depends(CONTENT), db: Session = Depends(get_db)):
    r = db.get(M.KV, (RECIPE, slug), with_for_update=True)
    if not r: raise HTTPException(404, "Not found")
    if b.on and not (r.value.get("checkedBy") or {}).get("name"): raise HTTPException(409, "A named person must check it first")
    r.value = {**r.value, "published": b.on}; audit(db, a.handle, "myday.recipe.publish", f"{slug} {b.on}"); db.commit()
    return r.value

@router.delete("/admin/myday/recipes/{slug}")
def delete_recipe(slug: str, a: M.User = Depends(CONTENT), db: Session = Depends(get_db)):
    r = db.get(M.KV, (RECIPE, slug))
    if not r: raise HTTPException(404, "Not found")
    if r.value.get("published"): raise HTTPException(409, "Take it off first, then delete")
    db.delete(r); audit(db, a.handle, "myday.recipe.delete", slug); db.commit()
    return {"deleted": slug}
