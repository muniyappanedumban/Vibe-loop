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
SPLIT = re.compile(r"\s*(?:,|;|\n|\bthen\b|\band then\b|\bafter that\b|\balso\b|\band\b(?= (?:buy|pay|book|call|get|send|pick|go|take|order|meet|collect|drop)\b))\s*", re.I)
ORDER = (("pay", 1), ("bill", 1), ("book", 2), ("call", 2), ("order", 3), ("buy", 4), ("get", 4), ("pick", 5), ("collect", 5), ("drop", 5), ("go", 6), ("meet", 6))
def steps(text: str) -> list[dict]:
    parts = [p.strip(" .") for p in SPLIT.split(text or "") if p and p.strip(" .")][:12]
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
        rows = [tuple(r) for r in db.execute(V.base().where(*V.visible(u), S.ShopItem.find.like(f"%{w}%"), S.ShopItem.price <= b.budget).order_by(S.ShopItem.price.desc()).limit(3))]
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

@router.post("/rji/life/coach")
def habit_coach(b: HabitsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiCoach"); return {**coach(b.habits), "kept": False}
