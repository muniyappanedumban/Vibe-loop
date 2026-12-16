"""Three parts with the owner's own apps (16 Dec, the page about them). All OFF, each with its own switch under ownApps, and all of them extend what is there:
  ownFoodVideo   a dish on a video or a post (Post.canvas["dish"], next to the product tags). The button opens that dish in the food app
     GET /posts/{pid}/dish -> {dish or null}     PUT /posts/{pid}/dish {app, title, price?, url}   the maker of the post; url must be the app's own address     DELETE the same
  ownEventPlan   food choices with votes, rides home, and who paid, on a plan of a chat (Plan Board, addons b6). Who is coming stays the plan's own answer
     GET /own-plans/{pid}     PUT /own-plans/{pid} {rides?, each?}     POST /own-plans/{pid}/food {title, place?, price?}     DELETE /own-plans/{pid}/food/{fid}     PUT /own-plans/{pid}/me {food?, paid?}
  ownTrip        a stop of a trip can be a ride or food (way, addons b7); its button opens that app
Nothing is ordered or paid here: people write the prices themselves, the app takes the order and the money. No address comes from a person's text: a dish's address is looked at again each time it is shown.
Kept: KV ownplan "<plan>" {rides, each, food}; KV ownplanme "<plan>:<person>" {by, food, paid}: goes with the person, and is in their download."""
import secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import String, cast, select
from sqlalchemy.orm import Session
from . import models as M, own_apps as OA
from .addons.routes_addons_b6 import F_PL, B6Plan
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .leaving import gone_for
from .ratelimit import write_limit
from .routes_addons import conv_for, need as addon, who
from .routes_meetings import check_words
from .security import audit, current_user

router = APIRouter(tags=["own apps"]); DISH, EVENT, TRIP = "ownFoodVideo", "ownEventPlan", "ownTrip"; PLAN, MINE = "ownplan", "ownplanme"; FOODS = 8
for k in (DISH, EVENT, TRIP): BASE["features"].setdefault(k, False); META.setdefault(k, ("core", "vibeloop7", "normal", ["ownApps"]))
WAY = {r["plug"]: r["id"] for r in OA.ROWS if r.get("plug")}      # what a person needs -> the app that does it


def on(db: Session, u: M.User, part: str) -> bool:
    from .realtime import feature
    return OA.on(db, u) and feature(db, u, part) is True
def need(db: Session, u: M.User, part: str) -> None:
    if not on(db, u, part): raise HTTPException(404, "Not available")


# ---------------------------------------------------------------- a dish on a video or a post
class DishIn(BaseModel):
    app: Literal[WAY["food"]] = WAY["food"]; title: str = Field(min_length=2, max_length=80); price: int | None = Field(None, ge=100, le=10_000_000); url: str = Field(max_length=400)

def _seen(db: Session, u: M.User, p: M.Post) -> dict | None:
    """The dish as it may be shown to this person now: the app is on here, and the address is still its own."""
    d = (p.canvas or {}).get("dish")
    if not isinstance(d, dict) or not on(db, u, DISH): return None
    try: v = DishIn(**{k: d.get(k) for k in ("app", "title", "price", "url")}); check_words(v.title); a = OA.row_of(db, v.app)
    except (HTTPException, ValueError, TypeError): return None      # canvas is the post's own JSON: nothing in it is believed
    if not OA.ours(a, v.url) or not OA.F._shown_here(a, u) or not OA.may(db, v.app, "opens", u): return None
    return {**v.model_dump(), "appName": a["name"]}

