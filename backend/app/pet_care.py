"""Pets, part 1 (owner 15 Dec 2026, preview of 38 screens): feelings, health signs, food and RAJI for a pet that is already in Pet Corner.

Four switches, all OFF, all only while Pet Corner itself is on:
  petMood    the owner gives up to three clues (sound, photo, what is happening); two that agree give a feeling, else "not sure". A diary of the
             feelings the owner confirmed. Nothing listens or looks by itself here, and a guess is always called a guess.
  petHealth  the owner ticks signs; a fixed list says fine / watch / call a vet now. Never a diagnosis.
  petFood    what is fine and what is dangerous, per animal.
  rajiPets   RAJI answers "can my dog eat grapes" and urgent signs from the same lists.
Health and food texts open only after the admin has written down which vet checked them: a switch alone is not enough. "Call a vet now" for an urgent
sign is always said. A food that isn't in the list is said to be not known.
Stored: KV "petcare" / "{owner}:{pet}" = {moods: [...]}; only the owner reads it; goes with the pet and with the account. Health ticks are not stored."""
import re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .addons.routes_addons_b12 import F_PET, B12Pet, get_pet
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

for _k, _needs in (("petMood", []), ("petHealth", []), ("petFood", []), ("rajiPets", ["rji", "raji01"])):
    BASE["features"].setdefault(_k, False); META[_k] = ("rji" if _needs else "glow", "vibeloop10", "normal", _needs)
router = APIRouter(tags=["pets"])
CONFIG = perm("config"); NS, CFG = "petcare", "petcare_admin"; KEEP = 120
MOODS = ("happy", "playful", "calm", "love", "sleepy", "sad", "angry", "afraid", "hungry", "unwell")
# clue -> feeling. Each is what an owner can hear or see; the words shown are the app's.
CLUES = {"sound": {"short_high": "playful", "long_low": "angry", "whine": "sad", "purr": "calm", "long_meow": "hungry", "quiet": "calm"},
         "look": {"ears_up": "playful", "ears_back": "afraid", "tail_wag": "playful", "tail_tucked": "afraid", "eyes_half": "calm", "teeth": "angry", "lying": "sleepy"},
         "now": {"playing": "playful", "food_time": "hungry", "alone": "sad", "stranger": "afraid", "resting": "calm", "bed_time": "sleepy"}}
SIGNS = {"eating": ("Eating and drinking less", "watch"), "tired": ("Very tired", "watch"), "scratching": ("Scratching a lot", "watch"), "vomit": ("Vomiting or loose motion", "watch"), "limping": ("Limping", "watch"),
         "blood": ("Blood in vomit, urine or motion", "vet"), "breath": ("Breathing hard", "vet"), "collapse": ("Falls down or can't get up", "vet"), "fit": ("Shaking fit", "vet"), "urine": ("Can't pass urine", "vet"), "poison": ("Ate something dangerous", "vet")}
URGENT = re.compile(r"\b(breath\w* (hard|fast|badly)|can'?t breathe|not breathing|collaps\w*|seizures?|(has|having|had) (a )?(shaking )?fits?|(can'?t|cannot|not able to) (pee|urinate|pass urine)|poison\w*|unconscious|bleeding)\b", re.I)
ANIMAL = {"dog": r"dogs?|pupp(y|ies)", "cat": r"cats?|kittens?", "bird": r"birds?|parrots?", "rabbit": r"rabbits?", "fish": r"fish", "hamster": r"hamsters?", "horse": r"horses?", "reptile": r"tortoises?|turtles?|lizards?"}
EATS = re.compile(r"\b(eat|eats|ate|eaten|give|gave|feed|fed|food|safe|have|had)\b", re.I)
FOODS = [      # (name, words, {animal: fine | never | little}); an animal that isn't named here is "not known"
    ("Chocolate", "chocolates?|cocoa", {"dog": "never", "cat": "never", "bird": "never", "rabbit": "never"}),
    ("Grapes and raisins", "grapes?|raisins?|kishmish", {"dog": "never", "cat": "never"}),
    ("Onion and garlic", "onions?|garlic", {"dog": "never", "cat": "never", "rabbit": "never", "bird": "never"}),
    ("Sugar-free sweets (xylitol)", "xylitol|sugar ?free", {"dog": "never", "cat": "never"}),
    ("Alcohol", "alcohol|beer|wine|whisky", {"dog": "never", "cat": "never", "bird": "never", "rabbit": "never"}),
    ("Tea and coffee", "tea|coffee", {"dog": "never", "cat": "never", "bird": "never"}),
    ("Avocado", "avocados?|butter fruit", {"bird": "never", "rabbit": "never"}),
    ("Cooked bones", "cooked bones?|chicken bones?", {"dog": "never", "cat": "never"}),
    ("Plain cooked rice", "rice", {"dog": "fine", "cat": "little"}),
    ("Plain cooked chicken, no bones", "chicken", {"dog": "fine", "cat": "fine"}),
    ("Carrot", "carrots?", {"dog": "fine", "rabbit": "little"}),
    ("Milk", "milk", {"dog": "little", "cat": "little"})]
