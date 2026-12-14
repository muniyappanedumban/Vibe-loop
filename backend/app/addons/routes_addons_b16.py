"""LoopVib add-ons, batch 16 (Hush) — private-chat add-ons; members only; each switchable in User App Settings (addons.hush.*).

  Recipe Swap Chat     share a recipe card into a chat (from your Recipe Box or typed inline); members save it to their swap shelf.
  Workout Log Pair     two friends in a 1:1 chat log workouts (type + minutes); this week's totals side by side; friendly nudges.
  Packing Kits         reusable personal packing templates; unpack one into a chat as a shared tick-off list.
  Mood Weather         each group member sets today's weather (sunny → stormy); the group sees a forecast and a 7-day strip.
  Question of the Night  in a 1:1 chat a random conversation-starter opens at night; both answer; answers unlock once both are in.
  Lost & Found Board   group members post lost / found items with a place; others say "I've seen it"; the poster resolves.
"""
import secrets
from datetime import datetime, timezone, timedelta
from ..activity import today_date as _today_date  # one India-day helper (DUP-backend-1)
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, Boolean, JSON, ForeignKey, UniqueConstraint, select, func
from sqlalchemy.orm import Session, Mapped, mapped_column
from ..db import get_db
from .. import models as M
from ..models import Base, nid, now_ms
from ..security import current_user, require, audit
from ..routes_addons import on, need, push, who, conv_for, DAY
from ..v2common import are_friends, blocked_between

router = APIRouter()
from ..perms import perm
STAFF = perm("moderation")
UID = lambda: ForeignKey("users.id", ondelete="CASCADE")  # noqa: E731

