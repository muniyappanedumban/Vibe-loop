"""Pets, part 3 (owner 15 Dec preview of 38 screens; the gaps after pet_care): sound library, stickers with words, magic looks.

Switches, all OFF, all only while Pet Corner (and the part they extend) is on:
  petSounds     sound library (home / wild) the admin fills with sound links; empty until the admin adds them. Playing a sound is the owner's tap.
  petStickers   word stickers per feeling ("Feed me!", "Nap time"); admin can add or replace the words.
  petMagic      the names of the photo looks the camera already has, picked for pets; the look itself runs on the phone (lensFx).
  petStories   the owner links their own posts and stories to a pet; the pet page lists them. Anyone opening a post still goes through the
               normal post check, so a private post stays private. Unlinking is always allowed.
  petPassport  vaccines, deworming and vet visits the owner marked done in the care list, as a card with a link code to show a vet.
  petVisits    the owner's own notes of each vet visit, newest first; RAJI shows the first line of each as the short note.
  petSpend     the owner's spending on the pet (food, vet, grooming, toys, other), with month totals.
  petBirthday  the pet's birthday: days to go and caption ideas for the party card.
  petMemory    a quiet page to remember a pet that has passed; the owner writes the words.
  petSitterSheet  a care sheet for a sitter from the care list, to share by the owner's tap.
Admin: GET/PUT /admin/pets/fun (sounds, stickers)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .security import audit, current_user
from . import pet_care as PC
from .addons.routes_addons_b12 import B12Pet

for _k, _d in (("petSounds", []), ("petStickers", []), ("petMagic", []), ("petStories", []), ("petPassport", ["petRoutine"]), ("petVisits", []), ("petSpend", []), ("petBirthday", []), ("petMemory", []), ("petSitterSheet", ["petRoutine"])):
    BASE["features"].setdefault(_k, False); META[_k] = ("glow", "vibeloop10", "normal", _d)
router = APIRouter(tags=["pets"])
CFG = "petfun_admin"
STICKERS = {"happy": ["Best day ever", "So happy"], "playful": ["Play with me!", "Ball time"], "calm": ["Chill mode"], "love": ["Love you"],
            "sleepy": ["Nap time", "Do not disturb"], "hungry": ["Feed me!", "Snack please"], "sad": ["Miss you"], "afraid": ["Hold me"]}
MAGIC = ["warm", "sparkle", "festival", "vintage", "blush", "movie", "portraitblur"]   # keys of the camera lenses (Lens.tsx, lensFx.ts)

def _on(db: Session, u: M.User, key: str) -> bool:
    return PC._feature(db, u, key)

def _need(db, u, key):
    if not _on(db, u, key): raise HTTPException(404, "Not available")

def cfg(db: Session) -> dict:
    r = db.get(M.KV, ("config", CFG)); return dict((r.value if r else None) or {})

@router.get("/pets/fun/sounds")
def sounds(kind: str = "home", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "petSounds")
    return {"kind": kind, "sounds": [s for s in cfg(db).get("sounds", []) if s.get("kind") == kind]}

@router.get("/pets/fun/stickers")
def stickers(mood: str | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "petStickers"); s = {**STICKERS, **(cfg(db).get("stickers") or {})}
    return {"stickers": {mood: s.get(mood, [])} if mood else s}

@router.get("/pets/fun/magic")
def magic(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "petMagic"); return {"looks": MAGIC}

class Sound(BaseModel):
    name: str = Field(min_length=1, max_length=40); kind: str = Field(pattern="^(home|wild)$"); url: str = Field(pattern=r"^https://", max_length=400)
class FunIn(BaseModel):
    sounds: list[Sound] | None = Field(None, max_length=200); stickers: dict[str, list[str]] | None = None

@router.get("/admin/pets/fun")
def admin_get(db: Session = Depends(get_db), _=Depends(perm("config.read"))): return {"defaults": STICKERS, **cfg(db)}

@router.put("/admin/pets/fun")
def admin_put(b: FunIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    row = kv_lock(db, "config", CFG); v = dict(row.value or {})
    if b.sounds is not None: v["sounds"] = [s.model_dump() for s in b.sounds]
    if b.stickers is not None: v["stickers"] = {k: [w[:30] for w in ws[:10]] for k, ws in b.stickers.items() if k in PC.MOODS}
    row.value = v; audit(db, a.id, "pets.fun", f"{len(v.get('sounds', []))} sounds"); db.commit(); return v


NS_ST = "petstories"; MAX_ST = 300

def _ids(db: Session, pid: str) -> list[str]:
    r = db.get(M.KV, (NS_ST, pid)); return list(((r.value if r else None) or {}).get("posts") or [])

@router.get("/pets/fun/{pid}/posts")
def pet_posts(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "petStories")
    if not db.get(B12Pet, pid): raise HTTPException(404, "Not found")
    return {"posts": _ids(db, pid)[::-1]}   # newest first; the phone opens each through the normal post route

class LinkIn(BaseModel):
    post: str = Field(min_length=1, max_length=64)

@router.post("/pets/fun/{pid}/posts")
def link_post(pid: str, b: LinkIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "petStories"); PC._own(db, u, pid); post = db.get(M.Post, b.post)
    if not post or post.author_id != u.id: raise HTTPException(404, "Post not found")
    row = kv_lock(db, NS_ST, pid); ids = [i for i in _ids(db, pid) if i != b.post] + [b.post]
    row.value = {"posts": ids[-MAX_ST:]}; db.commit(); return {"posts": row.value["posts"][::-1]}

@router.delete("/pets/fun/{pid}/posts/{post}")
def unlink_post(pid: str, post: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    PC._own(db, u, pid); row = kv_lock(db, NS_ST, pid); row.value = {"posts": [i for i in _ids(db, pid) if i != post]}; db.commit(); return {"posts": row.value["posts"][::-1]}


BOOK = "petbook"; SPEND_KINDS = ("food", "vet", "grooming", "toys", "other")
def _book(db: Session, u: M.User, pid: str) -> dict:
    r = db.get(M.KV, (BOOK, f"{u.id}:{pid}")); return dict((r.value if r else None) or {})
def _put(db: Session, u: M.User, pid: str, **kw) -> dict:
    row = kv_lock(db, BOOK, f"{u.id}:{pid}"); row.value = {**(row.value or {}), **kw}; db.commit(); return row.value
def _plan(db: Session, u: M.User, pid: str) -> dict:
    r = db.get(M.KV, (PC.PLAN, f"{u.id}:{pid}")); return dict((r.value if r else None) or {})

@router.get("/pets/fun/{pid}/passport")
def passport(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "petPassport"); p = PC._own(db, u, pid); v = _plan(db, u, pid)
    due = [{"kind": c["kind"], "title": c["title"], "next": c["next"]} for c in v.get("care") or [] if c["kind"] in ("vaccine", "deworming")]
    import hashlib
    code = hashlib.sha256(f"{p.id}:{len(v.get('log') or [])}".encode()).hexdigest()[:8].upper()
    return {"name": p.name, "species": p.species, "done": (v.get("log") or [])[::-1], "due": sorted(due, key=lambda x: x["next"]), "code": code, "note": "From what you marked done. Not a vet certificate."}

class VisitIn(BaseModel): at: int = Field(gt=0); text: str = Field(min_length=1, max_length=2000)
@router.get("/pets/fun/{pid}/visits")
def visits(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "petVisits"); PC._own(db, u, pid); vs = _book(db, u, pid).get("visits") or []
    return {"visits": [{**x, "short": x["text"].split("\n")[0].split(". ")[0][:120]} for x in sorted(vs, key=lambda x: -x["at"])]}
@router.post("/pets/fun/{pid}/visits")
def visit_add(pid: str, b: VisitIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "petVisits"); PC._own(db, u, pid); vs = (_book(db, u, pid).get("visits") or [])[-199:]
    import uuid
    _put(db, u, pid, visits=[*vs, {"id": uuid.uuid4().hex[:10], "at": b.at, "text": b.text.strip()}]); return visits(pid, u, db)
@router.delete("/pets/fun/{pid}/visits/{vid}")
def visit_del(pid: str, vid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    PC._own(db, u, pid); _put(db, u, pid, visits=[x for x in _book(db, u, pid).get("visits") or [] if x["id"] != vid]); return {"ok": True}

class SpendIn(BaseModel): kind: str = Field(pattern="^(food|vet|grooming|toys|other)$"); paise: int = Field(gt=0, le=100_000_000); at: int = Field(gt=0); note: str = Field("", max_length=80)
def month_totals(rows: list) -> list[dict]:
    import datetime as dt
    ist = dt.timezone(dt.timedelta(hours=5, minutes=30)); out: dict = {}
    for r in rows:
        m = dt.datetime.fromtimestamp(r["at"] / 1000, ist).strftime("%Y-%m"); o = out.setdefault(m, {"month": m, "total": 0, "by": {}})
        o["total"] += r["paise"]; o["by"][r["kind"]] = o["by"].get(r["kind"], 0) + r["paise"]
    return sorted(out.values(), key=lambda x: x["month"], reverse=True)
@router.get("/pets/fun/{pid}/spend")
def spend(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "petSpend"); PC._own(db, u, pid); rows = _book(db, u, pid).get("spend") or []
    return {"rows": sorted(rows, key=lambda x: -x["at"])[:100], "months": month_totals(rows), "kinds": list(SPEND_KINDS)}
@router.post("/pets/fun/{pid}/spend")
def spend_add(pid: str, b: SpendIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "petSpend"); PC._own(db, u, pid); import uuid
    _put(db, u, pid, spend=[*(_book(db, u, pid).get("spend") or [])[-999:], {"id": uuid.uuid4().hex[:10], **b.model_dump()}]); return spend(pid, u, db)
@router.delete("/pets/fun/{pid}/spend/{sid}")
def spend_del(pid: str, sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    PC._own(db, u, pid); _put(db, u, pid, spend=[x for x in _book(db, u, pid).get("spend") or [] if x["id"] != sid]); return {"ok": True}

class BdayIn(BaseModel): month: int = Field(ge=1, le=12); day: int = Field(ge=1, le=31)
CAPTIONS = ["Happy birthday, {n}!", "{n} is one year more wonderful", "Party time for {n}", "Cake for me, {n}?"]
def days_to(month: int, day: int, now_ms: int) -> int:
    import datetime as dt
    ist = dt.timezone(dt.timedelta(hours=5, minutes=30)); today = dt.datetime.fromtimestamp(now_ms / 1000, ist).date()
    for y in (today.year, today.year + 1, today.year + 2):
        try: d = dt.date(y, month, day)
        except ValueError: d = dt.date(y, month, 28)          # 29 Feb in a normal year
        if d >= today: return (d - today).days
    return 0
@router.get("/pets/fun/{pid}/birthday")
def birthday(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "petBirthday"); p = PC._own(db, u, pid); b = _book(db, u, pid).get("birthday")
    return {"birthday": b, "daysTo": days_to(b["month"], b["day"], M.now_ms()) if b else None, "captions": [c.replace("{n}", p.name) for c in CAPTIONS]}
@router.put("/pets/fun/{pid}/birthday")
def birthday_set(pid: str, b: BdayIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "petBirthday"); PC._own(db, u, pid); _put(db, u, pid, birthday=b.model_dump()); return birthday(pid, u, db)

class MemoryIn(BaseModel): words: str = Field("", max_length=1000); on: bool = True
@router.get("/pets/fun/{pid}/memory")
def memory(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "petMemory"); p = PC._own(db, u, pid); return {"name": p.name, "photo": p.media_url, "memory": _book(db, u, pid).get("memory")}
@router.put("/pets/fun/{pid}/memory")
def memory_set(pid: str, b: MemoryIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "petMemory"); PC._own(db, u, pid); _put(db, u, pid, memory={"words": b.words.strip(), "at": M.now_ms()} if b.on else None); return memory(pid, u, db)

@router.get("/pets/fun/{pid}/sitter")
def sitter(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "petSitterSheet"); p = PC._own(db, u, pid); care = _plan(db, u, pid).get("care") or []
    lines = [f"Care sheet for {p.name} ({p.species})"] + [f"- {c['title']}" + (f" (every {c['every']} days)" if c["every"] else "") for c in care]
    return {"text": "\n".join(lines + ["", "In an emergency call a vet first, then me."]), "items": len(care)}


# ---- playdates, adoption, diet (owner's yes 21 Dec; each its own switch, OFF) ----
for _k, _d in (("petPlaydates", []), ("petAdoption", []), ("petDiet", ["petFood"])):
    BASE["features"].setdefault(_k, False); META[_k] = ("glow", "vibeloop10", "normal", _d)
OPEN = "petopen"   # KV <pid> = {playdate: {city, note, at}, adopt: {city, note, at}}; the owner opens and closes it; removed with the pet
KINDS_OPEN = {"playdate": "petPlaydates", "adopt": "petAdoption"}

class OpenIn(BaseModel): city: str = Field(min_length=2, max_length=40); note: str = Field("", max_length=200); on: bool = True

@router.put("/pets/fun/{pid}/open/{kind}")
def open_set(pid: str, kind: str, b: OpenIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if kind not in KINDS_OPEN: raise HTTPException(404, "Not found")
    p = PC._own(db, u, pid)
    if b.on: _need(db, u, KINDS_OPEN[kind])      # closing is always allowed
    row = kv_lock(db, OPEN, p.id); v = dict(row.value or {})
    if b.on: v[kind] = {"city": b.city.strip().title(), "note": b.note.strip(), "at": M.now_ms(), "owner": u.id, "species": p.species}
    else: v.pop(kind, None)
    row.value = v; db.commit(); return {"open": {k: x for k, x in v.items() if k in KINDS_OPEN}}

@router.get("/pets/fun/board/{kind}")
def board(kind: str, city: str, species: str | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Pets whose owners opened them for a playdate or for adoption, in one city. Blocked people are left out both ways."""
    if kind not in KINDS_OPEN: raise HTTPException(404, "Not found")
    _need(db, u, KINDS_OPEN[kind])
    from sqlalchemy import select
    from .v2common import blocked_between
    c = city.strip().title(); out = []
    rows = db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == OPEN, M.KV.value[kind]["city"].as_string() == c).limit(200)).all()
    for pid, v in rows:
        x = (v or {}).get(kind) or {}
        if species and x.get("species") != species: continue
        if x.get("owner") == u.id or blocked_between(db, u.id, x.get("owner")): continue
        p = db.get(B12Pet, pid)
        if p: out.append({"id": p.id, "name": p.name, "species": p.species, "photo": p.media_url, "note": x.get("note"), "at": x.get("at")})
    return {"pets": sorted(out, key=lambda r: -(r["at"] or 0))[:100], "say": "Meet in a public place. LoopVib does not check pets or owners." if kind == "playdate" else "Meet the family first. LoopVib does not check pets or owners, and no money is asked here."}