VERDICT = {"fine": "Fine in small amounts.", "little": "Only a little, now and then.", "never": "Dangerous. Don't give it.", "unknown": "I don't know this one. Ask a vet before you give it."}
NOT_VET = "These are general signs, not a diagnosis."
VET_NOW = "Call a vet now. Don't wait to see if it passes."

def _feature(db: Session, u: M.User, key: str) -> bool:
    from .realtime import feature
    from .routes_addons import on
    return bool(on(db, u, F_PET)) and feature(db, u, key) is True

def config(db: Session) -> dict:
    r = db.get(M.KV, (CFG, "config")); v = (r.value if r else None) or {}
    vet = v.get("vet") or None
    return {"vet": vet if vet and vet.get("source") else None, "foods": v.get("foods") or []}      # an older check without a source no longer opens anything

def checked(db: Session) -> dict | None:
    """What people see under a health or food answer: who checked it, when, and the source."""
    v = config(db)["vet"]; return {"by": v["name"], "on": v["on"], "source": v["source"]} if v else None

def foods(db: Session) -> list[tuple]:
    """The admin's own rows come first and win over a built-in row of the same name."""
    own = [(f["name"], "|".join(re.escape(w) for w in f["words"]), f["verdicts"]) for f in config(db)["foods"]]; names = {o[0].lower() for o in own}
    return own + [f for f in FOODS if f[0].lower() not in names]

def parts(db: Session, u: M.User) -> dict:
    vet = bool(config(db)["vet"])
    return {"mood": _feature(db, u, "petMood"), "health": vet and _feature(db, u, "petHealth"), "food": vet and _feature(db, u, "petFood"), "raji": _feature(db, u, "rajiPets")}

def _need(db: Session, u: M.User, part: str) -> None:
    if not parts(db, u)[part]: raise HTTPException(404, "Not available")

def _own(db: Session, u: M.User, pid: str) -> B12Pet:
    p = get_pet(db, pid, u)
    if p.owner_id != u.id: raise HTTPException(403, "Only the owner can open this")
    return p

def understand(clues: dict) -> dict:
    """Two or three clues that point the same way give a feeling. One clue, or clues that disagree, give "not sure"."""
    got = [CLUES[k][v] for k, v in clues.items() if v]; top = max(set(got), key=got.count) if got else None; n = got.count(top) if top else 0
    return {"mood": top if n >= 2 else None, "agree": n if n >= 2 else 0, "of": len(got), "guess": True}

def _moods(db: Session, u: M.User, pid: str) -> list:
    r = db.get(M.KV, (NS, f"{u.id}:{pid}")); return list(((r.value if r else None) or {}).get("moods") or [])

