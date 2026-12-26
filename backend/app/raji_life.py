"""RAJI life helpers (owner's yes on the vl3 preview page, 21 Dec; ideas list .coord/IDEAS_vl10_preview.md). Fixed rules, no model, nothing paid.
Every switch is OFF and needs RAJI on (rji_ai.on_for). Per state/city: the admin rollout of each switch (feature_registry.where_ok).
  rajiErrands  one sentence, or a voice note turned to text on the phone, becomes ordered steps. RAJI only suggests; the person adds them to the task list.
  rajiPacker   a packing list from place type, days, weather words and who travels.
  rajiGifts    up to 3 Shop products for a friend's interests within a budget.
  rajiRecap    three lines for the day's card, from numbers the phone sends (nothing is stored here).
  rajiCoach    one small change for the week from the person's own habit counts (sent by the phone, not stored).
Nothing here buys, sends or saves."""
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import current_user

KEYS = ("rajiErrands", "rajiPacker", "rajiGifts", "rajiRecap", "rajiCoach")
for _k in KEYS:
    BASE["features"].setdefault(_k, False); META[_k] = ("rji", "vibeloop10", "normal", ["rji"])
router = APIRouter(tags=["raji"])

def _on(db: Session, u: M.User, key: str) -> None:
    from .realtime import feature
    from .rji_ai import on_for
    if not on_for(db, u) or feature(db, u, key) is not True: raise HTTPException(404, "Not available")

# ---- errands ----
SPLIT = re.compile(r"(?:,|;|\n|\bthen\b|\band then\b|\bafter that\b|\balso\b|\band\b(?= (?:buy|pay|book|call|get|send|pick|go|take|order|meet|collect|drop)\b))", re.I)      # no \s* around: CodeQL polynomial-redos; the parts are stripped below
ORDER = (("pay", 1), ("bill", 1), ("book", 2), ("call", 2), ("order", 3), ("buy", 4), ("get", 4), ("pick", 5), ("collect", 5), ("drop", 5), ("go", 6), ("meet", 6))
def steps(text: str) -> list[dict]:
    parts = [p.strip().strip(" .").strip() for p in SPLIT.split((text or "")[:2000]) if p and p.strip().strip(" .").strip()][:12]
    def rank(p: str) -> int:
        w = p.lower(); return min([n for k, n in ORDER if re.search(rf"\b{k}", w)] or [9])
    seen, out = set(), []
    for p in sorted(parts, key=rank):                      # stable: same kind keeps the person's order
        if p.lower() in seen: continue
        seen.add(p.lower()); out.append({"n": len(out) + 1, "text": p[:1].upper() + p[1:120]})
    return out

class TextIn(BaseModel): text: str = Field(min_length=2, max_length=1200)