# =====================================================================
# Models
# =====================================================================
class B16RecipeCard(Base):
    __tablename__ = "b16_recipe_cards"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("rsw"))
    conv_id: Mapped[str] = mapped_column(String(40), index=True); user_id: Mapped[str] = mapped_column(UID(), index=True)
    source_id: Mapped[str] = mapped_column(String(40), default="")  # Recipe Box id when shared from there
    title: Mapped[str] = mapped_column(String(80)); minutes: Mapped[int] = mapped_column(Integer); servings: Mapped[int] = mapped_column(Integer)
    ingredients: Mapped[list] = mapped_column(JSON, default=list); steps: Mapped[list] = mapped_column(JSON, default=list)
    note: Mapped[str] = mapped_column(String(140), default=""); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B16RecipeKeep(Base):
    __tablename__ = "b16_recipe_keeps"
    card_id: Mapped[str] = mapped_column(ForeignKey("b16_recipe_cards.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[str] = mapped_column(UID(), primary_key=True, index=True); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class B16Workout(Base):
    __tablename__ = "b16_workouts"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("wk"))
    conv_id: Mapped[str] = mapped_column(String(40), index=True); user_id: Mapped[str] = mapped_column(UID(), index=True)
    kind: Mapped[str] = mapped_column(String(20)); minutes: Mapped[int] = mapped_column(Integer)
    day: Mapped[str] = mapped_column(String(10), index=True); note: Mapped[str] = mapped_column(String(100), default="")
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B16WorkoutNudge(Base):
    __tablename__ = "b16_workout_nudges"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("wn"))
    conv_id: Mapped[str] = mapped_column(String(40), index=True); from_id: Mapped[str] = mapped_column(UID(), index=True)
    to_id: Mapped[str] = mapped_column(UID(), index=True); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B16PackTemplate(Base):
    __tablename__ = "b16_pack_templates"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("pkt"))
    user_id: Mapped[str] = mapped_column(UID(), index=True); name: Mapped[str] = mapped_column(String(60))
    items: Mapped[list] = mapped_column(JSON, default=list); uses: Mapped[int] = mapped_column(Integer, default=0)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B16PackList(Base):
    __tablename__ = "b16_pack_lists"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("pkl"))
    conv_id: Mapped[str] = mapped_column(String(40), index=True); created_by: Mapped[str] = mapped_column(UID(), index=True)
    template_id: Mapped[str] = mapped_column(String(40), default=""); title: Mapped[str] = mapped_column(String(80))
    items: Mapped[list] = mapped_column(JSON, default=list); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B16Weather(Base):
    __tablename__ = "b16_mood_weather"
    __table_args__ = (UniqueConstraint("conv_id", "user_id", "day", name="uq_b16_weather_day"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("mw"))
    conv_id: Mapped[str] = mapped_column(String(40), index=True); user_id: Mapped[str] = mapped_column(UID(), index=True)
    day: Mapped[str] = mapped_column(String(10), index=True); sky: Mapped[str] = mapped_column(String(10))
    note: Mapped[str] = mapped_column(String(100), default=""); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B16NightQuestion(Base):
    """Staff-written extras for the Question of the Night pool (the built-in pool is always there)."""
    __tablename__ = "b16_night_questions"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("nq"))
    text: Mapped[str] = mapped_column(String(160)); created_by: Mapped[str] = mapped_column(UID(), index=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class B16Night(Base):
    __tablename__ = "b16_nights"
    __table_args__ = (UniqueConstraint("conv_id", "night", name="uq_b16_night_conv"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("nt"))
    conv_id: Mapped[str] = mapped_column(String(40), index=True); night: Mapped[str] = mapped_column(String(10), index=True)
    question: Mapped[str] = mapped_column(String(160)); answers: Mapped[dict] = mapped_column(JSON, default=dict)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B16LostItem(Base):
    __tablename__ = "b16_lost_items"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("lf"))
    conv_id: Mapped[str] = mapped_column(String(40), index=True); user_id: Mapped[str] = mapped_column(UID(), index=True)
    kind: Mapped[str] = mapped_column(String(5)); item: Mapped[str] = mapped_column(String(80))
    details: Mapped[str] = mapped_column(String(280), default=""); place: Mapped[str] = mapped_column(String(80), default="")
    seen_by: Mapped[list] = mapped_column(JSON, default=list); resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    resolution: Mapped[str] = mapped_column(String(140), default=""); resolved_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

# =====================================================================
# Shared helpers
# =====================================================================
def today() -> str: from ..activity import today as _t; return _t()      # one India-day helper for every daily key (DUP-backend-1, F-DAY)
def others(c: M.Conv, me: str): return [m for m in c.members if m != me]
def gone(x, name: str):
    if not x: raise HTTPException(404, f"{name} not found")
    return x
def clean(xs: list[str], cap: int) -> list[str]: return [x.strip()[:cap] for x in xs if x and x.strip()]
def count_since(db: Session, T, *where) -> int: return db.scalar(select(func.count()).select_from(T).where(*where)) or 0

def pair_for(db: Session, cid: str, u: M.User, name: str) -> tuple[M.Conv, str]:
    """A 1:1 chat with someone you're not blocked with — returns (conv, the other member)."""
    c = conv_for(db, cid, u)
    if c.group or len(c.members) != 2: raise HTTPException(400, f"{name} is for one-to-one chats")
    other = others(c, u.id)[0]
    if blocked_between(db, u.id, other): raise HTTPException(403, "You can't use this with this person")
    return c, other

def group_for(db: Session, cid: str, u: M.User, name: str) -> M.Conv:
    c = conv_for(db, cid, u)
    if not c.group: raise HTTPException(400, f"{name} is for group chats")
    return c

def not_restricted(u: M.User):
    from ..routes_trust import assert_not_restricted
    assert_not_restricted(u)

# =====================================================================
# Recipe Swap Chat
# =====================================================================
F_RS = "addons.hush.recipeSwap"
class SwapIn(BaseModel):
    recipeId: str | None = Field(default=None, max_length=40)  # share from Recipe Box …
    title: str | None = Field(default=None, max_length=80)     # … or type it inline
    ingredients: list[str] = Field(default_factory=list, max_length=40); steps: list[str] = Field(default_factory=list, max_length=30)
    minutes: int | None = Field(default=None, ge=1, le=24 * 60); servings: int | None = Field(default=None, ge=1, le=50)
    note: str = Field(default="", max_length=140)

def card_json(db: Session, r: B16RecipeCard, u: M.User) -> dict:
    keeps = count_since(db, B16RecipeKeep, B16RecipeKeep.card_id == r.id)
    return {"id": r.id, "convId": r.conv_id, "title": r.title, "minutes": r.minutes, "servings": r.servings, "ingredients": r.ingredients or [],
            "steps": r.steps or [], "note": r.note, "fromBox": bool(r.source_id), "by": who(db, r.user_id), "mine": r.user_id == u.id,
            "saves": keeps, "saved": db.get(B16RecipeKeep, (r.id, u.id)) is not None, "at": r.at}

@router.get("/addons/b16/convs/{cid}/recipes")
def swap_list(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_RS, "Recipe Swap Chat"); c = conv_for(db, cid, u)
    rows = db.scalars(select(B16RecipeCard).where(B16RecipeCard.conv_id == c.id).order_by(B16RecipeCard.at.desc()).limit(60)).all()
    return [card_json(db, r, u) for r in rows if r.user_id in c.members]

@router.post("/addons/b16/convs/{cid}/recipes")
def swap_share(cid: str, b: SwapIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_RS, "Recipe Swap Chat"); c = conv_for(db, cid, u); not_restricted(u)
    if count_since(db, B16RecipeCard, B16RecipeCard.user_id == u.id, B16RecipeCard.at > now_ms() - DAY) >= (mx := on(db, u, "addons.hush.recipeSwapPerDay")):
        raise HTTPException(429, f"You can share up to {mx} recipes a day")
    if b.recipeId:
        from .routes_addons_b4 import B4Recipe
        src = db.get(B4Recipe, b.recipeId)
        from ..follow_only import personal_hidden
        if not src or personal_hidden(db, u.id, src.user_id): raise HTTPException(404, "Recipe not found")
        card = B16RecipeCard(conv_id=c.id, user_id=u.id, source_id=src.id, title=src.title, minutes=src.minutes, servings=src.servings,
                             ingredients=list(src.ingredients or []), steps=list(src.steps or []), note=b.note.strip())
    else:
        title = (b.title or "").strip(); ing = clean(b.ingredients, 120); st = clean(b.steps, 500)
        if len(title) < 2: raise HTTPException(400, "Give the recipe a name")
        if not ing or not st: raise HTTPException(400, "Add at least one ingredient and one step")
        if not b.minutes or not b.servings: raise HTTPException(400, "Add the cooking time and servings")
        card = B16RecipeCard(conv_id=c.id, user_id=u.id, title=title, minutes=b.minutes, servings=b.servings, ingredients=ing, steps=st, note=b.note.strip())
    db.add(card); db.commit()
    for m in others(c, u.id): push(m, f"{u.name} shared a recipe", card.title, "RecipeSwap", {"convId": c.id})
    return card_json(db, card, u)

@router.post("/addons/b16/recipes/{rid}/save")
def swap_save(rid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_RS, "Recipe Swap Chat"); r = gone(db.get(B16RecipeCard, rid), "Recipe"); conv_for(db, r.conv_id, u)
    if r.user_id == u.id: raise HTTPException(400, "You shared this one")
    if k := db.get(B16RecipeKeep, (r.id, u.id)): db.delete(k)
    else: db.add(B16RecipeKeep(card_id=r.id, user_id=u.id))
    db.commit(); return card_json(db, r, u)

@router.get("/addons/b16/recipes/saved")
def swap_saved(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Your swap shelf — only cards from chats you're still in."""
    need(db, u, F_RS, "Recipe Swap Chat")
    rows = db.scalars(select(B16RecipeCard).join(B16RecipeKeep, B16RecipeKeep.card_id == B16RecipeCard.id)
                      .where(B16RecipeKeep.user_id == u.id).order_by(B16RecipeKeep.at.desc()).limit(100)).all()
    from ..private_chats import shut
    out = []
    for r in rows:
        c = db.get(M.Conv, r.conv_id)
        if c and u.id in c.members and not shut(db, u, c): out.append(card_json(db, r, u))
    return out

@router.delete("/addons/b16/recipes/{rid}")
def swap_delete(rid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_RS, "Recipe Swap Chat"); r = gone(db.get(B16RecipeCard, rid), "Recipe"); conv_for(db, r.conv_id, u)
    if r.user_id != u.id: raise HTTPException(403, "Only the person who shared it can remove it")
    db.delete(r); db.commit(); return {"ok": True}

# =====================================================================
# Workout Log Pair
# =====================================================================
F_WO = "addons.hush.workoutPair"
KINDS = {"run": "Run", "walk": "Walk", "cycle": "Cycle", "swim": "Swim", "gym": "Gym", "yoga": "Yoga", "sport": "Sport", "dance": "Dance", "other": "Other"}
class WorkoutIn(BaseModel):
    kind: str = Field(pattern=r"^(run|walk|cycle|swim|gym|yoga|sport|dance|other)$"); minutes: int = Field(ge=1, le=600)
    note: str = Field(default="", max_length=100)

def pair_ok(db: Session, cid: str, u: M.User) -> tuple[M.Conv, str]:
    c, other = pair_for(db, cid, u, "Workout Log Pair")
    if not are_friends(db, u.id, other): raise HTTPException(403, "Workout Log Pair is for friends — add each other first")
    return c, other

def week_days() -> list[str]:
    d = _today_date(); start = d - timedelta(days=d.weekday())
    return [(start + timedelta(days=i)).isoformat() for i in range(7)]

def pair_board(db: Session, c: M.Conv, u: M.User, other: str) -> dict:
    days = week_days()
    rows = db.scalars(select(B16Workout).where(B16Workout.conv_id == c.id, B16Workout.day.in_(days)).order_by(B16Workout.at.desc())).all()
    def side(uid: str) -> dict:
        mine = [r for r in rows if r.user_id == uid]; by: dict[str, int] = {}
        for r in mine: by[r.kind] = by.get(r.kind, 0) + r.minutes
        return {"user": who(db, uid), "minutes": sum(r.minutes for r in mine), "sessions": len(mine),
                "byKind": [{"kind": k, "label": KINDS[k], "minutes": v} for k, v in sorted(by.items(), key=lambda x: -x[1])],
                "perDay": [sum(r.minutes for r in mine if r.day == d) for d in days]}
    me, them = side(u.id), side(other)
    nudged = count_since(db, B16WorkoutNudge, B16WorkoutNudge.conv_id == c.id, B16WorkoutNudge.from_id == u.id, B16WorkoutNudge.at > now_ms() - DAY)
    return {"week": days, "me": me, "them": them, "leader": "me" if me["minutes"] > them["minutes"] else "them" if them["minutes"] > me["minutes"] else "tie",
            "nudgesLeft": max(0, on(db, u, "addons.hush.workoutNudgesPerDay") - nudged), "kinds": [{"kind": k, "label": v} for k, v in KINDS.items()],
            "log": [{"id": r.id, "kind": r.kind, "label": KINDS.get(r.kind, r.kind), "minutes": r.minutes, "note": r.note, "day": r.day,
                     "user": who(db, r.user_id), "mine": r.user_id == u.id, "at": r.at} for r in rows[:40]]}

@router.get("/addons/b16/convs/{cid}/workouts")
def workout_board(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_WO, "Workout Log Pair"); c, other = pair_ok(db, cid, u); return pair_board(db, c, u, other)

@router.post("/addons/b16/convs/{cid}/workouts")
def workout_log(cid: str, b: WorkoutIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_WO, "Workout Log Pair"); c, other = pair_ok(db, cid, u)
    if count_since(db, B16Workout, B16Workout.user_id == u.id, B16Workout.conv_id == c.id, B16Workout.day == today()) >= (mx := on(db, u, "addons.hush.workoutLogsPerDay")):
        raise HTTPException(429, f"Up to {mx} workouts a day")
    db.add(B16Workout(conv_id=c.id, user_id=u.id, kind=b.kind, minutes=b.minutes, note=b.note.strip(), day=today())); db.commit()
    push(other, f"{u.name} logged a workout", f"{KINDS[b.kind]} · {b.minutes} min", "WorkoutPair", {"convId": c.id})
    return pair_board(db, c, u, other)

@router.delete("/addons/b16/workouts/{wid}")
def workout_delete(wid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_WO, "Workout Log Pair"); w = gone(db.get(B16Workout, wid), "Workout"); c = conv_for(db, w.conv_id, u)
    if w.user_id != u.id: raise HTTPException(403, "You can only remove your own workouts")
    db.delete(w); db.commit(); return {"ok": True, "convId": c.id}

@router.post("/addons/b16/convs/{cid}/workouts/nudge")
def workout_nudge(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_WO, "Workout Log Pair"); c, other = pair_ok(db, cid, u)
    sent = count_since(db, B16WorkoutNudge, B16WorkoutNudge.conv_id == c.id, B16WorkoutNudge.from_id == u.id, B16WorkoutNudge.at > now_ms() - DAY)
    if sent >= (mx := on(db, u, "addons.hush.workoutNudgesPerDay")): raise HTTPException(429, f"Up to {mx} nudges a day")
    db.add(B16WorkoutNudge(conv_id=c.id, from_id=u.id, to_id=other)); db.commit()
    push(other, f"{u.name} nudged you", "Time to move — log a workout together", "WorkoutPair", {"convId": c.id})
    return pair_board(db, c, u, other)

# =====================================================================
# Packing Kits (templates → shared list in a chat)
# =====================================================================
F_PK = "addons.hush.packingKits"
class KitIn(BaseModel): name: str = Field(min_length=1, max_length=60); items: list[str] = Field(min_length=1, max_length=200)
class KitUse(BaseModel): convId: str = Field(min_length=1, max_length=40); title: str = Field(default="", max_length=80)
class PackPatch(BaseModel):
    add: str | None = Field(default=None, max_length=100); toggle: str | None = Field(default=None, max_length=40)
    remove: str | None = Field(default=None, max_length=40)

def kit_items(db: Session, u: M.User, items: list[str]) -> list[str]:
    out = list(dict.fromkeys(clean(items, 100)))
    if not out: raise HTTPException(400, "Add at least one item")
    if len(out) > (mx := on(db, u, "addons.hush.packingItemsMax")): raise HTTPException(400, f"Up to {mx} items")
    return out

def kit_json(t: B16PackTemplate) -> dict: return {"id": t.id, "name": t.name, "items": t.items or [], "uses": t.uses, "at": t.at}
def pack_json(db: Session, p: B16PackList, u: M.User) -> dict:
    items = p.items or []
    return {"id": p.id, "convId": p.conv_id, "title": p.title, "createdBy": who(db, p.created_by), "mine": p.created_by == u.id, "at": p.at,
            "items": [{**i, "byUser": who(db, i["by"]) if i.get("by") else None} for i in items],
            "done": sum(1 for i in items if i.get("done")), "total": len(items)}

@router.get("/addons/b16/packing/templates")
def kit_list(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_PK, "Packing Kits")
    return [kit_json(t) for t in db.scalars(select(B16PackTemplate).where(B16PackTemplate.user_id == u.id).order_by(B16PackTemplate.at.desc()))]

@router.post("/addons/b16/packing/templates")
def kit_create(b: KitIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_PK, "Packing Kits")
    if count_since(db, B16PackTemplate, B16PackTemplate.user_id == u.id) >= (mx := on(db, u, "addons.hush.packingKitsMax")):
        raise HTTPException(429, f"You can keep up to {mx} kits")
    t = B16PackTemplate(user_id=u.id, name=b.name.strip(), items=kit_items(db, u, b.items)); db.add(t); db.commit(); return kit_json(t)

@router.put("/addons/b16/packing/templates/{tid}")
def kit_update(tid: str, b: KitIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_PK, "Packing Kits"); t = db.get(B16PackTemplate, tid)
    if not t or t.user_id != u.id: raise HTTPException(404, "Kit not found")
    t.name = b.name.strip(); t.items = kit_items(db, u, b.items); db.commit(); return kit_json(t)

@router.delete("/addons/b16/packing/templates/{tid}")
def kit_delete(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_PK, "Packing Kits"); t = db.get(B16PackTemplate, tid)
    if not t or t.user_id != u.id: raise HTTPException(404, "Kit not found")
    db.delete(t); db.commit(); return {"ok": True}

@router.post("/addons/b16/packing/templates/{tid}/use")
def kit_use(tid: str, b: KitUse, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_PK, "Packing Kits"); t = db.get(B16PackTemplate, tid)
    if not t or t.user_id != u.id: raise HTTPException(404, "Kit not found")
    c = conv_for(db, b.convId, u, posts=True)
    p = B16PackList(conv_id=c.id, created_by=u.id, template_id=t.id, title=b.title.strip() or t.name,
                    items=[{"id": nid("pi"), "text": x, "done": False, "by": None, "at": None} for x in (t.items or [])])
    t.uses += 1; db.add(p); db.commit()
    for m in others(c, u.id): push(m, f"Packing list: {p.title}", f"{u.name} shared a packing list — tick off what you've got", "PackingKits", {"convId": c.id})
    return pack_json(db, p, u)

@router.get("/addons/b16/convs/{cid}/packing")
def pack_lists(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_PK, "Packing Kits"); c = conv_for(db, cid, u)
    return [pack_json(db, p, u) for p in db.scalars(select(B16PackList).where(B16PackList.conv_id == c.id).order_by(B16PackList.at.desc()).limit(30))]

@router.patch("/addons/b16/packing/{pid}")
def pack_update(pid: str, b: PackPatch, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_PK, "Packing Kits"); p = gone(db.get(B16PackList, pid), "Packing list"); conv_for(db, p.conv_id, u, posts=b.add is not None)
    items = [dict(i) for i in (p.items or [])]
    if b.add is not None:
        if not b.add.strip(): raise HTTPException(400, "Item can't be empty")
        if len(items) >= on(db, u, "addons.hush.packingItemsMax"): raise HTTPException(400, "This list is full")
        items.append({"id": nid("pi"), "text": b.add.strip(), "done": False, "by": None, "at": None})
    if b.toggle:
        it = gone(next((i for i in items if i["id"] == b.toggle), None), "Item")
        it["done"] = not it["done"]; it["by"] = u.id if it["done"] else None; it["at"] = now_ms() if it["done"] else None
    if b.remove:
        if not any(i["id"] == b.remove for i in items): raise HTTPException(404, "Item not found")
        items = [i for i in items if i["id"] != b.remove]
    p.items = items; db.commit(); return pack_json(db, p, u)

@router.delete("/addons/b16/packing/{pid}")
def pack_delete(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_PK, "Packing Kits"); p = gone(db.get(B16PackList, pid), "Packing list"); conv_for(db, p.conv_id, u)
    if p.created_by != u.id: raise HTTPException(403, "Only the person who shared the list can delete it")
    db.delete(p); db.commit(); return {"ok": True}

# =====================================================================
# Mood Weather
# =====================================================================
F_MW = "addons.hush.moodWeather"
SKIES = ["sunny", "partly", "cloudy", "rainy", "stormy"]  # index 0 = brightest
SKY_LABEL = {"sunny": "Sunny", "partly": "Partly cloudy", "cloudy": "Cloudy", "rainy": "Rainy", "stormy": "Stormy"}
class WeatherIn(BaseModel): sky: str = Field(pattern=r"^(sunny|partly|cloudy|rainy|stormy)$"); note: str = Field(default="", max_length=100)

def forecast(vals: list[str]) -> str | None:
    if not vals: return None
    return SKIES[round(sum(SKIES.index(v) for v in vals) / len(vals))]

def weather_board(db: Session, c: M.Conv, u: M.User) -> dict:
    days = [(_today_date() - timedelta(days=i)).isoformat() for i in range(6, -1, -1)]
    rows = [r for r in db.scalars(select(B16Weather).where(B16Weather.conv_id == c.id, B16Weather.day.in_(days))).all() if r.user_id in c.members]
    now = [r for r in rows if r.day == today()]; by = {r.user_id: r for r in now}
    fc = forecast([r.sky for r in now])
    return {"day": today(), "skies": [{"sky": s, "label": SKY_LABEL[s]} for s in SKIES], "forecast": fc, "forecastLabel": SKY_LABEL.get(fc) if fc else None,
            "counts": {s: sum(1 for r in now if r.sky == s) for s in SKIES}, "reported": len(now), "members": len(c.members),
            "mine": {"sky": by[u.id].sky, "note": by[u.id].note} if u.id in by else None,
            "people": [{"user": who(db, m), "id": by[m].id if m in by and m != u.id else None, "sky": by[m].sky if m in by else None, "note": by[m].note if m in by else ""} for m in c.members],
            "week": [{"day": d, "forecast": forecast([r.sky for r in rows if r.day == d]), "reports": sum(1 for r in rows if r.day == d)} for d in days]}

@router.get("/addons/b16/convs/{cid}/weather")
def weather_get(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_MW, "Mood Weather"); return weather_board(db, group_for(db, cid, u, "Mood Weather"), u)

@router.put("/addons/b16/convs/{cid}/weather")
def weather_set(cid: str, b: WeatherIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_MW, "Mood Weather"); c = group_for(db, cid, u, "Mood Weather"); d = today()
    r = db.scalar(select(B16Weather).where(B16Weather.conv_id == c.id, B16Weather.user_id == u.id, B16Weather.day == d))
    if r: r.sky, r.note, r.at = b.sky, b.note.strip(), now_ms()
    else: db.add(B16Weather(conv_id=c.id, user_id=u.id, day=d, sky=b.sky, note=b.note.strip()))
    db.commit()
    if b.sky == "stormy":  # a storm is a gentle cue for the group to check in
        for m in others(c, u.id): push(m, "Mood Weather", f"{u.name} shared how today feels. Maybe say hi", "MoodWeather", {"convId": c.id})
    return weather_board(db, c, u)

@router.delete("/addons/b16/convs/{cid}/weather")
def weather_clear(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_MW, "Mood Weather"); c = group_for(db, cid, u, "Mood Weather")
    if r := db.scalar(select(B16Weather).where(B16Weather.conv_id == c.id, B16Weather.user_id == u.id, B16Weather.day == today())): db.delete(r)
    db.commit(); return weather_board(db, c, u)

# =====================================================================
# Question of the Night
# =====================================================================
F_QN = "addons.hush.nightQuestion"
NIGHT_POOL = [
    "What's a memory from this year you'd replay if you could?", "Which smell instantly takes you back somewhere?",
    "What's something you changed your mind about recently?", "If tomorrow were a free day, how would it go hour by hour?",
    "What's a small thing someone did that you still think about?", "Which song would play in the movie of this week?",
    "What's something you're quietly proud of?", "What would 10-year-old you think of you now?",
    "What's a place you want us to go to together?", "Which habit do you want to start — and what's stopping you?",
    "What's the best conversation you had this month?", "What are you looking forward to this week?",
    "What's a fear you've outgrown?", "If you could master one skill overnight, what would it be?",
    "Which food would you eat for the rest of your life?", "What's a compliment you wish you heard more?",
    "What did you need to hear today?", "What's the kindest thing a stranger has done for you?",
    "What's one thing on your mind right now?", "If we swapped lives for a day, what would surprise me most?",
    "What's a rule you live by?", "Which friend shaped you the most, and how?",
    "What's something you wish more people asked you about?", "What's your idea of a perfect slow morning?",
]
NIGHT_END = 5  # the night runs until 05:00 local
class NightIn(BaseModel): text: str = Field(min_length=1, max_length=500); tz: int = Field(ge=-720, le=840)

def night_of(db: Session, u: M.User, tz: int) -> tuple[str | None, int]:
    """(night key or None if it's daytime, local hour). The key is the evening's date in the asker's local time."""
    local = datetime.now(timezone.utc) + timedelta(minutes=tz); start = on(db, u, "addons.hush.nightQuestionFromHour")
    if local.hour < NIGHT_END: return (local.date() - timedelta(days=1)).isoformat(), local.hour
    if local.hour >= start: return local.date().isoformat(), local.hour
    return None, local.hour

def pick_question(db: Session, cid: str) -> str:
    pool = NIGHT_POOL + [q.text for q in db.scalars(select(B16NightQuestion))]
    recent = set(db.scalars(select(B16Night.question).where(B16Night.conv_id == cid).order_by(B16Night.at.desc()).limit(len(pool) // 2)))
    fresh = [q for q in pool if q not in recent] or pool
    return secrets.choice(fresh)

def night_json(db: Session, n: B16Night, u: M.User, other: str) -> dict:
    a = n.answers or {}; both = u.id in a and other in a
    return {"id": n.id, "night": n.night, "question": n.question, "answered": u.id in a, "theyAnswered": other in a, "revealed": both,
            "mine": a.get(u.id), "theirs": a.get(other) if both else None, "them": who(db, other), "at": n.at}

@router.get("/addons/b16/convs/{cid}/night")
def night_get(cid: str, tz: int = Query(0, ge=-720, le=840), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_QN, "Question of the Night"); c, other = pair_for(db, cid, u, "Question of the Night")
    key, hour = night_of(db, u, tz)
    cur = None
    if key:
        cur = db.scalar(select(B16Night).where(B16Night.conv_id == c.id, B16Night.night == key))
        if not cur:
            cur = B16Night(conv_id=c.id, night=key, question=pick_question(db, c.id), answers={}); db.add(cur)
            try: db.commit()
            except Exception:  # the other member opened it at the same instant
                db.rollback(); cur = db.scalar(select(B16Night).where(B16Night.conv_id == c.id, B16Night.night == key))
    past = db.scalars(select(B16Night).where(B16Night.conv_id == c.id, B16Night.night != (key or "")).order_by(B16Night.night.desc()).limit(14)).all()
    return {"open": bool(key), "opensAt": on(db, u, "addons.hush.nightQuestionFromHour"), "closesAt": NIGHT_END, "localHour": hour,
            "tonight": night_json(db, cur, u, other) if cur else None,
            "past": [night_json(db, n, u, other) for n in past if u.id in (n.answers or {}) and other in (n.answers or {})]}

@router.post("/addons/b16/convs/{cid}/night")
def night_answer(cid: str, b: NightIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_QN, "Question of the Night"); c, other = pair_for(db, cid, u, "Question of the Night")
    key, _ = night_of(db, u, b.tz)
    if not key: raise HTTPException(409, "Tonight's question opens in the evening")
    n = db.scalar(select(B16Night).where(B16Night.conv_id == c.id, B16Night.night == key))
    if not n: raise HTTPException(409, "Open tonight's question first")
    a = dict(n.answers or {})
    if u.id in a and other in a: raise HTTPException(409, "Answers are already revealed")
    first = u.id not in a; a[u.id] = b.text.strip(); n.answers = a; db.commit()
    if first:
        if other in a: push(other, "Answers unlocked", f"{u.name} answered tonight's question — see what you both said", "NightQuestion", {"convId": c.id})
        else: push(other, "Question of the Night", f"{u.name} answered — answer too to unlock both", "NightQuestion", {"convId": c.id})
    return night_json(db, n, u, other)

class NightQIn(BaseModel): text: str = Field(min_length=8, max_length=160)

@router.get("/admin/addons/b16/night-questions")
def admin_nq_list(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return {"builtIn": NIGHT_POOL, "custom": [{"id": q.id, "text": q.text, "by": q.created_by, "at": q.at} for q in db.scalars(select(B16NightQuestion).order_by(B16NightQuestion.at.desc()))]}

@router.post("/admin/addons/b16/night-questions")
def admin_nq_add(b: NightQIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    t = b.text.strip()
    if t in NIGHT_POOL or db.scalar(select(B16NightQuestion).where(B16NightQuestion.text == t)): raise HTTPException(409, "That question is already in the pool")
    q = B16NightQuestion(text=t, created_by=a.id); db.add(q); audit(db, a.handle, "addons.b16_night_q_add", t[:80]); db.commit()
    return {"id": q.id, "text": q.text, "at": q.at}

@router.delete("/admin/addons/b16/night-questions/{qid}")
def admin_nq_remove(qid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    q = gone(db.get(B16NightQuestion, qid), "Question"); db.delete(q); audit(db, a.handle, "addons.b16_night_q_remove", qid); db.commit(); return {"ok": True}

# =====================================================================
# Lost & Found Board
# =====================================================================
F_LF = "addons.hush.lostFound"
class LostIn(BaseModel):
    kind: str = Field(pattern=r"^(lost|found)$"); item: str = Field(min_length=2, max_length=80)
    details: str = Field(default="", max_length=280); place: str = Field(default="", max_length=80)
class Resolve(BaseModel): note: str = Field(default="", max_length=140)

def lost_json(db: Session, x: B16LostItem, u: M.User) -> dict:
    return {"id": x.id, "kind": x.kind, "item": x.item, "details": x.details, "place": x.place, "by": who(db, x.user_id), "mine": x.user_id == u.id,
            "seen": [who(db, s) for s in (x.seen_by or [])], "iSaw": u.id in (x.seen_by or []), "resolved": x.resolved, "resolution": x.resolution,
            "resolvedAt": x.resolved_at, "at": x.at}

@router.get("/addons/b16/convs/{cid}/lost")
def lost_list(cid: str, status: str = Query("open", pattern=r"^(open|resolved|all)$"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_LF, "Lost & Found Board"); c = group_for(db, cid, u, "Lost & Found Board")
    s = select(B16LostItem).where(B16LostItem.conv_id == c.id)
    if status != "all": s = s.where(B16LostItem.resolved == (status == "resolved"))
    return [lost_json(db, x, u) for x in db.scalars(s.order_by(B16LostItem.at.desc()).limit(100)) if x.user_id in c.members]

@router.post("/addons/b16/convs/{cid}/lost")
def lost_post(cid: str, b: LostIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_LF, "Lost & Found Board"); c = group_for(db, cid, u, "Lost & Found Board"); not_restricted(u)
    if count_since(db, B16LostItem, B16LostItem.conv_id == c.id, B16LostItem.user_id == u.id, B16LostItem.resolved == False) >= (mx := on(db, u, "addons.hush.lostFoundOpenMax")):  # noqa: E712
        raise HTTPException(429, f"You have {mx} open posts here — resolve some first")
    x = B16LostItem(conv_id=c.id, user_id=u.id, kind=b.kind, item=b.item.strip(), details=b.details.strip(), place=b.place.strip(), seen_by=[])
    db.add(x); db.commit()
    for m in others(c, u.id): push(m, f"{'Lost' if b.kind == 'lost' else 'Found'}: {x.item}", f"{u.name} posted on the Lost & Found board" + (f" · {x.place}" if x.place else ""), "LostFoundBoard", {"convId": c.id})
    return lost_json(db, x, u)

@router.post("/addons/b16/lost/{lid}/seen")
def lost_seen(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_LF, "Lost & Found Board"); x = gone(db.get(B16LostItem, lid), "Post"); c = conv_for(db, x.conv_id, u)
    if x.user_id == u.id: raise HTTPException(400, "This is your own post")
    if x.resolved: raise HTTPException(409, "Already resolved")
    seen = list(x.seen_by or [])
    if u.id in seen: seen.remove(u.id)
    else:
        seen.append(u.id)
        push(x.user_id, f"About your {x.item}", f"{u.name} says they've {'seen it' if x.kind == 'lost' else 'lost it — it may be theirs'}", "LostFoundBoard", {"convId": c.id})
    x.seen_by = seen; db.commit(); return lost_json(db, x, u)

@router.post("/addons/b16/lost/{lid}/resolve")
def lost_resolve(lid: str, b: Resolve, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_LF, "Lost & Found Board"); x = gone(db.get(B16LostItem, lid), "Post"); c = conv_for(db, x.conv_id, u)
    if x.user_id != u.id: raise HTTPException(403, "Only the person who posted can resolve it")
    if x.resolved: raise HTTPException(409, "Already resolved")
    x.resolved, x.resolution, x.resolved_at = True, b.note.strip(), now_ms(); db.commit()
    for s in (x.seen_by or []):
        if s in c.members: push(s, f"Resolved: {x.item}", "Thanks for helping out", "LostFoundBoard", {"convId": c.id})
    return lost_json(db, x, u)

@router.delete("/addons/b16/lost/{lid}")
def lost_delete(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_LF, "Lost & Found Board"); x = gone(db.get(B16LostItem, lid), "Post"); conv_for(db, x.conv_id, u)
    if x.user_id != u.id: raise HTTPException(403, "Only the person who posted can delete it")
    db.delete(x); db.commit(); return {"ok": True}

# =====================================================================
# Admin
# =====================================================================
ITEMS = [("Recipe Swap Chat", "recipeSwap", B16RecipeCard), ("Workout Log Pair", "workoutPair", B16Workout), ("Packing Kits", "packingKits", B16PackList),
         ("Mood Weather", "moodWeather", B16Weather), ("Question of the Night", "nightQuestion", B16Night), ("Lost & Found Board", "lostFound", B16LostItem)]

@router.get("/admin/addons/b16")
def admin_b16(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    since = now_ms() - 7 * DAY
    return {"title": "Hush · Everyday together", "module": "hush",
            "items": [{"name": n, "flag": f"addons.hush.{k}", "on": bool(on(db, None, f"addons.hush.{k}")),
                       "week": count_since(db, T, T.at > since)} for n, k, T in ITEMS]}

@router.delete("/admin/addons/b16/lost/{lid}")
def admin_lost_remove(lid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Moderation: take down a reported Lost & Found post (content isn't listed to staff — they act on a reported id)."""
    x = gone(db.get(B16LostItem, lid), "Post"); db.delete(x); audit(db, a.handle, "addons.b16_lost_remove", lid); db.commit(); return {"ok": True}

@router.delete("/admin/addons/b16/recipes/{rid}")
def admin_recipe_remove(rid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    x = gone(db.get(B16RecipeCard, rid), "Recipe"); db.delete(x); audit(db, a.handle, "addons.b16_recipe_remove", rid); db.commit(); return {"ok": True}