@router.get("/pets/care/{pid}")
def care(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    w = parts(db, u)
    if not any(w.values()): raise HTTPException(404, "Not available")
    p = _own(db, u, pid)
    return {"id": p.id, "name": p.name, "species": p.species, "parts": w, "moods": _moods(db, u, pid) if w["mood"] else [], "clues": {k: list(v) for k, v in CLUES.items()} if w["mood"] else {},
            "signs": [{"id": k, "name": n} for k, (n, _) in SIGNS.items()] if w["health"] else []}

class CluesIn(BaseModel): sound: str | None = Field(None, max_length=20); look: str | None = Field(None, max_length=20); now: str | None = Field(None, max_length=20)
@router.post("/pets/care/{pid}/understand")
def ask_mood(pid: str, b: CluesIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "mood"); _own(db, u, pid); c = b.model_dump()
    if any(v and v not in CLUES[k] for k, v in c.items()): raise HTTPException(422, "Unknown clue")
    if not any(c.values()): raise HTTPException(422, "Choose at least one clue")
    return understand(c)

class MoodIn(BaseModel): mood: Literal[MOODS]
@router.post("/pets/care/{pid}/moods")
def mood_add(pid: str, b: MoodIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    _need(db, u, "mood"); _own(db, u, pid); row = kv_lock(db, NS, f"{u.id}:{pid}")
    row.value = {"moods": [*((row.value or {}).get("moods") or []), {"mood": b.mood, "at": M.now_ms()}][-KEEP:]}; db.commit(); return {"moods": row.value["moods"]}

@router.delete("/pets/care/{pid}/moods")
def moods_clear(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always open, also while the part is off: a person can always delete what they kept."""
    forget_pet(db, u.id, pid); db.commit(); return {"moods": []}

def forget_pet(db: Session, owner: str, pid: str) -> None:
    if r := db.get(M.KV, (NS, f"{owner}:{pid}")): db.delete(r)
    if r := db.get(M.KV, ("petstories", pid)): db.delete(r)
    if r := db.get(M.KV, ("petbook", f"{owner}:{pid}")): db.delete(r)
    if r := db.get(M.KV, ("petopen", pid)): db.delete(r)   # pet_fun: open for playdates / adoption   # pet_fun: visits, spending, birthday, memory   # pet_fun: posts linked to this pet

class SignsIn(BaseModel): signs: list[str] = Field(default_factory=list, max_length=len(SIGNS))
@router.post("/pets/care/{pid}/health")
def health(pid: str, b: SignsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "health"); _own(db, u, pid)
    if any(s not in SIGNS for s in b.signs): raise HTTPException(422, "Unknown sign")
    lv = "vet" if any(SIGNS[s][1] == "vet" for s in b.signs) or len(set(b.signs)) >= 3 else "watch" if b.signs else "fine"
    return {"level": lv, "say": {"vet": VET_NOW, "watch": "Watch closely today. If it goes on or gets worse, ask a vet.", "fine": "No warning sign ticked."}[lv], "note": NOT_VET, "checked": checked(db)}

@router.get("/pets/food")
def food_list(species: str = "dog", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "food"); rank = {"never": 0, "little": 1, "fine": 2}
    return {"species": species, "foods": sorted(({"name": n, "verdict": v[species], "say": VERDICT[v[species]]} for n, _, v in foods(db) if species in v), key=lambda f: rank[f["verdict"]]), "note": "General advice. Your own vet knows your pet best.", "checked": checked(db)}

def pet_answer(db: Session, u: M.User, q: str) -> dict | None:
    """RAJI on pets. An urgent sign always gets "call a vet now"; a food gets the checked list or "I don't know". Anything else is left to the other answers."""
    if not _feature(db, u, "rajiPets") or re.search(r"\b(bit|bite|bites|bitten|scratched me)\b", q, re.I): return None      # a person who was hurt is never sent to a vet
    kinds = [k for k, rx in ANIMAL.items() if re.search(rf"\b({rx})\b", q, re.I)]
    if not kinds and not re.search(r"\bmy pet\b", q, re.I):
        names = {p.name.lower(): p.species for p in db.scalars(select(B12Pet).where(B12Pet.owner_id == u.id).limit(20))}
        kinds = [s for n, s in names.items() if re.search(rf"\b{re.escape(n)}\b", q, re.I)][:1]
        if not kinds: return None
    if URGENT.search(q): return {"kind": "pet", "level": "vet", "say": VET_NOW + " RAJI can't treat an animal.", "open": "PetCorner"}
    if not EATS.search(q): return None
    hits = [f for f in foods(db) if re.search(rf"\b({f[1]})\b", q, re.I)]; hit = hits[0] if hits else None
    if not parts(db, u)["food"] or not kinds: return {"kind": "pet", "say": "I don't have checked food advice for that yet. Please ask a vet.", "open": "PetCorner"} if hit or re.search(r"\beat|feed\b", q, re.I) else None
    k = next((x for x in kinds if x != "fish"), kinds[0])      # "can my cat eat fish": fish is the food there, not the animal
    if not hit and not re.search(r"\b(eat|eats|ate|eaten|feed)\b", q, re.I): return None
    # more than one food named ("chicken bones", "rice with garlic"): the most careful answer counts, never the friendliest
    if hits: hit = min(hits, key=lambda f: ("never", "unknown", "little", "fine").index(f[2].get(k) or "unknown"))
    v = (hit[2].get(k) if hit else None) or "unknown"; ate = re.search(r"\b(ate|eaten|had)\b", q, re.I)
    say = (f"{hit[0]}, for a {k}: " if hit else "") + VERDICT[v] + (" If it was eaten, call a vet now." if v == "never" or (ate and v == "unknown") else "")
    return {"kind": "pet", "verdict": v, "say": say, "open": "PetCorner"}

class FoodIn(BaseModel):
    name: str = Field(min_length=2, max_length=60); words: list[str] = Field(min_length=1, max_length=8)
    verdicts: dict[Literal["dog", "cat", "bird", "fish", "rabbit", "hamster", "reptile", "horse"], Literal["fine", "little", "never"]] = Field(min_length=1)
class CfgIn(BaseModel):
    """Reference book (owner 15 Dec): a health or food text opens only with who checked it, the date and the source."""
    vetSource: str = Field(default="", max_length=200); checkedOn: str = Field(default="", pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    vetName: str = Field(default="", max_length=80); foods: list[FoodIn] = Field(default_factory=list, max_length=200)
def _view(db: Session) -> dict:
    return {**config(db), "builtIn": [{"name": n, "verdicts": v} for n, _, v in FOODS], "signs": [{"name": n, "level": lv} for n, lv in SIGNS.values()], "switches": {k: BASE["features"][k] for k in ("petMood", "petHealth", "petFood", "rajiPets")},
            "note": "Health and food stay closed until you write who checked both lists, the date and the source, even with their switches on. Changing a food asks for the check again."}
@router.get("/admin/pets/care")
def admin_get(db: Session = Depends(get_db), _=Depends(CONFIG)): return _view(db)
@router.put("/admin/pets/care")
def admin_put(b: CfgIn, a: M.User = Depends(CONFIG), db: Session = Depends(get_db)):
    row = kv_lock(db, CFG, "config"); old = row.value or {}; new = [{"name": f.name.strip(), "words": [w.strip().lower() for w in f.words if w.strip()] or [f.name.strip().lower()], "verdicts": dict(f.verdicts)} for f in b.foods]; name = b.vetName.strip(); src = b.vetSource.strip()
    on = b.checkedOn or __import__("datetime").datetime.now(__import__("zoneinfo").ZoneInfo("Asia/Kolkata")).date().isoformat()
    ov = old.get("vet") or {}; same = ov.get("name") == name and ov.get("source") == src
    vet = None if not (name and src) else ov if same and new == (old.get("foods") or []) and (not b.checkedOn or ov.get("on") == on) else {"name": name, "source": src, "on": on, "at": M.now_ms()}
    if vet and new != (old.get("foods") or []) and same and not b.checkedOn: vet = None      # the list changed after the check: a new date is needed
    row.value = {"vet": vet, "foods": new}; audit(db, a.id, "pets.care", f"vet check {'on' if vet else 'off'}, {len(new)} own foods"); db.commit(); return _view(db)


# Pets, part 2 (owner 15 Dec 2026, preview screens "RAJI's pet page" Today, "RAJI by voice" reminders, "Help now"): three more switches, all OFF.
#   petRoutine  the owner's own care list (tablet, walk, food, vaccine, deworming, grooming): every N days or once, "done", and a Notice when due.
#               The owner writes what and when; the app gives no dose or schedule of its own.
#   petWeight   the owner's weight log for the pet, newest first. Numbers only, no judgement on them.
#   petFamily   the owner asks up to five friends to help with ONE pet. Each says yes or no; a helper sees the care list, gets its reminders and
#               marks items done. Never the weight log, the feelings or the settings. The owner takes a helper out, a helper leaves, at any time.
#   petHelp     "Help now": a lost-pet notice the owner writes and shares themselves, and the vet button that opens the map.
# Stored: KV "petplan" / "{owner}:{pet}" = {care: [...], weights: [...]}; only the owner changes it (a helper only marks done); deleted with the pet's care data.
#         KV "petshare" / "{owner}:{pet}:{helper}" = {ok, at}; goes with the pet, and when either person leaves.
for _k in ("petRoutine", "petWeight", "petHelp"):
    BASE["features"].setdefault(_k, False); META[_k] = ("glow", "vibeloop-pets", "normal", [])
BASE["features"].setdefault("petFamily", False); META["petFamily"] = ("glow", "vibeloop-pets", "normal", ["petRoutine"])      # owner 16 Dec: family shares the care of one pet
PLAN = "petplan"; CARE_KINDS = ("tablet", "walk", "food", "vaccine", "deworming", "grooming", "vet", "other"); DAY_MS = 86_400_000; MAX_CARE, MAX_W = 30, 200; SHARE, MAX_HELP = "petshare", 5

def parts2(db: Session, u: M.User) -> dict:
    return {"routine": _feature(db, u, "petRoutine"), "weight": _feature(db, u, "petWeight"), "help": _feature(db, u, "petHelp"), "family": _feature(db, u, "petFamily") and _feature(db, u, "petRoutine")}

def _need2(db: Session, u: M.User, part: str) -> None:
    if not parts2(db, u)[part]: raise HTTPException(404, "Not available")

def _plan(db: Session, u: M.User, pid: str) -> dict:
    r = db.get(M.KV, (PLAN, f"{u.id}:{pid}")); v = (r.value if r else None) or {}; return {"care": list(v.get("care") or []), "weights": list(v.get("weights") or [])}

def _shares(db: Session, owner: str, pid: str) -> list[tuple[str, dict]]:
    start = f"{owner}:{pid}:"; rows = db.scalars(select(M.KV).where(M.KV.ns == SHARE, M.KV.key.startswith(start, autoescape=True)).order_by(M.KV.key)).all()
    return [(r.key[len(start):], r.value or {}) for r in rows]

def _helper(db: Session, p: B12Pet, uid: str) -> dict | None:
    """This person's entry on somebody else's pet: {"ok": False} = asked, True = helps. Nothing while the part is off for either, after a block, or when one is gone."""
    from . import shared_items as SI
    r = db.get(M.KV, (SHARE, f"{p.owner_id}:{p.id}:{uid}")); o, u = db.get(M.User, p.owner_id), db.get(M.User, uid)
    if not r or not SI.here(o) or not SI.here(u) or not SI.between(db, o.id, uid) or not parts2(db, o)["family"] or not parts2(db, u)["family"]: return None
    return r.value or {}

def _people(db: Session, p: B12Pet) -> list[dict]:
    from .leaving import gone_for      # closed, suspended or leaving: not named to the pet's owner
    me = db.get(M.User, p.owner_id); us = [(db.get(M.User, i), v) for i, v in _shares(db, p.owner_id, p.id)]
    return [{"id": x.id, "name": x.name, "ok": v.get("ok") is True} for x, v in us if not gone_for(me, x)]

def _today(care: list, t: int) -> list:
    return sorted((c for c in care if c["next"] <= t + DAY_MS), key=lambda c: c["next"])

@router.get("/pets/plan/{pid}")
def plan(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    w = parts2(db, u)
    if not any(w.values()): raise HTTPException(404, "Not available")
    p = get_pet(db, pid, u)
    if p.owner_id != u.id:      # a helper: the care list only, and before the yes only who asks
        h = _helper(db, p, u.id)
        if h is None: raise HTTPException(403, "Only the owner can open this")
        o = db.get(M.User, p.owner_id); ok = h.get("ok") is True; care = _plan(db, o, pid)["care"] if ok else []
        return {"id": p.id, "name": p.name, "species": p.species, "parts": {"routine": ok, "weight": False, "help": False, "family": False}, "kinds": [], "care": care, "today": _today(care, M.now_ms()), "weights": [],
                "helper": {"ok": ok, "owner": o.name}}
    d = _plan(db, u, pid)
    return {"people": _people(db, p) if w["family"] else [], "id": p.id, "name": p.name, "species": p.species, "parts": w, "kinds": list(CARE_KINDS) if w["routine"] else [],
            "care": d["care"] if w["routine"] else [], "today": _today(d["care"], M.now_ms()) if w["routine"] else [], "weights": d["weights"][::-1] if w["weight"] else []}

class CareIn(BaseModel):
    kind: Literal[CARE_KINDS]; title: str = Field(min_length=1, max_length=60); first: int = Field(gt=0, description="ms of the first time"); every: int = Field(0, ge=0, le=366, description="days; 0 = once")
@router.post("/pets/plan/{pid}/care")
def care_add(pid: str, b: CareIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    _need2(db, u, "routine"); _own(db, u, pid); row = kv_lock(db, PLAN, f"{u.id}:{pid}"); v = dict(row.value or {}); care = list(v.get("care") or [])
    if len(care) >= MAX_CARE: raise HTTPException(422, "Up to 30 care items")
    care.append({"id": __import__("uuid").uuid4().hex[:12], "kind": b.kind, "title": b.title.strip(), "next": b.first, "every": b.every, "last": None, "reminded": None})
    row.value = {**v, "care": care}; db.commit(); return {"care": care}

@router.post("/pets/plan/{pid}/care/{cid}/done")
def care_done(pid: str, cid: str, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    """Done moves it on by its own number of days; a one-time item is removed."""
    _need2(db, u, "routine"); p = get_pet(db, pid, u)
    if p.owner_id != u.id and (_helper(db, p, u.id) or {}).get("ok") is not True: raise HTTPException(403, "Only the owner can open this")
    row = kv_lock(db, PLAN, f"{p.owner_id}:{pid}"); v = __import__("copy").deepcopy(row.value or {}); care = list(v.get("care") or []); t = M.now_ms()
    c = next((x for x in care if x["id"] == cid), None)
    if not c: raise HTTPException(404, "Not found")
    if p.owner_id != u.id:
        from .v2common import chat_notice
        chat_notice(db, p.owner_id, "reminder", f"{p.name}: {c['title']}", f"{u.name} marked this done", "PetPlan", {"id": pid})
    if c["every"]:
        while c["next"] <= t: c["next"] += c["every"] * DAY_MS
        c.update(last=t, reminded=None)
    else: care.remove(c)
    if c["kind"] in ("vaccine", "deworming", "vet"): v["log"] = [*(v.get("log") or []), {"kind": c["kind"], "title": c["title"], "at": t}][-200:]   # pet_fun passport
    row.value = {**v, "care": care}; db.commit(); return {"care": care}

@router.delete("/pets/plan/{pid}/care/{cid}")
def care_del(pid: str, cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always open, also while the part is off: a person can always delete what they kept."""
    _own(db, u, pid); row = kv_lock(db, PLAN, f"{u.id}:{pid}"); v = dict(row.value or {}); care = [x for x in v.get("care") or [] if x["id"] != cid]
    row.value = {**v, "care": care}; db.commit(); return {"care": care}

# ---- family: one pet, a few helpers (petFamily) ----
class HelperIn(BaseModel): userId: str = Field(min_length=1, max_length=40)
@router.post("/pets/plan/{pid}/people")
def helper_ask(pid: str, b: HelperIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    """A friend is asked; nothing is shown to them before their yes."""
    from . import shared_items as SI
    from .v2common import are_friends, chat_notice
    _need2(db, u, "family"); p = _own(db, u, pid); kv_lock(db, PLAN, f"{u.id}:{pid}"); t = db.get(M.User, b.userId); had = _shares(db, u.id, pid)
    if any(i == b.userId for i, _ in had): return {"people": _people(db, p)}
    if not SI.may_invite(db, u, t) or not are_friends(db, u.id, t.id) or not parts2(db, t)["family"]: raise HTTPException(400, "This person can't be asked")
    if len(had) >= MAX_HELP: raise HTTPException(422, f"Up to {MAX_HELP} people for one pet")
    db.add(M.KV(ns=SHARE, key=f"{u.id}:{pid}:{t.id}", value={"ok": False, "at": M.now_ms()})); chat_notice(db, t.id, "reminder", f"{u.name} asks you to help care for {p.name}", "Open to say yes or no", "PetPlan", {"id": pid})
    db.commit(); return {"people": _people(db, p)}

class AnswerIn(BaseModel): yes: bool
@router.post("/pets/plan/{pid}/people/answer")
def helper_answer(pid: str, b: AnswerIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Yes, no, or leaving later. No and leaving always work, also while the part is off."""
    from .v2common import chat_notice
    p = db.get(B12Pet, pid); r = db.get(M.KV, (SHARE, f"{p.owner_id}:{pid}:{u.id}"), with_for_update=True) if p else None
    if not r or (b.yes and _helper(db, p, u.id) is None): raise HTTPException(404, "This isn't there any more")
    if not b.yes: db.delete(r)
    elif not (r.value or {}).get("ok"): r.value = {"ok": True, "at": M.now_ms()}; chat_notice(db, p.owner_id, "reminder", f"{u.name} now helps care for {p.name}", "", "PetPlan", {"id": pid})
    db.commit(); return {"ok": b.yes}

@router.delete("/pets/plan/{pid}/people/{uid}")
def helper_out(pid: str, uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always open, also while the part is off."""
    p = _own(db, u, pid)
    if r := db.get(M.KV, (SHARE, f"{u.id}:{pid}:{uid}")): db.delete(r); db.commit()
    return {"people": _people(db, p)}

class WeightIn(BaseModel): kg: float = Field(gt=0, le=2000); at: int | None = Field(None, gt=0)
@router.post("/pets/plan/{pid}/weights")
def weight_add(pid: str, b: WeightIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    _need2(db, u, "weight"); _own(db, u, pid); row = kv_lock(db, PLAN, f"{u.id}:{pid}"); v = dict(row.value or {})
    ws = sorted([*(v.get("weights") or []), {"kg": round(b.kg, 2), "at": b.at or M.now_ms()}], key=lambda w: w["at"])[-MAX_W:]
    row.value = {**v, "weights": ws}; db.commit(); return {"weights": ws[::-1]}

@router.delete("/pets/plan/{pid}")
def plan_clear(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always open: deletes the care list and the weight log of this pet."""
    _own(db, u, pid); forget_plan(db, u.id, pid); db.commit(); return {"care": [], "weights": []}

class LostIn(BaseModel): seen: str = Field(default="", max_length=120); when: str = Field(default="", max_length=60); contact: str = Field(default="", max_length=80); more: str = Field(default="", max_length=300)
@router.post("/pets/help/{pid}/lost")
def lost_notice(pid: str, b: LostIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The notice text only. Nothing is posted or sent: the owner shares it where they choose, and the contact is what they typed."""
    _need2(db, u, "help"); p = _own(db, u, pid)
    lines = [f"Lost {p.species}: {p.name}", f"Last seen: {b.seen.strip()}" if b.seen.strip() else "", f"When: {b.when.strip()}" if b.when.strip() else "", b.more.strip(), f"Please contact: {b.contact.strip()}" if b.contact.strip() else ""]
    return {"text": "\n".join(x for x in lines if x), "photo": p.media_url}

def forget_plan(db: Session, owner: str, pid: str, people: bool = False) -> None:
    if r := db.get(M.KV, (PLAN, f"{owner}:{pid}")): db.delete(r)
    for i, _ in _shares(db, owner, pid) if people else []: db.delete(db.get(M.KV, (SHARE, f"{owner}:{pid}:{i}")))

def _due_care(v: dict, t: int) -> list: return [c for c in (v or {}).get("care") or [] if c.get("next") and c["next"] <= t and c.get("reminded") != c["next"]]
def remind_due(db: Session) -> int:
    """A Notice for each care item that is due, once per due time, only while the owner's petRoutine is on."""
    import logging
    from .v2common import chat_notice
    from . import shared_items as SI
    n = 0
    for key in SI.with_due(db, PLAN, lambda v: _due_care(v, M.now_ms())):
        try:
            uid, pid = key.split(":", 1); u = db.get(M.User, uid)
            if not SI.here(u) or not _feature(db, u, "petRoutine"): continue
            pet = db.get(B12Pet, pid); row = kv_lock(db, PLAN, key); v = __import__("copy").deepcopy(row.value or {}); care = list(v.get("care") or [])
            if not pet or pet.owner_id != uid: db.rollback(); continue
            told = [uid, *(i for i, _ in _shares(db, uid, pid) if (_helper(db, pet, i) or {}).get("ok") is True)]
            for c in _due_care(v, M.now_ms()):
                for who in told: chat_notice(db, who, "reminder", f"{pet.name}: {c['title']}", "Care reminder", "PetPlan", {"id": pid})
                c["reminded"] = c["next"]; n += 1
            row.value = {**v, "care": care}; db.commit()
        except Exception: db.rollback(); logging.getLogger("vibeloop.pets").exception("a pet's care reminders failed")
    return n