@router.post("/rji/life/errands")
def errands(b: TextIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiErrands"); s = steps(b.text)
    return {"steps": s, "say": f"{len(s)} steps. Check them, then add to your task list." if s else "I could not find steps in that.", "addsNothing": True}

# ---- packer ----
BASE_LIST = ["Phone charger", "ID card", "Medicines you take", "Toothbrush and paste", "Clothes for {d} days", "Water bottle"]
EXTRA = {"beach": ["Sunscreen", "Cap or hat", "Slippers", "Towel"], "hills": ["Sweater or jacket", "Walking shoes", "Cold cream"],
         "temple": ["Clothes that cover shoulders and knees", "Small bag for footwear"], "city": ["Power bank", "Comfortable shoes"],
         "work": ["Laptop and charger", "Formal clothes", "Notebook and pen"], "rain": ["Umbrella or raincoat", "Plastic cover for phone"],
         "cold": ["Warm socks", "Gloves"], "hot": ["Cotton clothes", "Sunglasses"], "kids": ["Snacks", "Wet wipes", "Small toy"],
         "baby": ["Diapers", "Baby food", "Extra clothes"], "elders": ["Prescriptions", "Walking stick if used"], "pet": ["Pet food", "Leash", "Pet bowl"]}
class PackIn(BaseModel):
    place: str = Field("city", max_length=12); days: int = Field(2, ge=1, le=60); weather: list[str] = Field(default_factory=list, max_length=4); who: list[str] = Field(default_factory=list, max_length=4)

def pack(b: PackIn) -> dict:
    out = {"Basics": [x.replace("{d}", str(b.days)) for x in BASE_LIST]}
    for group, keys in (("For the place", [b.place]), ("For the weather", b.weather), ("For who travels", b.who)):
        items = [i for k in keys for i in EXTRA.get(k.lower(), [])]
        if items: out[group] = list(dict.fromkeys(items))
    return out

@router.post("/rji/life/pack")
def packer(b: PackIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiPacker"); return {"bags": pack(b), "choices": {"place": ["beach", "hills", "temple", "city", "work"], "weather": ["rain", "cold", "hot"], "who": ["kids", "baby", "elders", "pet"]}}

# ---- gifts ----
class GiftIn(BaseModel): likes: list[str] = Field(min_length=1, max_length=5); budget: int = Field(ge=100, le=10_000_000)   # paise

@router.post("/rji/life/gifts")
def gifts(b: GiftIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiGifts")
    from . import models_shop as S, shop_base as B, shop_view as V
    from .routes_shop import _cards, _look
    B.need(db, u); L, _a = _look(db, u); out, seen = [], set()
    for w in [re.sub(r"[^\w ]", "", x).strip().lower()[:30] for x in b.likes]:
        if not w: continue
        rows = [tuple(r) for r in db.execute(V.base().where(*V.visible(u), S.ShopItem.find.like(f"%{w}%"), M.Product.price <= b.budget).order_by(M.Product.price.desc()).limit(3))]
        for c in _cards(db, L, rows) or []:
            if c and c.get("id") not in seen and len(out) < 3: seen.add(c.get("id")); out.append({"for": w, "product": c, "why": f"They like {w}, and it is within your budget."})
    return {"gifts": out, "say": "Here are gifts within your budget." if out else "I found nothing within that budget. Try other likes or a bigger budget.", "addsNothing": True}

# ---- recap ----
class DayIn(BaseModel):
    steps: int = Field(0, ge=0, le=200_000); water: int = Field(0, ge=0, le=40); tasks: int = Field(0, ge=0, le=500); focus: int = Field(0, ge=0, le=1440); mood: str = Field("", max_length=12)

def recap(d: DayIn) -> list[str]:
    a = []
    if d.steps: a.append(f"Walked about {d.steps:,} steps.")
    if d.tasks: a.append(f"Finished {d.tasks} task{'s' if d.tasks != 1 else ''}.")
    if d.focus: a.append(f"Focused for {d.focus} minutes.")
    if d.water: a.append(f"Drank {d.water} glasses of water.")
    if d.mood: a.append(f"Felt {d.mood.lower()} today.")
    return (a or ["A quiet day. Tomorrow is a fresh start."])[:3]

@router.post("/rji/life/recap")
def day_recap(b: DayIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiRecap"); return {"lines": recap(b), "kept": False}

# ---- coach ----
class HabitsIn(BaseModel): habits: dict[str, int] = Field(min_length=1, max_length=20)   # name -> days done in the last 7

def coach(h: dict[str, int]) -> dict:
    h = {k[:40]: max(0, min(7, int(v))) for k, v in h.items()}
    low = min(h, key=h.get); best = max(h, key=h.get)
    if h[low] >= 6: return {"tip": "Every habit is going well. Keep the same times next week.", "focus": None}
    goal = min(7, h[low] + 2)
    return {"tip": f"Try {low} on {goal} days next week, at the same time as {best}, which you already do well." if best != low else f"Try {low} on {goal} days next week.", "focus": low, "goal": goal}

@router.post("/rji/life/coach", dependencies=[Depends(lambda u=Depends(current_user), db=Depends(get_db): _on(db, u, "rajiCoach"))])
def habit_coach(b: HabitsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiCoach"); return {**coach(b.habits), "kept": False}


# ---- family helper (owner's yes 21 Dec; rajiFamily OFF): one shared family list with a role per member. ----
# The owner names LoopVib people; each must accept. Roles: "add" (add and tick) or "view". RAJI only adds what a member asks; nothing is sent outside.
# Stored: KV rjifamily/<owner> = {members: {uid: {role, ok}}, items: [{id, text, by, done, at}]}; leaving or being removed ends access; goes with the owner's account.
BASE["features"].setdefault("rajiFormFill", False); META["rajiFormFill"] = ("rji", "vibeloop10", "low", ["rji"])   # phone only (mobile lib/formFill.ts)
BASE["features"].setdefault("rajiFamily", False); META["rajiFamily"] = ("rji", "vibeloop10", "normal", ["rji"])
FAM = "rjifamily"; MAX_FAM, MAX_ITEMS = 12, 200

def _fam(db: Session, owner: str) -> dict:
    import copy
    r = db.get(M.KV, (FAM, owner)); v = copy.deepcopy((r.value if r else None) or {}); v.setdefault("members", {}); v.setdefault("items", []); return v

def _role(v: dict, owner: str, uid: str) -> str | None:
    if uid == owner: return "owner"
    m = v["members"].get(uid); return m["role"] if m and m.get("ok") else None

class MemberIn(BaseModel): uid: str = Field(min_length=3, max_length=40); role: str = Field(pattern="^(add|view)$")
class FamIn(BaseModel): members: list[MemberIn] = Field(max_length=MAX_FAM)

@router.put("/rji/family", dependencies=[Depends(lambda u=Depends(current_user), db=Depends(get_db): _on(db, u, "rajiFamily"))])
def fam_set(b: FamIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiFamily")
    from .kvutil import kv_lock
    from .v2common import blocked_between
    row = kv_lock(db, FAM, u.id); v = _fam(db, u.id); old = v["members"]; new = {}
    for m in b.members:
        if m.uid == u.id or not db.get(M.User, m.uid) or blocked_between(db, u.id, m.uid): continue
        new[m.uid] = {"role": m.role, "ok": bool(old.get(m.uid, {}).get("ok"))}
    v["members"] = new; row.value = v; db.commit(); return {"members": new}

@router.get("/rji/family/invites")
def fam_invites(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiFamily"); from sqlalchemy import select
    rows = db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == FAM, M.KV.value["members"][u.id].is_not(None)).limit(20)).all()
    return {"families": [{"owner": k, "role": (v or {})["members"][u.id]["role"], "ok": (v or {})["members"][u.id].get("ok", False)} for k, v in rows if u.id in ((v or {}).get("members") or {})]}

class AnswerIn(BaseModel): ok: bool

@router.post("/rji/family/{owner}/answer")
def fam_answer(owner: str, b: AnswerIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Accept, or leave (also after accepting). Leaving is always allowed."""
    from .kvutil import kv_lock
    if b.ok: _on(db, u, "rajiFamily")
    row = kv_lock(db, FAM, owner); v = _fam(db, owner)
    if u.id not in v["members"]: raise HTTPException(404, "Not found")
    if b.ok: v["members"][u.id]["ok"] = True
    else: v["members"].pop(u.id)
    row.value = v; db.commit(); return {"ok": b.ok}

@router.get("/rji/family/{owner}/items")
def fam_items(owner: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiFamily"); v = _fam(db, owner); r = _role(v, owner, u.id)
    if not r: raise HTTPException(404, "Not found")
    return {"role": r, "items": v["items"][-MAX_ITEMS:][::-1], "members": v["members"] if r == "owner" else None}

class ItemIn(BaseModel): text: str = Field(min_length=1, max_length=120)

@router.post("/rji/family/{owner}/items")
def fam_add(owner: str, b: ItemIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    import uuid
    _on(db, u, "rajiFamily"); row = kv_lock(db, FAM, owner); v = _fam(db, owner)
    if _role(v, owner, u.id) not in ("owner", "add"): raise HTTPException(403, "You can only look at this list")
    v["items"] = [*v["items"], {"id": uuid.uuid4().hex[:10], "text": b.text.strip(), "by": u.id, "done": False, "at": M.now_ms()}][-MAX_ITEMS:]
    row.value = v; db.commit(); return {"items": v["items"][::-1]}

@router.post("/rji/family/{owner}/items/{iid}/done")
def fam_done(owner: str, iid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    _on(db, u, "rajiFamily"); row = kv_lock(db, FAM, owner); v = _fam(db, owner)
    if _role(v, owner, u.id) not in ("owner", "add"): raise HTTPException(403, "You can only look at this list")
    for it in v["items"]:
        if it["id"] == iid: it["done"] = not it["done"]
    row.value = v; db.commit(); return {"items": v["items"][::-1]}