DIET_NOTE = "General amounts for a healthy adult pet. Puppies, kittens, old, pregnant or ill pets: ask a vet."
@router.get("/pets/fun/{pid}/diet")
def diet(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Daily food amount from the admin's table (species, weight band -> grams a day), shown only after a named vet checked it (pet_care's check)."""
    _need(db, u, "petDiet"); p = PC._own(db, u, pid); chk = PC.checked(db)
    if not chk: return {"ready": False, "say": "Food amounts open after a vet has checked them."}
    ws = ((_plan(db, u, pid).get("weights")) or [])
    kg = float(ws[-1]["kg"]) if ws and isinstance(ws[-1], dict) and ws[-1].get("kg") else None   # newest is last
    table = [r for r in (cfg(db).get("diet") or []) if r.get("species") == p.species]
    row = next((r for r in table if kg is not None and r["fromKg"] <= kg < r["toKg"]), None)
    return {"ready": True, "kg": kg, "grams": row["grams"] if row else None, "meals": row.get("meals", 2) if row else None, "say": DIET_NOTE if row else "Add your pet's weight in the weight log to see an amount.", "checked": chk}

class DietRow(BaseModel): species: str = Field(max_length=12); fromKg: float = Field(ge=0, le=200); toKg: float = Field(gt=0, le=200); grams: int = Field(gt=0, le=5000); meals: int = Field(2, ge=1, le=6)
class DietIn(BaseModel): rows: list[DietRow] = Field(max_length=200)

@router.get("/admin/pets/diet")
def admin_diet_now(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)): return {"diet": cfg(db).get("diet") or []}      # the panel's card "How much a pet eats"

@router.put("/admin/pets/diet")
def admin_diet(b: DietIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    row = kv_lock(db, "config", CFG); v = dict(row.value or {}); v["diet"] = [r.model_dump() for r in b.rows if r.toKg > r.fromKg]; row.value = v
    audit(db, a.id, "pets.diet", f"{len(v['diet'])} rows"); db.commit(); return {"diet": v["diet"]}
