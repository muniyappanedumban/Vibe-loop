"""RAJI crew, part 2 (owner 21 Dec "all ok and conform": preview ideas 8-12). Extends raji_crew (same store, same gates, same free engine).
Five switches, all OFF, each needs the master features.rji and has a per-person on/off:
  rajiSkillChains   two or three of my skills in a row; each runs only when the person taps "Next" after checking the one before
  rajiSharedSkills  share one of my skills; others add a copy with one tap; the admin can hide any shared skill
  rajiCrewSchedule  a skill runs at a set hour on chosen days; the result waits in RAJI (a notice), nothing is sent
  rajiReplyDrafts   drafts for comments on my own posts; the person edits and sends each one with the normal comment box
  rajiScript        RAJI writes lines to read on camera from a topic (the read-out screen, cameraScript)
  rajiPriceWatch    RAJI lists the person's Shop price alerts (shop_prices, priceHistory) with each price line; the Shop sends the notice
Nothing here sends, posts, pays or books."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from . import models_shop as S
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .raji_crew import NS, _doc, _on, _shown, _write, run_steps
from .security import audit, current_user

SW = ("rajiSkillChains", "rajiSharedSkills", "rajiCrewSchedule", "rajiReplyDrafts", "rajiPriceWatch", "rajiScript")
_ALSO = {"rajiSkillChains": "rajiSkills", "rajiSharedSkills": "rajiSkills", "rajiCrewSchedule": "rajiSkills", "rajiPriceWatch": "priceHistory", "rajiScript": "cameraScript"}      # asked by the same doors, so the admin page says it
for _k in SW: BASE["features"].setdefault(_k, False); META[_k] = ("core", "vibeloop-rji", "low", ["rji", _ALSO[_k]] if _k in _ALSO else ["rji"])
router = APIRouter(tags=["raji-crew"])
DAY = 86_400_000

def _mine(db: Session, u: M.User) -> list: return _doc(db, f"skills:{u.id}").get("items") or []
def _skill(db: Session, u: M.User, sid: str) -> dict:
    s = next((x for x in _mine(db, u) if x["id"] == sid), None)
    if not s: raise HTTPException(404, "Skill not found")
    return s

# ---------------------------------------------------------------- 8. skill chains
class ChainIn(BaseModel): ids: list[str] = Field(min_length=2, max_length=3); at: int = Field(default=0, ge=0, le=2)

@router.post("/raji/chains/run")
def chain_step(b: ChainIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """One skill of the chain at a time: the person checks this result, then taps Next (at + 1)."""
    _on(db, u, "rajiSkills"); _on(db, u, "rajiSkillChains")
    if b.at >= len(b.ids): raise HTTPException(400, "The chain is finished")
    from .rji_ai import gate
    gate(db, u, "chat", switches=False); s = _skill(db, u, b.ids[b.at])
    nxt = b.at + 1 if b.at + 1 < len(b.ids) else None
    steps = run_steps(db, u, s["steps"]); db.commit()      # the use gate() counted is saved only when the answer is there
    return {"skill": s["name"], "at": b.at, "steps": steps, "next": nxt, "note": "Check this, then tap Next. Nothing was sent."}

# ---------------------------------------------------------------- 9. shared skills
def _shared(db: Session) -> list: return _doc(db, "skills:shared").get("items") or []

@router.post("/raji/skills/{sid}/share")
def share(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiSkills"); _on(db, u, "rajiSharedSkills"); s = _skill(db, u, sid)
    row = kv_lock(db, NS, "skills:shared", {"items": []}); items = [x for x in (row.value or {}).get("items") or [] if not (x["by"] == u.id and x["sid"] == sid)]
    it = {"id": M.nid("shs"), "sid": sid, "by": u.id, "name": s["name"], "steps": s["steps"], "users": 0, "at": M.now_ms()}
    row.value = {"items": ([it] + items)[:2000]}; audit(db, u.handle, "raji.skill.share", it["id"]); db.commit(); return it

@router.delete("/raji/skills/{sid}/share")
def unshare(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiSharedSkills"); row = kv_lock(db, NS, "skills:shared", {"items": []})
    row.value = {"items": [x for x in (row.value or {}).get("items") or [] if not (x["by"] == u.id and x["sid"] == sid)]}; db.commit(); return {"ok": True}

@router.get("/raji/skills/shared")
def shared_list(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiSkills"); _on(db, u, "rajiSharedSkills"); hid = set(_doc(db, "skills:admin").get("hiddenShared") or [])
    items = [x for x in _shared(db) if x["id"] not in hid]; ok = _shown(db, u, {x["by"] for x in items})
    names = {x.id: x.handle for x in db.query(M.User).filter(M.User.id.in_(ok)).all()} if ok else {}
    return {"items": [dict(x, handle=names.get(x["by"]), mine=x["by"] == u.id) for x in items if x["by"] in ok][:100]}

@router.post("/raji/skills/shared/{shid}/add")
def add_shared(shid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiSkills"); _on(db, u, "rajiSharedSkills")
    if shid in set(_doc(db, "skills:admin").get("hiddenShared") or []): raise HTTPException(404, "Not found")
    srow = kv_lock(db, NS, "skills:shared", {"items": []}); items = list((srow.value or {}).get("items") or [])
    src = next((x for x in items if x["id"] == shid), None)
    if not src or src["by"] not in _shown(db, u, {src["by"]}): raise HTTPException(404, "Not found")
    row = kv_lock(db, NS, f"skills:{u.id}", {"items": []}); mine = list((row.value or {}).get("items") or [])
    lim = int(_doc(db, "skills:admin").get("limit") or 50)
    if len(mine) >= lim: raise HTTPException(429, f"You can keep {lim} skills.")
    it = {"id": M.nid("skl"), "name": src["name"], "steps": src["steps"], "from": shid, "at": M.now_ms()}
    row.value = {"items": mine + [it]}
    srow.value = {"items": [dict(x, users=int(x.get("users") or 0) + 1) if x["id"] == shid else x for x in items]}; db.commit(); return it

# ---------------------------------------------------------------- 10. crew schedule
class PlanIn(BaseModel): skill: str = Field(min_length=1, max_length=40); hour: int = Field(ge=0, le=23); days: list[int] = Field(min_length=1, max_length=7)

def _plans(db: Session, u: M.User) -> list: return _doc(db, f"sched:{u.id}").get("items") or []

@router.get("/raji/schedule")
def plans(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiSkills"); _on(db, u, "rajiCrewSchedule"); return {"items": _plans(db, u), "runs": _doc(db, f"sched:runs:{u.id}").get("items") or []}

@router.put("/raji/schedule")
def plan_put(b: PlanIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiSkills"); _on(db, u, "rajiCrewSchedule"); s = _skill(db, u, b.skill)
    if any(d not in range(7) for d in b.days): raise HTTPException(400, "Days are 0 (Monday) to 6 (Sunday)")
    row = kv_lock(db, NS, f"sched:{u.id}", {"items": []}); items = [x for x in (row.value or {}).get("items") or [] if x["skill"] != b.skill]
    if len(items) >= 10: raise HTTPException(429, "You can keep 10 times.")
    it = {"id": M.nid("rsc"), "skill": b.skill, "name": s["name"], "hour": b.hour, "days": sorted(set(b.days)), "last": None}
    row.value = {"items": items + [it]}; idx = kv_lock(db, NS, "sched:who", {"ids": []}); idx.value = {"ids": sorted(set((idx.value or {}).get("ids") or []) | {u.id})}
    db.commit(); return it

@router.delete("/raji/schedule/{pid}")
def plan_drop(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiCrewSchedule"); row = kv_lock(db, NS, f"sched:{u.id}", {"items": []})
    row.value = {"items": [x for x in (row.value or {}).get("items") or [] if x["id"] != pid]}; db.commit(); return {"ok": True}

def _ist(now: int) -> tuple[int, int, str]:
    import datetime as dt
    t = dt.datetime.fromtimestamp(now / 1000, dt.timezone(dt.timedelta(hours=5, minutes=30))); return t.weekday(), t.hour, t.strftime("%Y-%m-%d")

def run_due(db: Session, now: int | None = None) -> int:
    """Runs every plan due this hour (India time) once a day; the result is kept and a notice points to RAJI. Switches are asked for each person."""
    from .realtime import feature
    from .rji_ai import on_for
    now = now or M.now_ms(); wd, hr, day = _ist(now); done = 0
    for uid in (_doc(db, "sched:who").get("ids") or []):
        u = db.get(M.User, uid)
        if not u or not on_for(db, u) or feature(db, u, "rajiSkills") is not True or feature(db, u, "rajiCrewSchedule") is not True: continue
        row = kv_lock(db, NS, f"sched:{uid}", {"items": []}); items = __import__("copy").deepcopy(list((row.value or {}).get("items") or [])); mine = {x["id"]: x for x in _mine(db, u)}      # a copy: changed in place, the stored value would not be seen as changed
        for p in items:
            if wd not in p["days"] or hr != p["hour"] or p.get("last") == day or p["skill"] not in mine: continue
            out = run_steps(db, u, mine[p["skill"]]["steps"]); p["last"] = day; done += 1
            rr = kv_lock(db, NS, f"sched:runs:{uid}", {"items": []}); rr.value = {"items": ([{"plan": p["id"], "name": p["name"], "at": now, "steps": out}] + list((rr.value or {}).get("items") or []))[:30]}
            db.add(M.Notice(user_id=uid, kind="rji", title="RAJI finished a skill", body=p["name"][:120], route="RjiAi", params={"open": "RajiCrew", "tab": "schedule"}))
        row.value = {"items": items}; db.commit()
    return done

def loop(stop, every_sec: float = 300.0):
    while not stop.wait(every_sec):
        try:
            from .db import SessionLocal
            with SessionLocal() as db: run_due(db)
        except Exception: __import__("logging").getLogger("rajisched").exception("schedule run failed")

# ---------------------------------------------------------------- 11. reply drafts
@router.get("/raji/replies")
def replies(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Comments on my posts from the last 7 days that I haven't answered, each with a draft. Sending is the normal comment box."""
    _on(db, u, "rajiReplyDrafts")
    since = M.now_ms() - 7 * DAY
    rows = (db.query(M.Comment, M.Post).join(M.Post, M.Post.id == M.Comment.post_id)
            .filter(M.Post.author_id == u.id, M.Comment.by != u.id, M.Comment.held.is_(False), M.Comment.at >= since).order_by(M.Comment.at.desc()).limit(40).all())
    answered = {r[0] for r in db.query(M.Comment.reply_to).filter(M.Comment.by == u.id, M.Comment.reply_to.in_([c.id for c, _ in rows])).all()} if rows else set()
    ok = _shown(db, u, {c.by for c, _ in rows}); out = []
    for c, p in rows:
        if c.id in answered or c.by not in ok: continue
        d = _write(db, u, "Write one short friendly reply from the post's author to this comment.", f"Post: {(p.text or '')[:300]}\nComment: {c.text[:500]}") if len(out) < 10 else None
        out.append({"comment": c.id, "post": p.id, "by": c.by, "text": c.text[:500], "draft": d})
    return {"items": out[:20], "note": "Drafts only. Edit and send each one yourself." if out else None}

