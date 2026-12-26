"""What stands on the festivals of the calendar (festival_looks.py): nine parts, each with its own switch, all OFF, each needs festivalLooks.

  festivalNotice     one greeting on the phone on the festival's own day, by the person's state: approved words only, one a day at most, never on a quiet day, in quiet hours, or to who wants no festivals
  festivalRemind     staff are told when a day is near and nobody (or only one person) has checked it, or when a quiet day and a festival meet
  festivalPlans      a look staff plan from one minute to another, for all or for a state, a language, or people who are new. Nothing else about anyone is asked
  festivalDistricts  days of one district that staff enter (two people check them); people see them after they chose that district themselves
  festivalRaji       RAJI's first line on the day: the approved greeting, once; each person can switch it off
  festivalMaker      POST /me/festivals/make   words for a post, a carousel, a reel, subtitles or hashtags from RAJI's own writer (rji_content), with the festival as a fact. Never posted by itself
  festivalMotion     how pages open, and the small picture while a list loads, per festival; nothing with less motion
  festivalSite       GET /public/festival      one line, one colour and a small picture for the website's home page
  festivalAdmin      GET /admin/festivals/today the same on the admin's first page
  GET /admin/festivals/more    PUT | POST | DELETE /admin/festivals/plans    POST | DELETE /admin/festivals/local    GET /admin/festivals/checks?id=
Mails stay plain: every mail LoopVib sends is a code, a security word, a bill or an account notice."""
import datetime as dt, logging, re, secrets
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from . import festival_looks as F, models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .india_states import hit
from .kvutil import kv_lock
from .perms import perm
from .ratelimit import ip_limit, write_limit

router = APIRouter(tags=["festival-looks"]); log = logging.getLogger("vibeloop.festivals")
READ, WRITE = perm("config.read"), perm("config.write")
PARTS = ("festivalNotice", "festivalRemind", "festivalPlans", "festivalDistricts", "festivalRaji", "festivalMaker", "festivalMotion", "festivalSite", "festivalAdmin")
for _k in PARTS: BASE["features"].setdefault(_k, False); META[_k] = ("both", "LoopVib15", "normal", [F.KEY])
HOUR = 3_600_000; MOST_LOCAL = 300; NEAR = 10      # days before a festival that staff are told
MOVES = {"petals": "fade_from_bottom", "confetti": "fade_from_bottom", "rain": "slide_from_bottom", "diyas": "fade", "stars": "fade"}      # the ways a page may open in the app's own navigation


# ---------------------------------------------------------------- planned looks, and the days of one district
def _takes(w: dict, p: dict, st: str, user) -> bool:
    lang = p.get("lang") or ((getattr(user, "profile", None) or {}).get("lang") if user else None) or "en"
    return (not w.get("states") or hit(st, w["states"])) and (not w.get("langs") or lang in w["langs"]) and (not w.get("newDays") or bool(user) and (user.created_at or 0) >= M.now_ms() - w["newDays"] * F.DAY)

def planned(v: dict, p: dict, st: str, user, t: int) -> dict | None:
    """The look staff planned for this moment and this person. Of several the narrower one goes first (more is asked of who sees it, then fewer states), then the one that starts later; when it ends the other is there again.
    It needs the same checks as a day (F.ready), and a festival that is stopped, a quiet day and the person's own choice go first."""
    if v.get("stop") or p.get("noFestivals") or p.get("mode") == "original": return None
    now = [w for w in v.get("plans") or [] if w["startAt"] <= t < w["endAt"] and F.ready(w, w["id"]) and w["id"] in (v.get("looked") or ()) and w["id"] not in (v.get("off") or ()) and _takes(w, p, st, user)]
    if not now: return None
    d = dt.datetime.fromtimestamp((t + F.IST) / 1000, dt.timezone.utc).date(); places = [st, *([p["home"]] if p.get("home") else [])]; q = F.quiet(v, places, d)
    if q == "quiet": return None
    for w in sorted(now, key=lambda w: (sum(bool(w.get(k)) for k in ("states", "langs", "newDays")), -len(w.get("states") or ()), w["startAt"], w.get("at", 0)), reverse=True):
        x = F.row(v, w["id"])
        if x.get("calm") or not F.wants(p, x) or p.get("mode") == "india" and x.get("states"): continue
        out = F.payload(v, [{"x": x, "on": d, "n": 0, "own": F.own_day(v, w["id"], places, d), "r": {"hand": True}}], st, d, p.get("lang") or ""); out = out if out["main"] else {k: y for k, y in out.items() if k != "part"}
        return {**out, "startAt": w["startAt"], "endAt": w["endAt"], **({"fall": ""} if q or p.get("mode") == "still" else {})}
    return None

