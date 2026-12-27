"""RAJI Skills, Skill maker, Crew and LoopVib research (owner 21 Dec: "do this all ... no paid model and completely LoopVib based ... complete admin control").
Extends rji_tools (shared engine, free model only) and rji_auto (storage). Four switches, all OFF, each needs the master features.rji:
  rajiSkills        a library of ready skills built from LoopVib's own parts (shop kinds x towns x actions), plus the person's own skills
  rajiSkillMaker    "every Monday find bakeries in Salem and remind me" -> a skill RAJI writes from the sentence; the person saves it
  rajiCrew          several RAJI helpers (Research, Sales, Writer, Planner) in one group thread work on one goal, each posting its part
  rajiLoopResearch  research over LoopVib only: open stores and live shop items, by kind and town. No web, no outside service
Nothing here sends, posts, pays or books: every result is a draft or a list; sending stays with the approval inbox (rji_auto) and the person's tap.
Admin: GET/PUT /admin/raji/skills hides a ready skill or adds one for everybody; the per-person limit is admin-set ("limit" in the admin doc, default 50)."""
import re
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session
from . import models as M
from . import models_shop as S
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .security import audit, current_user

for _k, _risk in (("rajiSkills", "low"), ("rajiSkillMaker", "low"), ("rajiCrew", "medium"), ("rajiLoopResearch", "low")):
    BASE["features"].setdefault(_k, False); META[_k] = ("core", "vibeloop-rji", _risk, ["rji", "rajiSkills"] if _k == "rajiSkillMaker" else ["rji"])
router = APIRouter(tags=["raji-crew"])
NS = "rji"
ACTIONS = {"research": "Find on LoopVib", "shop": "Find items in the Shop", "draft": "Write a draft", "remind": "Make a reminder", "plan": "Plan the steps"}
HELPERS = (("research", "Research helper"), ("sales", "Sales helper"), ("writer", "Writing helper"), ("planner", "Planner"))
BASE_SKILLS = (("find", "Find the best {kind} in {town}", [("research", "{kind} in {town}")]),
               ("compare", "Compare {kind} shops in {town}", [("research", "{kind} in {town}"), ("plan", "compare prices, timings and ratings")]),
               ("buy", "Find {kind} items near {town}", [("shop", "{kind} in {town}")]),
               ("ask", "Write an enquiry to {kind} shops in {town}", [("research", "{kind} in {town}"), ("draft", "a short polite enquiry")]),
               ("weekly", "Every week, new {kind} in {town}", [("research", "{kind} in {town}"), ("remind", "every Monday 9am")]))


def _on(db: Session, u: M.User, flag: str) -> None:
    from .realtime import feature
    from .rji_ai import on_for
    if not on_for(db, u) or feature(db, u, flag) is not True: raise HTTPException(404, "Not available")
    from .rji_ai import gate
    gate(db, u, "chat", count=False, switches=False)        # as rji_tools: the person's plan and their own RAJI switch still apply

def _doc(db: Session, key: str) -> dict:
    r = db.get(M.KV, (NS, key)); return dict((r.value if r else None) or {})

def _write(db: Session, u: M.User, ask: str, text: str) -> str | None:
    """The free shared engine only (rji_models). None when no model is on: callers then say so and guess nothing."""
    from . import rji_models
    from .rji_plans import tier_of
    out = rji_models.generate(db, u, tier_of(db, u), [{"from": "system", "text": ask + " Use ONLY the facts given. Add no facts. Same language as the person."},
                                                       {"from": "user", "text": text[:4000]}], prefer="server")
    return out["text"].strip()[:2000] if out else None

# ---------------------------------------------------------------- research over LoopVib only
def _split(q: str) -> tuple[str, str]:
    q = " ".join((q or "")[:300].split()); low = q.lower()      # no backtracking regex (CodeQL polynomial-redos): the first " in / near / at "
    at = min([i for i in (low.find(f" {w} ") for w in ("in", "near", "at")) if i > 0] or [-1])
    if at < 0: return q, ""
    rest = q[at + 1:].split(" ", 1)
    return (q[:at], rest[1]) if len(rest) > 1 and rest[1] else (q, "")