# ---------------------------------------------------------------- 12. price watch: RAJI's view of the Shop's own alerts
# The alert itself is the Shop's (shop_prices: ShopPriceWatch, features.priceHistory, PUT /shop/products/{pid}/alert); it already tells the
# person once when the price falls. RAJI only lists them with the price line from shop_prices: nothing is kept twice.
def _price_line(db: Session, pid: str) -> list:
    rows = db.query(S.ShopPrice).filter(S.ShopPrice.product_id == pid).order_by(S.ShopPrice.at.desc()).limit(30).all()
    return [{"at": r.at, "price": r.price} for r in reversed(rows)]

@router.get("/raji/pricewatch")
def watches(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiPriceWatch")
    from .realtime import feature
    if feature(db, u, "priceHistory") is not True: raise HTTPException(404, "Not available")
    out = []
    for w in db.query(S.ShopPriceWatch).filter(S.ShopPriceWatch.user_id == u.id).order_by(S.ShopPriceWatch.at.desc()).limit(50).all():
        p = db.get(M.Product, w.product_id); line = _price_line(db, w.product_id)
        out.append({"item": w.product_id, "name": getattr(p, "title", None), "below": w.below, "now": line[-1]["price"] if line else None, "line": line})
    return {"items": out, "note": "Set or change a price alert on the item's page."}

# ---------------------------------------------------------------- read-out screen: RAJI writes the lines (idea 2; rajiScript, needs cameraScript)
class ScriptIn(BaseModel): topic: str = Field(min_length=3, max_length=300); seconds: int = Field(default=45, ge=10, le=600)

@router.post("/raji/script")
def script(b: ScriptIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Lines to read on camera from the person's topic, from the shared free engine. Nothing is kept; the person edits them in the box."""
    _on(db, u, "rajiScript")
    from .realtime import feature
    if feature(db, u, "cameraScript") is not True: raise HTTPException(404, "Not available")
    from .rji_ai import gate
    gate(db, u, "chat", switches=False)
    t = _write(db, u, f"Write short spoken lines for a {b.seconds}-second video, about {b.seconds * 2} words, one idea a line. Plain words.", b.topic)
    if not t: raise HTTPException(503, "RAJI can't write right now. Write your own lines in the box.")
    db.commit()      # the use gate() counted is saved only when the answer is there
    return {"text": t}

# ---------------------------------------------------------------- admin: hide a shared skill
class HideIn(BaseModel): hidden: list[str] = Field(default_factory=list, max_length=2000)

@router.get("/admin/raji/shared-skills")
def admin_shared(db: Session = Depends(get_db), a: M.User = Depends(perm("config"))):
    return {"items": _shared(db)[:500], "hidden": _doc(db, "skills:admin").get("hiddenShared") or [], "switches": list(SW)}

@router.put("/admin/raji/shared-skills")
def admin_hide(b: HideIn, db: Session = Depends(get_db), a: M.User = Depends(perm("config"))):
    row = kv_lock(db, NS, "skills:admin", {}); row.value = dict(row.value or {}, hiddenShared=b.hidden)
    audit(db, a.handle, "admin.raji.shared", f"{len(b.hidden)} hidden"); db.commit(); return {"hidden": b.hidden}