def chosen(v: dict, p: dict, st: str) -> list[dict]:
    """The days two people checked for the district this person chose, in the state they chose it in: two states can have a district of one name."""
    at = p.get("districtState") or p.get("home") or st; return [r for r in v.get("local") or [] if r.get("by2") and p.get("district") in r["districts"] and hit(at, [r["state"]])] if p.get("district") else []

def local(v: dict, p: dict, d: dt.date, st: str = "") -> list[dict]:
    """Today's of them in the shape of F.live: their own id and name, with the colours and drawing of a festival like them. They come after every festival whose own day it is: a district adds, it takes nothing away."""
    return [{"x": {**F.row(v, r["like"]), "id": f"local:{r['k']}", "like": r["like"], "name": r["name"], "local": {}, "parts": {}, "greet": {"en": r["name"]}, "states": [r["state"]], "districts": r["districts"], "community": ""}, "on": d, "n": 0, "r": {"src": ""}, "sort": (False, True, True, 1000, 0, 0, r["k"])}
            for r in chosen(v, p, st) if r["date"] == d.isoformat()]


# ---------------------------------------------------------------- the person
def _on(db: Session, u: M.User | None, k: str) -> bool:
    from .realtime import feature
    return feature(db, u, k) is True

KINDS = {"post": ("caption", "one post for a feed: two or three short, warm sentences"), "carousel": ("caption", "the words of five carousel slides, one line each, numbered 1 to 5, the last one asks a friendly question"),
         "reel": ("script", ""), "subtitles": ("script", ""), "hashtags": ("hashtags", ""), "long": ("script", "")}