def _shown(db: Session, me: M.User | None, owner_ids) -> set:
    """Owners who may be shown: not missing, suspended, erased or leaving (leaving.gone_for, the one question before somebody is shown)."""
    from .leaving import gone_for
    ids = set(owner_ids)
    return {x.id for x in db.query(M.User).filter(M.User.id.in_(ids)).all() if not gone_for(me, x)} if ids else set()

def loop_research(db: Session, q: str, limit: int = 5, me: M.User | None = None) -> dict:
    kind, town = _split(q); k = f"%{kind.lower()[:40]}%"
    sq = db.query(S.ShopStore).filter(S.ShopStore.state == "open", or_(S.ShopStore.kind.ilike(k), S.ShopStore.name.ilike(k), S.ShopStore.about.ilike(k)))
    if town: t = f"%{town[:60]}%"; sq = sq.filter(or_(S.ShopStore.town.ilike(t), S.ShopStore.district.ilike(t), S.ShopStore.pin == town.strip()))
    stores = sq.order_by(S.ShopStore.at.desc()).limit(200).all(); ok = _shown(db, me, [s.owner_id for s in stores]); stores = [s for s in stores if s.owner_id in ok]
    stars: dict[str, tuple[int, int, int]] = {}
    if stores:
        for it in db.query(S.ShopItem).filter(S.ShopItem.store_id.in_([s.id for s in stores]), S.ShopItem.state == "live").all():
            a, b, c = stars.get(it.store_id, (0, 0, 0)); stars[it.store_id] = (a + it.stars_sum, b + it.stars_n, c + it.sold)
    def score(s): a, b, c = stars.get(s.id, (0, 0, 0)); return ((a / b) if b else 0, c)
    top = sorted(stores, key=score, reverse=True)[:max(1, min(limit, 20))]
    rows = [{"storeId": s.id, "name": s.name, "kind": s.kind, "town": s.town or s.district, "stars": round(score(s)[0], 1) or None, "sold": score(s)[1]} for s in top]
    return {"query": q, "kind": kind, "town": town, "found": len(stores), "items": rows, "source": "LoopVib stores that are open", "rankedBy": "stars, then items sold"}

def shop_find(db: Session, q: str, limit: int = 5, me: M.User | None = None) -> list:
    kind, town = _split(q); qq = db.query(S.ShopItem, S.ShopStore).join(S.ShopStore, S.ShopStore.id == S.ShopItem.store_id).filter(S.ShopItem.state == "live", S.ShopStore.state == "open", S.ShopItem.find.ilike(f"%{kind.lower()[:40]}%"))
    if town: qq = qq.filter(or_(S.ShopStore.town.ilike(f"%{town[:60]}%"), S.ShopStore.district.ilike(f"%{town[:60]}%")))
    got = qq.order_by(S.ShopItem.sold.desc()).limit(limit * 4).all(); ok = _shown(db, me, [s.owner_id for _, s in got])
    return [{"productId": i.product_id, "store": s.name, "brand": i.brand, "sold": i.sold} for i, s in got if s.owner_id in ok][:limit]

def _gate(flag: str):
    def dep(u: M.User = Depends(current_user), db: Session = Depends(get_db)) -> None: _on(db, u, flag)   # the switch is asked before the body is judged
    return Depends(dep)