@router.get("/posts/{pid}/dish")
def dish(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_feed import viewable_post
    return {"dish": _seen(db, u, viewable_post(db, pid, u))}

def _my_post(db: Session, pid: str, u: M.User) -> M.Post:
    p = db.get(M.Post, pid, with_for_update=True)
    if not p or p.author_id != u.id: raise HTTPException(404, "Not found")
    return p

@router.put("/posts/{pid}/dish")
def set_dish(pid: str, b: DishIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    need(db, u, DISH); p = _my_post(db, pid, u); a = OA.row_of(db, b.app)
    if not OA.ours(a, b.url): raise HTTPException(400, f"Paste the dish's link from {a['name']}")
    check_words(b.title)      # a public post: no abuse, links or phone numbers in the name of a dish
    p.canvas = {**(p.canvas or {}), "dish": {**b.model_dump(), "title": b.title.strip()}}; audit(db, u.handle, "post.dish", f"{pid} {b.app}"); db.commit(); return {"dish": _seen(db, u, p)}

@router.delete("/posts/{pid}/dish")
def no_dish(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always allowed, also when the part is off."""
    p = _my_post(db, pid, u); c = {k: v for k, v in (p.canvas or {}).items() if k != "dish"}; p.canvas = c or None; db.commit(); return {"dish": None}


# ---------------------------------------------------------------- an event: food, rides home, who paid
def _plan(db: Session, u: M.User, pid: str) -> B6Plan:
    need(db, u, EVENT); addon(db, u, F_PL, "Plan Board"); p = db.get(B6Plan, pid)
    if not p: raise HTTPException(404, "Plan not found")
    conv_for(db, p.conv_id, u); return p

def _name(db: Session, u: M.User, uid: str | None) -> dict | None:
    """Who it is, unless that person is leaving, stopped or erased: then the answer counts and the name stays away."""
    return None if not uid or gone_for(u, db.get(M.User, uid)) else who(db, uid)

def view(db: Session, u: M.User, p: B6Plan) -> dict:
    c = db.get(M.Conv, p.conv_id); here = set(c.members or []) if c else set(); r = db.get(M.KV, (PLAN, p.id)); v = r.value if r else {}
    mine = {k: x for x in (k.value for k in db.scalars(select(M.KV).where(M.KV.ns == MINE, M.KV.key.startswith(f"{p.id}:", autoescape=True)))) if (k := x.get("by")) in here}      # who left the chat doesn't count
    yes = [k for k, a in (p.rsvps or {}).items() if a == "yes" and k in here]; no = [k for k, a in (p.rsvps or {}).items() if a == "no"]; me = mine.get(u.id) or {}
    food = [{**f, "by": _name(db, u, f["by"]) if f.get("by") in here else None, "mine": f.get("by") == u.id or p.created_by == u.id, "votes": sum(m.get("food") == f["id"] for m in mine.values())} for f in v.get("food") or []]
    return {"id": p.id, "title": p.title, "place": p.place, "startsAt": p.starts_at, "mine": p.created_by == u.id, "me": (p.rsvps or {}).get(u.id), "coming": [x for k in yes if (x := _name(db, u, k))], "waiting": len(here - set(yes) - set(no)),
            "rides": bool(v.get("rides")), "each": v.get("each"), "food": sorted(food, key=lambda f: -f["votes"]), "myFood": me.get("food"), "iPaid": bool(me.get("paid")), "paid": sum(bool((mine.get(k) or {}).get("paid")) for k in yes)}

@router.get("/own-plans/{pid}")
def event(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return view(db, u, _plan(db, u, pid))

class EventIn(BaseModel): rides: bool | None = None; each: int | None = Field(None, ge=0, le=10_000_000)

@router.put("/own-plans/{pid}")
def set_event(pid: str, b: EventIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    p = _plan(db, u, pid)
    if p.created_by != u.id: raise HTTPException(403, "Only the person who made the plan can change this")
    r = kv_lock(db, PLAN, p.id, {}); v = dict(r.value or {})
    if b.rides is not None: v["rides"] = b.rides
    if "each" in b.model_fields_set: v["each"] = b.each or None
    r.value = v; db.commit(); return view(db, u, p)

class FoodIn(BaseModel): title: str = Field(min_length=2, max_length=80); place: str = Field("", max_length=80); price: int | None = Field(None, ge=100, le=10_000_000)

@router.post("/own-plans/{pid}/food")
def add_food(pid: str, b: FoodIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    p = _plan(db, u, pid); r = kv_lock(db, PLAN, p.id, {}); l = list((r.value or {}).get("food") or [])      # noqa: E741
    if len(l) >= FOODS: raise HTTPException(409, f"Up to {FOODS} choices. Take one away first")
    if not b.title.strip(): raise HTTPException(400, "Write what to eat")
    r.value = {**(r.value or {}), "food": [*l, {"id": "f" + secrets.token_hex(5), "title": b.title.strip(), "place": b.place.strip(), "price": b.price, "by": u.id}]}; db.commit(); return view(db, u, p)

@router.delete("/own-plans/{pid}/food/{fid}")
def drop_food(pid: str, fid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = _plan(db, u, pid); r = kv_lock(db, PLAN, p.id, {}); l = list((r.value or {}).get("food") or []); f = next((x for x in l if x["id"] == fid), None)      # noqa: E741
    if not f or u.id not in (f.get("by"), p.created_by): raise HTTPException(404, "Not found")
    r.value = {**r.value, "food": [x for x in l if x["id"] != fid]}; db.commit(); return view(db, u, p)

class MeIn(BaseModel): food: str | None = Field(None, max_length=20); paid: bool | None = None

@router.put("/own-plans/{pid}/me")
def my_choice(pid: str, b: MeIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    """One vote each; "I paid" is only what the person says: no money moves here."""
    p = _plan(db, u, pid); sent = b.model_fields_set; have = db.get(M.KV, (PLAN, p.id)); ids = {f["id"] for f in ((have.value if have else {}) or {}).get("food") or []}
    if b.food is not None and b.food not in ids: raise HTTPException(404, "This choice is gone")
    r = kv_lock(db, MINE, f"{p.id}:{u.id}", {"by": u.id}); v = dict(r.value)
    if "food" in sent: v["food"] = b.food
    if b.paid is not None: v["paid"] = b.paid
    r.value = v; db.commit(); return view(db, u, p)

def forget(db: Session, pid: str) -> None:
    """With the plan itself."""
    for r in db.scalars(select(M.KV).where(((M.KV.ns == PLAN) & (M.KV.key == pid)) | ((M.KV.ns == MINE) & M.KV.key.startswith(f"{pid}:", autoescape=True)))): db.delete(r)
def forget_person(db: Session, uid: str) -> None:
    """Choices a leaving person wrote stay for the others, without the person."""
    for r in db.scalars(select(M.KV).where(M.KV.ns == PLAN, cast(M.KV.value, String).contains(uid))):
        if any(f.get("by") == uid for f in (r.value or {}).get("food") or []): r.value = {**r.value, "food": [{**f, "by": None} if f.get("by") == uid else f for f in r.value["food"]]}