LONG, PART_SEC = 600, 120      # a long talk is written part by part: 120 seconds of speech are what one answer of the writer, and one film of the Studio's "Somebody tells it", can hold
def parts_of(sec: int) -> int: return max(1, -(-sec // PART_SEC))
def part_words(n: int, of: int, sec: int) -> str:
    """What the writer is asked for in one part, so that the parts follow each other without saying the same again."""
    does = "greet, say which day it is and what this talk is about" if n == 1 else "say thank you and end with one friendly question to the viewers" if n == of else ("tell how a family gets ready for this day", "tell how the day itself goes, from the morning on", "tell what people like to share with each other on this day")[(n - 2) % 3] + "; where only the speaker can know it, leave a place in [square brackets] for their own story"
    return f"part {n} of {of} of a spoken talk for one person, about {sec} seconds of speech and at most 1300 letters. In this part: {does}. {'' if n == 1 else 'Do not greet again. '}Only the spoken words, no title"
class Make(BaseModel): id: str = Field(max_length=40); kind: str = Field(pattern="^(" + "|".join(KINDS) + ")$"); about: str = Field("", max_length=400); lang: str | None = Field(None, max_length=10); seconds: int = Field(30, ge=5, le=LONG); part: int = Field(1, ge=1, le=LONG // PART_SEC)

def _tag(s: str) -> str: return "#" + re.sub(r"[^0-9A-Za-z]", "", s)

@router.post("/me/festivals/make")
def make(b: Make, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    """A draft for the person to change. RAJI is given the festival's name, day, places and approved greeting, and nothing about the person's faith."""
    from . import rji_content as C
    from .assistant import mask
    from .rji_ai import gate
    if not _on(db, u, "festivalMaker") or not _on(db, u, F.KEY): raise HTTPException(404, "Not available")
    long = b.kind == "long"; many = parts_of(b.seconds) if long else 1
    if b.seconds > 180 and not long: raise HTTPException(422, "Up to 180 seconds. A longer one is written in parts")
    if b.part > many: raise HTTPException(422, f"It has {many} part{'s' if many > 1 else ''}")
    v = F.pack(db); x = F.row(v, b.id) if b.id in F.book()["by"] else None
    if not x or x.get("calm") or x["kind"] == "day": raise HTTPException(404, "No words for this day")
    st = (u.state or "").upper(); day = next((r["date"] for r in F.ahead(v, [st, *(x.get("states") or [])], F.today()) if r["id"] == b.id), None); names = {s[0]: s[1] for s in F.STATES}; about, _ = mask(b.about.strip())
    g = gate(db, u, "chat"); lang = C._lang_for(db, u, about or f"The festival {x['name']}", b.lang); hello = x["greet"]["en"] if lang == "en" else F.shown_words(v, x, lang)      # in another language only the greeting somebody who speaks it approved
    known = [*([dt.date.fromisoformat(day).strftime("%-d %B")] if day else []), *([f"Kept in {', '.join(names.get(s, s) for s in x['states'][:4])}"] if x.get("states") else [])]; first = b.part == 1; facts = [*([hello] if hello and first else []), *known]; kind, how = KINDS[b.kind]
    if long: how = part_words(b.part, many, round(b.seconds / many))
    rule = "" if lang == "en" or not first else f" Use this greeting exactly as written: {hello}." if hello else " Write no greeting and no wish for this festival: nobody has approved one in this language."
    d = C.draft(db, u, g["tier"], kind, f"The festival {x['name']}. Facts: {'; '.join(facts)}.{' The person adds: ' + about if about else ''}{rule}", lang, how=how); text = d["text"]; asked = lang
    if d["source"] == "rules":      # no writer answered: the approved words, not a sentence made of facts. They are English, but for a post with approved words in that language
        ready = {w["lang"]: w["text"] for w in F.words(v, x, st, u.name or "", lang) if w["who"] == "creator"}; lang = lang if b.kind == "post" and hello and lang in ready else "en"; en = x["greet"]["en"]; lines = [en, *known, *([about] if about else []), "How do you keep this day? Tell us below."]
        talk = [*([en, *known, *([about] if about else [])] if b.part == 1 else []), *(["[Say here in your own words what this part is about.]", "[Tell something only you know: a person, a place, a day you remember.]"] if many == 1 or b.part not in (1, many) else ["[Say here what you will talk about.]"] if b.part == 1 else ["[Say here what you want them to remember.]"]), *(["How do you keep this day? Tell us below."] if b.part == many else [])]      # the frame of a talk: nobody's story is made up
        text = {"long": "\n".join(talk), "post": "\n".join([ready.get(lang, en), *([about] if about else [])]), "carousel": "\n".join(f"{i + 1}. {w}" for i, w in enumerate(lines)), "hashtags": " ".join(dict.fromkeys([_tag(x["name"]), _tag(en), *(_tag(names.get(s, s)) for s in x.get("states", [])[:3]), "#LoopVib"]))}.get(b.kind, "\n".join(lines))
    elif lang != "en" and hello and b.kind == "post" and hello not in text: text = f"{hello}\n{text}"
    if long and len(text) >= 1500 and (cut := max(text.rfind(m) for m in ".!?।॥")) > 700: text = text[:cut + 1]      # the writer's answer ends at 1500 letters: at the end of a sentence, not in a word
    if b.kind == "subtitles": text = C._srt([re.sub(r"^\s*\d+[.)]\s*", "", w).strip() for w in text.split("\n") if w.strip()][:14], float(b.seconds))
    F._count(db, b.id, "raji"); db.commit(); left = "lang" if lang != asked else "greeting" if not hello and first and b.kind != "hashtags" else ""      # what is not as they asked: the app says it in their own language
    return {"kind": b.kind, "lang": lang, "text": text, "source": d["source"], "aiMade": True, "left": left, **({"part": b.part, "parts": many, "seconds": round(b.seconds / many)} if long else {}), "note": {"lang": "RAJI could not write in your language just now, so this is English. ", "greeting": "It has no greeting: nobody has approved one in this language yet. Add your own. "}.get(left, "") + "A draft. Change it as you like. Nothing is posted until you post it."}


# ---------------------------------------------------------------- the website and the admin's first page
def light_touch(v: dict, st: str = "") -> dict:
    """One line, one accent colour white can be read on, one small picture. Nothing on a quiet day."""
    d = F.today(); x = None if F.quiet(v, [st], d) else F.person(v, {}, st, d)
    return {"on": True, "id": x["id"], "name": x["name"], "line": x["greet"], "accent": x["theme"]["light"]["main"], "ink": x["theme"]["light"]["onMain"], "pic": x["pic"], "endAt": min(x["endAt"], F.ms(d + dt.timedelta(1)))} if x else {"on": False}

@router.get("/public/festival", dependencies=[Depends(ip_limit("public_festival"))])
def public(resp: Response, db: Session = Depends(get_db)):
    """For the website's home page and the pages about people, business and LoopVib itself (never prices, law, safety, help or sign-in), from the days of all India: nobody's place is asked. Pages about payment, safety, law and sign-in never ask for it."""
    from . import config, config_resolver as R
    resp.headers["Cache-Control"] = "public, max-age=60"      # a minute, as the settings it is read from
    return light_touch(R.meta_cached(db, config.CONFIG_CACHE_TTL_SEC)["fest"]) if _on(db, None, F.KEY) and _on(db, None, "festivalSite") else {"on": False}

@router.get("/admin/festivals/today")
def admin_today(a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    return light_touch(F.pack(db), (a.state or "").upper()) if _on(db, a, F.KEY) and _on(db, a, "festivalAdmin") else {"on": False}


# ---------------------------------------------------------------- the admin
def near(v: dict, d: dt.date, n: int = NEAR) -> list[dict]:
    """What staff still have to do before the next days: days nobody or only one person checked, and quiet days that meet a festival."""
    v = v if "ix" in v else F._by_id(v); out = {}; end = d + dt.timedelta(n); half = {(r["id"], r["date"]) for r in v.get("half") or [] if r.get("by")}
    for f in F.book()["festivals"]:
        if f["scene"] == "none" or f["id"] in (v.get("off") or ()): continue
        x = F.row(v, f["id"])
        for st in x.get("states") or F.book()["langs"]:
            for y in {d.year, end.year}:
                for on, _r in F.guesses(v, x, st, y):
                    if d <= on <= end: k = f"{x['id']}|{on.isoformat()}"; out.setdefault(k, {"key": k, "id": x["id"], "name": x["name"], "date": on.isoformat(), "why": "one" if (x["id"], on.isoformat()) in half or ((v.get("fixed") or {}).get(x["id"]) or {}).get("by") else "none"})
    for c in F.clashes(v, d, n + 1):
        if not c["to"]: out["clash:" + c["key"]] = {"key": "clash:" + c["key"], "id": c["id"], "name": f"{c['name']} and {c['with'][0]['name']}", "date": c["date"], "why": "clash"}
    for r in v.get("local") or []:
        if not r.get("by2") and d.isoformat() <= r["date"] <= end.isoformat(): out["local:" + r["k"]] = {"key": "local:" + r["k"], "id": r["like"], "name": r["name"], "date": r["date"], "why": "one"}
    for w in v.get("plans") or []:
        if (wait := "one" if not F.ready(w, w["id"]) else "look" if w["id"] not in (v.get("looked") or ()) else "") and w["endAt"] > M.now_ms() and (on := dt.datetime.fromtimestamp((w["startAt"] + F.IST) / 1000, dt.timezone.utc).date()) <= end: out["plan:" + w["k"]] = {"key": "plan:" + w["k"], "id": w["id"], "name": f"Planned look {F.book()['by'][w['id']]['name']}", "date": max(on, d).isoformat(), "why": wait}
    return sorted(out.values(), key=lambda r: r["date"])

@router.get("/admin/festivals/more")
def more(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    v = F.pack(db); run = db.get(M.KV, (F.NS, "notice")); return {"plans": [{**w, "ready": F.ready(w, w["id"]), "looked": w["id"] in v["looked"]} for w in v.get("plans") or []], "local": v.get("local") or [], "near": near(v, F.today()), "told": dict(run.value or {}) if run else {}}

class Plan(BaseModel):
    k: str | None = Field(None, max_length=12); id: str = Field(max_length=40); startAt: int; endAt: int; states: list[str] = Field(default_factory=list, max_length=40); langs: list[str] = Field(default_factory=list, max_length=25); newDays: int = Field(0, ge=0, le=60)
class Gone(BaseModel): k: str = Field(max_length=12)

@router.put("/admin/festivals/plans")
def put_plan(b: Plan, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    F._known(b.id); x = F.book()["by"][b.id]
    if x.get("calm") or x["scene"] == "none": raise HTTPException(422, "A quiet day keeps the original look")
    if not b.startAt < b.endAt <= b.startAt + 31 * F.DAY or b.endAt <= M.now_ms(): raise HTTPException(422, "Choose a start and an end after it, at most 31 days later")
    if any(not hit(s, F.book()["langs"]) for s in b.states): raise HTTPException(422, "Unknown state")
    if any(not re.fullmatch(r"[a-z]{2,3}", q) for q in b.langs): raise HTTPException(422, "Unknown language")
    both = {"by2": a.handle, "at2": M.now_ms(), "alone": True} if a.role == "owner" and F.two(b.id) else {}      # a changed plan is checked anew
    w = {**b.model_dump(), **both, "k": b.k or secrets.token_hex(4), "states": sorted({s.upper() for s in b.states}), "by": a.handle, "at": M.now_ms()}
    def change(v):
        rest = [q for q in v.get("plans") or [] if q["k"] != w["k"] and q["endAt"] > M.now_ms() - 30 * F.DAY]
        F.need_look(db, v, b.id)
        if len(rest) >= 40: raise HTTPException(409, "Up to 40 planned looks. Remove one first")
        v["plans"] = sorted([*rest, w], key=lambda q: q["startAt"])
    F._save(db, a, f"planned look: {x['name']}", change); return more(a, db)

@router.post("/admin/festivals/plans")
def check_plan(b: Gone, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """"I checked it too": a look planned for a festival whose day needs two people needs them as well."""
    def change(v):
        w = next((q for q in v.get("plans") or [] if q["k"] == b.k), None)
        if not w: raise HTTPException(404, "This plan is not there any more")
        if w["by"] == a.handle and a.role != "owner": raise HTTPException(422, "Another person has to check it too")
        if not w.get("by2"): w.update({"by2": a.handle, "at2": M.now_ms(), **({"alone": True} if w["by"] == a.handle else {})})
    F._save(db, a, "planned look checked", change); return more(a, db)

@router.delete("/admin/festivals/plans")
def drop_plan(b: Gone, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    F._save(db, a, "planned look taken away", lambda v: v.__setitem__("plans", [q for q in v.get("plans") or [] if q["k"] != b.k])); return more(a, db)

class Local(BaseModel): k: str | None = Field(None, max_length=12); name: str = Field("", max_length=60); like: str = Field("", max_length=40); date: str = Field("", max_length=10); state: str = Field("", max_length=2); districts: list[str] = Field(default_factory=list, max_length=20); source: str = Field("", max_length=300)

@router.post("/admin/festivals/local")
def put_local(b: Local, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """A day of one district: typed by one member of staff, checked by another (`k` alone: "I checked it too"). The owner may do both, which is written down."""
    now = {"by": a.handle, "at": M.now_ms()}; both = {"by2": a.handle, "at2": M.now_ms(), "alone": True} if a.role == "owner" else {}
    if b.k:
        def change(v):
            r = next((q for q in v.get("local") or [] if q["k"] == b.k), None)
            if not r: raise HTTPException(404, "This day is not there any more")
            if r["by"] == a.handle and not both: raise HTTPException(422, "Another person has to check it too")
            if not r.get("by2"): r.update({"by2": a.handle, "at2": M.now_ms(), **({"alone": True} if r["by"] == a.handle else {})})
        F._save(db, a, "a district's day checked", change); return more(a, db)
    d = F._day(b.date); F._known(b.like); x = F.book()["by"][b.like]
    if not d or not F.today() <= d <= F.today() + dt.timedelta(800): raise HTTPException(422, "Choose a real day in the next two years")
    if x.get("calm") or x["scene"] == "none": raise HTTPException(422, "Choose a festival that has a picture")
    if len(b.name.strip()) < 3 or not hit(b.state, F.book()["langs"]) or not (ds := sorted({q.strip()[:60] for q in b.districts if q.strip()})) or len(b.source.strip()) < 4: raise HTTPException(422, "Give the name, the state, the district and where you checked the day")
    r = {"k": secrets.token_hex(4), "name": b.name.strip(), "like": b.like, "date": d.isoformat(), "state": b.state.upper(), "districts": ds, "source": b.source.strip(), **now, **both}
    def add(v):
        now = F.today().isoformat(); rest = [q for q in v.get("local") or [] if q["date"] >= (F.today() - dt.timedelta(60)).isoformat()]; old, new = [q for q in rest if q["date"] < now], [q for q in rest if q["date"] >= now]
        if len(new) >= MOST_LOCAL: raise HTTPException(409, f"Up to {MOST_LOCAL} days ahead. Remove one first")
        v["local"] = sorted([*old, *new, r], key=lambda q: q["date"])[-MOST_LOCAL:]      # only days that are over make room
    F._save(db, a, f"district day {r['name']} {r['date']}", add); return more(a, db)

@router.delete("/admin/festivals/local")
def drop_local(b: Gone, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    F._save(db, a, "a district's day taken away", lambda v: v.__setitem__("local", [q for q in v.get("local") or [] if q["k"] != b.k])); return more(a, db)

@router.get("/admin/festivals/checks")
def checks(id: str = Query(max_length=40), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    """The checks of one festival as [{key, ok, says}], the one shape of media_checks.py: this file's own, and the picture's from there."""
    F._known(id); v = F._by_id(F.pack(db)); x = F.row(v, id); bad = F.problems(v, x, F.today()); out = [{"key": k, "ok": not (p := next((p for p in bad if p["key"] in find), None)), "says": f"{p['what']}. {p['fix']}" if p else yes} for k, find, yes in
        (("day", ("day",), "Its day is checked"), ("colours", ("contrast",), "Every word can be read, by day and by night"), ("effect", ("effect", "calm"), "The effect fits the day"), ("words", ("speaker", "language"), "The words are checked"))]
    try: from . import media_checks as C
    except ImportError: C = None
    if C and id in F.PICS:
        import cv2, numpy as np
        from .social_more import _cutting
        with _cutting: out += [r for r in C.picture_rows(cv2.imdecode(np.frombuffer(F.PICS[id], np.uint8), cv2.IMREAD_COLOR)) if r["key"] in ("light", "sharp")]      # it is small on purpose: only its light and sharpness are looked at
    return {"checks": out}


# ---------------------------------------------------------------- the clock: staff first, then people
def _is(db: Session, u: M.User, k: str) -> bool:
    """Is it on for this person, asked by the clock: nobody used anything, so nothing is counted (realtime.feature counts a use)."""
    from . import config_resolver as R
    from .feature_registry import asked
    ck = ("vl_features", u.id); db.info[ck] = db.info.get(ck) or R.features_of(db, u); return asked(db.info[ck], k) is True

def _says(x, k: str) -> bool:
    """Does a stored setting speak for this switch? A stored "off" does not."""
    if isinstance(x, list): return any(_says(y, k) for y in x)
    if not isinstance(x, dict): return False
    if x.get("feature") == k: return x.get("on") is not False
    return any(y not in (False, None, 0, {}) if q == k else _says(y, k) for q, y in x.items())

def _somewhere(db: Session, k: str) -> bool:
    """Is this switch on for anybody at all: everybody, a layer, a rule, a rollout, a schedule, or people allowed one by one (access lists)? While it is on for nobody the clock reads nobody."""
    from . import config_resolver as R
    from .access import AccessGrant as G
    m = R.meta_cached(db, 60); return BASE["features"].get(k) is True or any(_says(m.get(q), k) for q in ("layers", "rules", "rollouts", "schedules", "where")) or db.scalar(select(G.id).where(G.feature == k, G.revoked_at.is_(None), G.model != "denied", or_(G.end_at.is_(None), G.end_at > M.now_ms())).limit(1)) is not None

def remind(db: Session) -> int:
    """Each open day is told once when it comes within ten days and once more two days before. The existing way: a notice to those who may change it. -1: nobody of them has this switch, so nothing counts as told."""
    from .perms import staff_with
    if not (who := [u for u in staff_with(db, "config.write") if _is(db, u, "festivalRemind")]): return -1
    d = F.today(); todo = near(F.pack(db), d); keys = {x["key"] for x in todo}; r = kv_lock(db, F.NS, "remind"); told = {k: n for k, n in (r.value or {}).items() if k in keys}
    rows = []
    for x in todo:
        step = 2 if (F._day(x["date"]) - d).days <= 2 else 1
        if told.get(x["key"], 0) < step: told[x["key"]] = step; rows.append(x)
    r.value = told
    if rows:
        body = "; ".join(f"{x['name']}, {F._day(x['date']).strftime('%-d %B')}" for x in rows[:6]) + (f" and {len(rows) - 6} more" if len(rows) > 6 else "")
        for u in who: db.add(M.Notice(user_id=u.id, kind="system", title=f"{len(rows)} festival day{'s wait' if len(rows) > 1 else ' waits'} for a check"[:120], body=f"{body}. Until then nothing shows on that day. Open the admin console, Festivals.", route="Notifications"))
    db.commit(); return len(rows)

def _plain(v: dict) -> dict:
    """The calendar without the look staff put on for today by hand: a look is no festival day."""
    return {**v, "hand": None, "h": f"{v['h']}~" if v.get("h") else ""} if v.get("hand") else v

def kept_today(v: dict, d: dt.date) -> bool:
    """Is it any festival's own, confirmed day somewhere in India? If not, the clock looks at nobody."""
    v = _plain(v); return any(o["n"] == 0 and not o["x"].get("calm") for s in F.book()["langs"] for o in F.live(v, s, d))

def greeting(v: dict, p: dict, u: M.User, d: dt.date) -> dict | None:
    """What this person would be told today, or None. Only the festival's own day, only words that were approved."""
    from .push import in_quiet_hours
    s = u.settings or {}; st = (u.state or "").upper()
    if s.get("deletedAt") or u.suspended or (s.get("activity") or {}).get("festival") is False or in_quiet_hours(s, dt.datetime.fromtimestamp(M.now_ms() / 1000, dt.timezone.utc)) or F.quiet(v, [st, *([p["home"]] if p.get("home") else [])], d): return None
    x = F.person(_plain(v), p, st, d)
    if not x or not x["main"] or (was := p.get("told")) and (was["on"] == d.isoformat() or was["id"] == x["id"] and (d - F._day(was["on"])).days < 20): return None
    return {"id": x["id"], "title": x.get("own") or x["greet"], "body": f"{x['name']} · {x['greet']}" if x.get("own") else x["name"]}

def tell(db: Session, most: int = 400) -> int:
    """The next group of people with a phone. Returns how many were looked at; 0: nothing more for now. After everybody was looked at it starts again half an hour later until the evening: for who had quiet hours, and for a day confirmed late.
    Each person is told once. A push follows the notice by itself, through every rule of push.py (limits, pause, focus, the person's own switches)."""
    d = F.today(); v = F.pack(db)
    if not kept_today(v, d): return 0
    r = kv_lock(db, F.NS, "notice"); run = dict(r.value or {})
    if run.get("date") != d.isoformat(): run = {"date": d.isoformat(), "after": "", "sent": 0}
    if run.get("again", 0) > M.now_ms(): db.commit(); return 0
    ids = db.scalars(select(M.PushToken.user_id).where(M.PushToken.user_id > run["after"]).distinct().order_by(M.PushToken.user_id).limit(most)).all()
    for u in db.scalars(select(M.User).where(M.User.id.in_(ids))) if ids else ():
        if not (g := greeting(v, F.mine(db, u.id), u, d)) or not _is(db, u, F.KEY) or not _is(db, u, "festivalNotice") or not _is(db, u, "push"): continue
        row = kv_lock(db, F.ME, u.id); row.value = {**(row.value or {}), "told": {"id": g["id"], "on": d.isoformat()}}
        db.add(M.Notice(user_id=u.id, module="social", kind="festival", title=g["title"][:200], body=g["body"], route="FestivalDays")); run["sent"] += 1
    run.update({"after": ids[-1]} if ids else {"after": "", "done": True, "again": M.now_ms() + HOUR // 2}); r.value = run; db.commit(); return len(ids)

def turn(db: Session) -> None:
    """One look at the clock: staff from 10, people between 9 and 20, India time. The day of a festival that is stopped is not told."""
    h = dt.datetime.fromtimestamp((M.now_ms() + F.IST) / 1000, dt.timezone.utc).hour
    if h >= 10 and _somewhere(db, "festivalRemind"):
        r = db.get(M.KV, (F.NS, "reminded"))
        if (not r or (r.value or {}).get("on") != F.today().isoformat()) and remind(db) >= 0: kv_lock(db, F.NS, "reminded").value = {"on": F.today().isoformat()}; db.commit()
    if 9 <= h < 20 and _somewhere(db, "festivalNotice"):
        for _ in range(50):
            if not tell(db): break
            db.expire_all(); db.info.clear()

def loop(stop) -> None:
    from .db import SessionLocal
    while not stop.wait(600):
        try:
            with SessionLocal() as db: turn(db)
        except Exception: log.exception("festival clock")
