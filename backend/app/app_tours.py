"""Guided tours and how-to videos for every module (owner 19 Dec via vibeloop1). features.appTour, OFF.
  GET  /tours/{module}?lang=en|ta|hi   the steps for this module and its how-to video, or {"show": false}
  POST /tours/{module}/seen           the person finished or skipped it: not shown again for this module
  GET/PUT /me/tours {off}             the person's own switch for all tours; POST /me/tours/again shows every tour once more
  GET/PUT /admin/tours                the Tours page: each module on/off, its steps in EN/TA/HI, its video for each language
A step points at a real button by its spot name (the app's TourSpot); a step whose button is not on the screen shows as a card.
A video shows only after the admin uploads one: until then the "How it works" entry is hidden. Tamil and Hindi fall back to English."""
import time
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .security import audit, current_user

BASE["features"].setdefault("appTour", False); META["appTour"] = ("both", "vibeloop4", "normal", [])
router = APIRouter(tags=["tours"])
WRITE = perm("config")
LANGS = ("en", "ta", "hi")
S = lambda spot, title, text: {"spot": spot, "title": title, "text": text}
DEFAULT: dict[str, dict] = {
    "glow": {"name": "Glow", "steps": [S("glow.make", "Share something", "Tap here to post a photo, a video or a few words."), S("glow.search", "Find people and posts", "Search by name, place or topic."), S("glow.tabs", "Move around", "These buttons take you to your feed, videos, messages and profile.")]},
    "hush": {"name": "Hush", "steps": [S("hush.new", "Start a chat", "Pick a person or a group to write to."), S("hush.call", "Call", "Voice and video calls are here."), S("hush.lock", "Private", "Your chats stay between you and the people in them.")]},
    "raji": {"name": "RAJI", "steps": [S("raji.ask", "Ask RAJI", "Type or say what you need: a reminder, a plan, a message."), S("raji.tasks", "Your tasks", "What RAJI is doing for you shows here.")]},
    "map": {"name": "VibeMap", "steps": [S("map.search", "Search a place", "Type a street, a shop or a town."), S("map.near", "Near you", "Places around you, on the map and in a list.")]},
    "shop": {"name": "Shop", "steps": [S("shop.search", "Find it", "Search products and shops near you."), S("shop.orders", "Your orders", "See where each order is and what is on the way.")]},
    "ads": {"name": "Ads Manager", "steps": [S("ads.new", "New ad", "Make an ad in a few steps: who sees it, how much to spend, the picture."), S("ads.home", "How ads do", "Money spent, people reached and clicks, from real counts.")]},
    "wallet": {"name": "Wallet", "steps": [S("wallet.balance", "Your balance", "Money in your wallet and what it was spent on."), S("wallet.bills", "Bills", "Every payment has a bill you can share.")]},
    "travel": {"name": "Travel", "steps": [S("travel.plan", "Find a place to go", "Type a city, town, village or PIN code to start."), S("travel.saved", "Saved trips", "Your plans stay here.")]},
    "business": {"name": "Business", "steps": [S("biz.home", "Your business", "Orders, messages and numbers for your shop."), S("biz.new", "Add", "Add a product, an offer or an ad.")]},
    "studio": {"name": "Studio", "steps": [S("studio.add", "Add a clip", "Pick videos and photos to edit."), S("studio.tools", "Tools", "Trim, music, text and effects are along the bottom.")]},
    "lift": {"name": "Lift", "steps": [S("lift.find", "Find a ride", "Add where from and where to, then see who goes your way."), S("lift.safe", "Safe rides", "Both of you see the route, the code and the time. Share your trip with family.")]},
    "parcel": {"name": "Parcel", "steps": [S("parcel.send", "Send a parcel", "Add the pickup and drop places and what you are sending."), S("parcel.track", "Track it", "See where it is and the code to hand it over.")]},
    "food": {"name": "Food", "steps": [S("food.search", "Order food", "Find places near you and order from their menu."), S("food.orders", "Your orders", "See the time it will reach you and the code for the delivery.")]},
    "quickstore": {"name": "Quick store", "steps": [S("quickstore.search", "Daily things, fast", "Groceries and daily things from stores near you."), S("quickstore.cart", "Your cart", "Check your cart and pay when ready.")]},
    "homeservices": {"name": "Home services", "steps": [S("homeservices.book", "Book help at home", "Helpers, cooks and guides, with their ratings."), S("homeservices.mine", "Your visits", "Times, codes and messages for each booking.")]},
    "videos": {"name": "Videos", "steps": [S("videos.watch", "Watch", "Swipe for the next video. Double tap pauses."), S("videos.share", "Share and save", "Save a video for later or send it to a friend.")]},
    "blinks": {"name": "Blinks", "steps": [S("blinks.short", "Short moments", "Share a quick photo or video as a Blink."), S("blinks.who", "Who sees them", "Choose who can see each Blink.")]},
    "games": {"name": "Games", "steps": [S("games.play", "Play", "Pick a game and play alone or with friends."), S("games.scores", "Your scores", "Your history and rewards are here.")]},
    "pets": {"name": "Pet Corner", "steps": [S("pets.pet", "Your pet", "Add your pet with its photo, food and vaccine dates."), S("pets.care", "Care", "Reminders, vets and pet friends near you.")]},
    "party": {"name": "Party", "steps": [S("party.watch", "Watch together", "Start a party and watch with friends at the same time."), S("party.join", "Join with a code", "Type the party code a friend sent you, then ask to join.")]},
    "safety": {"name": "Safety", "steps": [S("safety.help", "Help in danger", "Ask for help and tell your trusted people where you are."), S("safety.trusted", "Your trusted people", "Choose who is told when you ask for help.")]},
    "settings": {"name": "Settings", "steps": [S("settings.find", "Find a setting", "Search for any setting by its name."), S("settings.privacy", "Privacy", "Choose who sees your posts, your status and your profile.")]},
}
MODULES = tuple(DEFAULT)