@router.get("/raji/research", dependencies=[_gate("rajiLoopResearch")])
def research(q: str = Query(min_length=2, max_length=120), limit: int = Query(5, ge=1, le=20), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiLoopResearch"); return loop_research(db, q, limit, u)

# ---------------------------------------------------------------- skills
def _places(db: Session) -> tuple[list, list]:
    kinds = [k for (k,) in db.query(S.ShopStore.kind).filter(S.ShopStore.state == "open", S.ShopStore.kind != "").distinct().limit(300)]
    towns = [t for (t,) in db.query(S.ShopStore.town).filter(S.ShopStore.state == "open", S.ShopStore.town != "").distinct().limit(500)]
    return kinds, towns

def ready_skills(db: Session) -> tuple[list, int]:
    """Every base skill for every shop kind and town that has an open store: the library grows with LoopVib, nothing is invented."""
    adm = _doc(db, "skills:admin"); hidden = set(adm.get("hidden") or []); kinds, towns = _places(db)
    out = [dict(x, ready=True, by="admin") for x in (adm.get("added") or []) if x.get("id") not in hidden]
    total = len(out) + len([b for b in BASE_SKILLS if b[0] not in hidden]) * len(kinds) * len(towns)
    for bid, name, steps in BASE_SKILLS:
        if bid in hidden: continue
        for kd in kinds[:6]:
            for tw in towns[:3]:
                out.append({"id": f"{bid}:{kd}:{tw}"[:90], "name": name.format(kind=kd, town=tw), "ready": True, "by": "LoopVib",
                            "steps": [{"do": d, "arg": a.format(kind=kd, town=tw)} for d, a in steps]})
    return out[:60], total

class Step(BaseModel): do: str = Field(pattern="^(research|shop|draft|remind|plan)$"); arg: str = Field(default="", max_length=200)
class SkillIn(BaseModel): id: str | None = Field(default=None, max_length=40); name: str = Field(min_length=2, max_length=80); steps: list[Step] = Field(min_length=1, max_length=8)

@router.get("/raji/skills")
def skills(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiSkills"); ready, total = ready_skills(db)
    return {"mine": _doc(db, f"skills:{u.id}").get("items") or [], "ready": ready, "readyTotal": total, "actions": ACTIONS,
            "note": "Skills find, write and plan. They never send, post, pay or book: you tap to do that."}

@router.put("/raji/skills", dependencies=[_gate("rajiSkills")])
def save_skill(b: SkillIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiSkills")
    row = kv_lock(db, NS, f"skills:{u.id}", {"items": []}); items = list((row.value or {}).get("items") or [])
    it = {"id": b.id or M.nid("skl"), "name": b.name.strip(), "steps": [s.model_dump() for s in b.steps], "at": M.now_ms()}
    if b.id and any(x["id"] == b.id for x in items): items = [it if x["id"] == b.id else x for x in items]
    else:
        lim = int(_doc(db, "skills:admin").get("limit") or 50)
        if len(items) >= lim: raise HTTPException(429, f"You can keep {lim} skills.")
        items.append(it)
    row.value = {"items": items}; audit(db, u.handle, "raji.skill", it["id"]); db.commit(); return it

@router.delete("/raji/skills/{sid}")
def drop_skill(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiSkills"); row = kv_lock(db, NS, f"skills:{u.id}", {"items": []})
    row.value = {"items": [x for x in (row.value or {}).get("items") or [] if x["id"] != sid]}; db.commit(); return {"ok": True}

def run_steps(db: Session, u: M.User, steps: list) -> list:
    from .rji_auto import parse_when
    out, facts = [], ""
    for s in steps[:8]:
        d, a = s["do"], s.get("arg", "")
        if d == "research": r = loop_research(db, a, me=u); facts += "; ".join(f"{x['name']} ({x['town']})" for x in r["items"]); out.append({"do": d, "result": r})
        elif d == "shop": r = shop_find(db, a, me=u); facts += "; ".join(f"{x['brand'] or x['store']}" for x in r); out.append({"do": d, "result": r})
        elif d in ("draft", "plan"):
            t = _write(db, u, "Write " + ("a short plan" if d == "plan" else "a short draft") + f": {a}.", facts or a)
            out.append({"do": d, "result": t, "note": None if t else "RAJI can't write right now. The lists above are from LoopVib."})
        elif d == "remind": out.append({"do": d, "result": {"text": a, "dueAt": parse_when(a, M.now_ms())}, "note": "Saved only when you tap Remind me."})
    return out

class RunIn(BaseModel): steps: list[Step] = Field(min_length=1, max_length=8)

@router.post("/raji/skills/run", dependencies=[_gate("rajiSkills")])
def run_skill(b: RunIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiSkills"); from .rji_ai import gate
    gate(db, u, "chat", switches=False); out = run_steps(db, u, [s.model_dump() for s in b.steps]); db.commit()      # the use gate() counted is saved only when the answer is there
    return {"steps": out}

# ---------------------------------------------------------------- the skill maker (from one sentence, by fixed rules)
class MakeIn(BaseModel): text: str = Field(min_length=6, max_length=300)
KEYS = (("remind", r"\b(remind|every|daily|weekly|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b"), ("shop", r"\b(buy|order|price|item)s?\b"),
        ("draft", r"\b(write|draft|message|enquiry|reply|email)\b"), ("plan", r"\b(plan|compare|list)\b"), ("research", r"\b(find|search|look|top|best|competitors?)\b"))

@router.post("/raji/skills/make")
def make_skill(b: MakeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiSkills"); _on(db, u, "rajiSkillMaker")
    parts = [p.strip() for p in re.split(r"\b(?:and then|then|and)\b|[,;]", b.text, flags=re.I) if len(p.strip()) > 2]
    steps = []
    for p in parts[:8]:
        d = next((d for d, rx in KEYS if re.search(rx, p, re.I)), "research")
        arg = re.sub(r"^\s*(find|search|look for|buy|write|draft|plan|compare|remind me|remind)\s+", "", p, flags=re.I)
        steps.append({"do": d, "arg": arg[:200]})
    return {"name": b.text[:80], "steps": steps, "madeBy": "fixed rules from your sentence", "saved": False}

# ---------------------------------------------------------------- the crew: helpers in one group thread
class CrewIn(BaseModel): goal: str = Field(min_length=6, max_length=300); helpers: list[str] = Field(default_factory=lambda: [h for h, _ in HELPERS], max_length=4)

@router.post("/raji/crew/run")
def crew(b: CrewIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiCrew"); from .rji_ai import gate
    gate(db, u, "chat", switches=False); names = dict(HELPERS); thread, facts = [], ""
    for h in [h for h, _ in HELPERS if h in b.helpers]:
        if h == "research": r = loop_research(db, b.goal, me=u); facts = "; ".join(f"{x['name']} ({x['town']})" for x in r["items"]); thread.append({"who": names[h], "text": f"Found {r['found']} on LoopVib.", "result": r})
        elif h == "sales": t = _write(db, u, "Write a short polite enquiry or offer to these businesses.", f"Goal: {b.goal}. Businesses: {facts or 'none found'}"); thread.append({"who": names[h], "text": t or "Can't write right now.", "draft": bool(t)})
        elif h == "writer": t = _write(db, u, "Write a three-line summary for the person.", f"Goal: {b.goal}. Found: {facts or 'none'}"); thread.append({"who": names[h], "text": t or "Can't write right now.", "draft": bool(t)})
        elif h == "planner": thread.append({"who": names[h], "text": "Next: check the list, tap a draft to send it from the approval inbox, or save this as a skill.", "steps": [{"do": "research", "arg": b.goal}, {"do": "draft", "arg": "a short enquiry"}]})
    row = kv_lock(db, NS, f"crew:{u.id}", {"items": []}); row.value = {"items": ([{"goal": b.goal, "at": M.now_ms(), "thread": thread}] + list((row.value or {}).get("items") or []))[:20]}
    db.commit(); return {"goal": b.goal, "thread": thread, "note": "Nothing was sent. Drafts wait for your tap."}

@router.get("/raji/crew")
def crew_history(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiCrew"); return {"items": _doc(db, f"crew:{u.id}").get("items") or [], "helpers": [{"id": h, "name": n} for h, n in HELPERS]}

# ---------------------------------------------------------------- admin
class AdminIn(BaseModel): limit: int = Field(default=50, ge=1, le=1000); hidden: list[str] = Field(default_factory=list, max_length=200); added: list[SkillIn] = Field(default_factory=list, max_length=200)

@router.get("/admin/raji/skills")
def admin_get(db: Session = Depends(get_db), a: M.User = Depends(perm("config"))):
    d = _doc(db, "skills:admin"); _, total = ready_skills(db)
    return {"limit": d.get("limit") or 50, "hidden": d.get("hidden") or [], "added": d.get("added") or [], "base": [{"id": i, "name": n} for i, n, _ in BASE_SKILLS], "readyTotal": total,
            "switches": ["rajiSkills", "rajiSkillMaker", "rajiCrew", "rajiLoopResearch"]}

@router.put("/admin/raji/skills")
def admin_put(b: AdminIn, db: Session = Depends(get_db), a: M.User = Depends(perm("config"))):
    row = kv_lock(db, NS, "skills:admin", {}); row.value = dict(row.value or {}, limit=b.limit, hidden=b.hidden, added=[dict(x.model_dump(), id=x.id or M.nid("skl")) for x in b.added])   # keeps hiddenShared (raji_crew2)
    audit(db, a.handle, "admin.raji.skills", f"{len(b.hidden)} hidden {len(b.added)} added"); db.commit(); return row.value