def settings(db: Session) -> dict:
    r = db.get(M.KV, ("settings", "tours")); v = r.value if r is not None and isinstance(r.value, dict) else {}
    return {m: {"on": bool((v.get(m) or {}).get("on", True)), "steps": {"en": DEFAULT[m]["steps"], **((v.get(m) or {}).get("steps") or {})},
                "video": (v.get(m) or {}).get("video") or {}} for m in MODULES}

def mine(db: Session, uid: str) -> dict:
    r = db.get(M.KV, ("tourSeen", uid)); v = r.value if r is not None and isinstance(r.value, dict) else {}
    return {"off": bool(v.get("off")), "seen": [x for x in v.get("seen", []) if x in MODULES]}

def _on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, "appTour")

_MAIN = {"glow": ("modules", "social"), "hush": ("modules", "chat"), "ads": ("features", "adsManagerApp"), "raji": ("features", "rji")}

def _closed(db: Session, u: M.User, m: str) -> bool:
    """The module's main switch (main_switches.py) is off for this person: its tour and how-to video are gone too."""
    if m not in _MAIN: return False
    from .config_resolver import resolve
    store, key = _MAIN[m]; return resolve(db, u)[store].get(key) is not True

def _module(m: str) -> str:
    if m not in MODULES: raise HTTPException(404, "No such part")
    return m


@router.get("/tours/{module}")
def tour(module: str, lang: str = Query("en", max_length=4), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    m = _module(module)
    if not _on(db, u) or _closed(db, u, m): return {"show": False, "video": None}
    s = settings(db)[m]; me = mine(db, u.id); lang = lang if lang in LANGS else "en"
    video = s["video"].get(lang) or s["video"].get("en") or None      # hidden until one is uploaded
    steps = s["steps"].get(lang) or s["steps"].get("en") or []
    return {"show": s["on"] and not me["off"] and m not in me["seen"] and bool(steps), "steps": steps if s["on"] else [], "video": video if s["on"] else None, "name": DEFAULT[m]["name"]}

@router.post("/tours/{module}/seen")
def seen(module: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    m = _module(module); row = kv_lock(db, "tourSeen", u.id, {"off": False, "seen": []}); v = dict(row.value or {})
    v["seen"] = sorted(set(v.get("seen", [])) | {m}); row.value = v; db.commit()
    return {"ok": True}

class MineIn(BaseModel): off: bool

@router.get("/me/tours")
def my_tours(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return {**mine(db, u.id), "on": _on(db, u)}

@router.put("/me/tours")
def set_mine(b: MineIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    row = kv_lock(db, "tourSeen", u.id, {"off": False, "seen": []}); row.value = {**(row.value or {}), "off": b.off}; db.commit()
    return mine(db, u.id)

@router.post("/me/tours/again")
def again(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    row = kv_lock(db, "tourSeen", u.id, {"off": False, "seen": []}); row.value = {"off": False, "seen": []}; db.commit()
    return mine(db, u.id)


# ---------------------------------------------------------------- the admin
class StepIn(BaseModel):
    spot: str = Field(default="", max_length=40); title: str = Field(min_length=1, max_length=60); text: str = Field(min_length=1, max_length=200)

class ModuleIn(BaseModel):
    on: bool = True; steps: dict[str, list[StepIn]] = Field(default_factory=dict); video: dict[str, str] = Field(default_factory=dict)

class ToursIn(BaseModel):
    module: str = Field(max_length=20); value: ModuleIn

@router.get("/admin/tours")
def admin_get(a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    return {"modules": [{"key": m, "name": DEFAULT[m]["name"], **v} for m, v in settings(db).items()], "langs": list(LANGS)}

@router.put("/admin/tours")
def admin_put(b: ToursIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    m = _module(b.module)
    if bad := [k for k in (*b.value.steps, *b.value.video) if k not in LANGS]: raise HTTPException(422, f"No such language: {bad[0]}")
    for k, s in b.value.steps.items():
        if not 1 <= len(s) <= 5: raise HTTPException(422, "A tour has 1 to 5 steps")
    for k, url in b.value.video.items():
        if url and not (url.startswith("/media/") or url.startswith("https://")): raise HTTPException(422, "Upload the video on this page")
    row = kv_lock(db, "settings", "tours", {}); v = dict(row.value or {})
    v[m] = {"on": b.value.on, "steps": {k: [x.model_dump() for x in s] for k, s in b.value.steps.items() if s}, "video": {k: u for k, u in b.value.video.items() if u}, "at": int(time.time() * 1000)}
    row.value = v; audit(db, a.handle, "tours.set", f"{m}: {'on' if b.value.on else 'off'}, steps {sorted(b.value.steps)}, videos {sorted(k for k, u in b.value.video.items() if u)}"); db.commit()
    return admin_get(a, db)
