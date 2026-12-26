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
  GET /admin/festivals/more    PUT | DELETE /admin/festivals/plans    POST | DELETE /admin/festivals/local    GET /admin/festivals/checks?id=
Mails stay plain: every mail LoopVib sends is a code, a security word, a bill or an account notice."""
import datetime as dt, json, logging, re, secrets
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import festival_looks as F, models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .india_states import hit
from .kvutil import kv_lock
from .perms import perm
from .ratelimit import write_limit

router = APIRouter(tags=["festival-looks"]); log = logging.getLogger("vibeloop.festivals")
PARTS = ("festivalNotice", "festivalRemind", "festivalPlans", "festivalDistricts", "festivalRaji", "festivalMaker", "festivalMotion", "festivalSite", "festivalAdmin")
for _k in PARTS: BASE["features"].setdefault(_k, False); META[_k] = ("both", "LoopVib15", "normal", [F.KEY])
HOUR = 3_600_000; NEAR = 10      # days before a festival that staff are told
MOVES = {"petals": "fade_from_bottom", "confetti": "fade_from_bottom", "rain": "slide_from_bottom", "diyas": "fade", "stars": "fade"}      # the ways a page may open in the app's own navigation


# ---------------------------------------------------------------- planned looks, and the days of one district
def _takes(w: dict, p: dict, st: str, user) -> bool:
    lang = p.get("lang") or ((getattr(user, "profile", None) or {}).get("lang") if user else None) or "en"
    return (not w.get("states") or hit(st, w["states"])) and (not w.get("langs") or lang in w["langs"]) and (not w.get("newDays") or bool(user) and (user.created_at or 0) >= M.now_ms() - w["newDays"] * F.DAY)

def planned(v: dict, p: dict, st: str, user, t: int, until: int | None = None) -> dict | None:
    """The look staff planned for this moment and this person; with `until`, the next one that starts before then. A quiet day and the person's own choice go first."""
    if v.get("stop") or p.get("noFestivals") or p.get("mode") == "original": return None
    for w in sorted(v.get("plans") or [], key=lambda w: w["startAt"]):
        if not (t < w["startAt"] < until if until else w["startAt"] <= t < w["endAt"]) or not _takes(w, p, st, user): continue
        at = w["startAt"] if until else t; d = dt.datetime.fromtimestamp((at + F.IST) / 1000, dt.timezone.utc).date(); x = F.row(v, w["id"]); q = F.quiet(v, [st, *([p["home"]] if p.get("home") else [])], d)
        if q == "quiet" or x.get("calm") or not F.wants(p, x) or p.get("mode") == "india" and x.get("states"): continue
        out = F.payload(v, [{"x": x, "on": d, "n": 0, "r": {"hand": True}}], st, d, p.get("lang") or ""); return {**out, "startAt": w["startAt"], "endAt": w["endAt"], **({"fall": ""} if q or p.get("mode") == "still" else {})}
    return None

def local(v: dict, p: dict, d: dt.date) -> list[dict]:
    """The checked days of the district this person chose, in the shape of F.live: their own name, with the colours and drawing of a festival like them."""
    if not p.get("district"): return []
    return [{"x": {**F.row(v, r["like"]), "name": r["name"], "local": {}, "parts": {}, "greet": {"en": r["name"]}, "states": [r["state"]], "districts": r["districts"], "community": ""}, "on": d, "n": 0, "r": {"src": ""}, "sort": (False, True, False, 0, 0, 0, r["k"])}
            for r in v.get("local") or [] if r["date"] == d.isoformat() and p["district"] in r["districts"] and r.get("by2")]


# ---------------------------------------------------------------- the person
def _on(db: Session, u: M.User | None, k: str) -> bool:
    from .realtime import feature
    return feature(db, u, k) is True

KINDS = {"post": ("caption", "one post for a feed: two or three short, warm sentences"), "carousel": ("caption", "the words of five carousel slides, one line each, numbered 1 to 5, the last one asks a friendly question"),
         "reel": ("script", ""), "subtitles": ("script", ""), "hashtags": ("hashtags", "")}
class Make(BaseModel): id: str = Field(max_length=40); kind: str = Field(pattern="^(" + "|".join(KINDS) + ")$"); about: str = Field("", max_length=400); lang: str | None = Field(None, max_length=10); seconds: int = Field(30, ge=5, le=180)

def _tag(s: str) -> str: return "#" + re.sub(r"[^0-9A-Za-z]", "", s)

@router.post("/me/festivals/make")
def make(b: Make, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    """A draft for the person to change. RAJI is given the festival's name, day, places and approved greeting, and nothing about the person's faith."""
    from . import rji_content as C
    from .assistant import mask
    from .rji_ai import gate
    if not _on(db, u, "festivalMaker") or not _on(db, u, F.KEY): raise HTTPException(404, "Not available")
    v = F.pack(db); x = F.row(v, b.id) if b.id in F.book()["by"] else None
    if not x or x.get("calm") or x["kind"] == "day": raise HTTPException(404, "No words for this day")
    st = (u.state or "").upper(); day = next((r["date"] for r in F.ahead(v, [st, *(x.get("states") or [])], F.today()) if r["id"] == b.id), None); names = {s[0]: s[1] for s in F.STATES}; about, _ = mask(b.about.strip())
    facts = [x["greet"]["en"], *([dt.date.fromisoformat(day).strftime("%-d %B")] if day else []), *([f"Kept in {', '.join(names.get(s, s) for s in x['states'][:4])}"] if x.get("states") else [])]
    g = gate(db, u, "chat"); idea = f"The festival {x['name']}. Facts: {'; '.join(facts)}.{' The person adds: ' + about if about else ''}"; lang = C._lang_for(db, u, about or idea, b.lang); kind, how = KINDS[b.kind]
    d = C.draft(db, u, g["tier"], kind, idea, lang, how=how); text = d["text"]
    if d["source"] == "rules":      # no writer answered: the approved words, not a sentence made of facts
        ready = next((w["text"] for w in F.words(v, x, st, u.name or "") if w["who"] == "creator"), x["greet"]["en"]); lines = [facts[0], *facts[1:], *([about] if about else []), "How do you keep this day? Tell us below."]
        text = {"post": "\n".join([ready, *([about] if about else [])]), "carousel": "\n".join(f"{i + 1}. {w}" for i, w in enumerate(lines)), "hashtags": " ".join(dict.fromkeys([_tag(x["name"]), _tag(x["greet"]["en"]), *(_tag(names.get(s, s)) for s in x.get("states", [])[:3]), "#LoopVib"]))}.get(b.kind, "\n".join(lines))
    if b.kind == "subtitles": text = C._srt([re.sub(r"^\s*\d+[.)]\s*", "", w).strip() for w in text.split("\n") if w.strip()][:14], float(b.seconds))
    F._count(db, b.id, "raji"); db.commit()
    return {"kind": b.kind, "lang": lang, "text": text, "source": d["source"], "note": "A draft. Change it as you like. Nothing is posted until you post it."}


# ---------------------------------------------------------------- the website and the admin's first page
def light_touch(db: Session, st: str = "") -> dict:
    """One line, one accent colour white can be read on, one small picture. Nothing on a quiet day."""
    v, d = F.pack(db), F.today(); x = None if F.quiet(v, [st], d) else F.person(v, {}, st, d)
    return {"on": True, "id": x["id"], "name": x["name"], "line": x["greet"], "accent": x["theme"]["light"]["main"], "ink": x["theme"]["light"]["onMain"], "pic": x["pic"], "endAt": min(x["endAt"], F.ms(d + dt.timedelta(1)))} if x else {"on": False}

@router.get("/public/festival")
def public(db: Session = Depends(get_db)):
    """For the website's home page only, from the days of all India: nobody's place is asked. Pages about payment, safety, law and sign-in never ask for it."""
    return light_touch(db) if _on(db, None, F.KEY) and _on(db, None, "festivalSite") else {"on": False}

@router.get("/admin/festivals/today")
def admin_today(a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    return light_touch(db, (a.state or "").upper()) if _on(db, a, F.KEY) and _on(db, a, "festivalAdmin") else {"on": False}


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
    return sorted(out.values(), key=lambda r: r["date"])

@router.get("/admin/festivals/more")
def more(a: M.User = Depends(F.READ), db: Session = Depends(get_db)):
    v = F.pack(db); run = db.get(M.KV, (F.NS, "notice")); return {"plans": v.get("plans") or [], "local": v.get("local") or [], "near": near(v, F.today()), "told": dict(run.value or {}) if run else {}}

class Plan(BaseModel):
    k: str | None = Field(None, max_length=12); id: str = Field(max_length=40); startAt: int; endAt: int; states: list[str] = Field(default_factory=list, max_length=40); langs: list[str] = Field(default_factory=list, max_length=25); newDays: int = Field(0, ge=0, le=60)
class Gone(BaseModel): k: str = Field(max_length=12)

@router.put("/admin/festivals/plans")
def put_plan(b: Plan, a: M.User = Depends(F.WRITE), db: Session = Depends(get_db)):
    F._known(b.id); x = F.book()["by"][b.id]
    if x.get("calm") or x["scene"] == "none": raise HTTPException(422, "A quiet day keeps the original look")
    if not b.startAt < b.endAt <= b.startAt + 31 * F.DAY or b.endAt <= M.now_ms(): raise HTTPException(422, "Choose a start and an end after it, at most 31 days later")
    if any(not hit(s, F.book()["langs"]) for s in b.states): raise HTTPException(422, "Unknown state")
    if any(not re.fullmatch(r"[a-z]{2,3}", q) for q in b.langs): raise HTTPException(422, "Unknown language")
    w = {**b.model_dump(), "k": b.k or secrets.token_hex(4), "states": sorted({s.upper() for s in b.states}), "by": a.handle, "at": M.now_ms()}
    def change(v):
        rest = [q for q in v.get("plans") or [] if q["k"] != w["k"] and q["endAt"] > M.now_ms() - 30 * F.DAY]
        if len(rest) >= 40: raise HTTPException(409, "Up to 40 planned looks. Remove one first")
        v["plans"] = sorted([*rest, w], key=lambda q: q["startAt"])
    F._save(db, a, f"planned look: {x['name']}", change); return more(a, db)

@router.delete("/admin/festivals/plans")
def drop_plan(b: Gone, a: M.User = Depends(F.WRITE), db: Session = Depends(get_db)):
    F._save(db, a, "planned look taken away", lambda v: v.__setitem__("plans", [q for q in v.get("plans") or [] if q["k"] != b.k])); return more(a, db)

class Local(BaseModel): k: str | None = Field(None, max_length=12); name: str = Field("", max_length=60); like: str = Field("", max_length=40); date: str = Field("", max_length=10); state: str = Field("", max_length=2); districts: list[str] = Field(default_factory=list, max_length=20); source: str = Field("", max_length=300)

@router.post("/admin/festivals/local")
def put_local(b: Local, a: M.User = Depends(F.WRITE), db: Session = Depends(get_db)):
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
    F._save(db, a, f"district day {r['name']} {r['date']}", lambda v: v.__setitem__("local", sorted([*(q for q in v.get("local") or [] if q["date"] >= (F.today() - dt.timedelta(60)).isoformat()), r], key=lambda q: q["date"])[-300:])); return more(a, db)

@router.delete("/admin/festivals/local")
def drop_local(b: Gone, a: M.User = Depends(F.WRITE), db: Session = Depends(get_db)):
    F._save(db, a, "a district's day taken away", lambda v: v.__setitem__("local", [q for q in v.get("local") or [] if q["k"] != b.k])); return more(a, db)

@router.get("/admin/festivals/checks")
def checks(id: str = Query(max_length=40), a: M.User = Depends(F.READ), db: Session = Depends(get_db)):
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
def _somewhere(db: Session, k: str) -> bool:
    """Is this switch on for anybody at all? While it is off everywhere the clock reads nobody."""
    from . import config_resolver as R
    m = R.meta_cached(db, 60); return BASE["features"].get(k) is True or any(k in json.dumps(m.get(q) or {}, default=str) for q in ("layers", "rules", "rollouts", "schedules"))

def remind(db: Session) -> int:
    """Each open day is told once when it comes within ten days and once more two days before. The existing way: a notice to those who may change it."""
    from .perms import staff_with
    d = F.today(); r = kv_lock(db, F.NS, "remind"); told = {k: n for k, n in (r.value or {}).items() if k.split("|")[-1][:10] >= d.isoformat() or k.startswith("local:")}
    rows = []
    for x in near(F.pack(db), d):
        step = 2 if (F._day(x["date"]) - d).days <= 2 else 1
        if told.get(x["key"], 0) < step: told[x["key"]] = step; rows.append(x)
    r.value = told
    if rows:
        body = "; ".join(f"{x['name']}, {F._day(x['date']).strftime('%-d %B')}" for x in rows[:6]) + (f" and {len(rows) - 6} more" if len(rows) > 6 else "")
        for u in staff_with(db, "config.write"):
            if _on(db, u, "festivalRemind"): db.add(M.Notice(user_id=u.id, kind="system", title=f"{len(rows)} festival day{'s wait' if len(rows) > 1 else ' waits'} for a check"[:120], body=f"{body}. Until then nothing shows on that day. Open the admin console, Festivals.", route="Notifications"))
    db.commit(); return len(rows)

def greeting(v: dict, p: dict, u: M.User, d: dt.date) -> dict | None:
    """What this person would be told today, or None. Only the festival's own day, only words that were approved."""
    from .push import in_quiet_hours
    s = u.settings or {}; st = (u.state or "").upper()
    if s.get("deletedAt") or u.suspended or (s.get("activity") or {}).get("festival") is False or in_quiet_hours(s, dt.datetime.fromtimestamp(M.now_ms() / 1000, dt.timezone.utc)) or F.quiet(v, [st, *([p["home"]] if p.get("home") else [])], d): return None
    x = F.person(v, p, st, d)
    if not x or not x["main"] or (was := p.get("told")) and (was["on"] == d.isoformat() or was["id"] == x["id"] and (d - F._day(was["on"])).days < 20): return None
    return {"id": x["id"], "title": x.get("own") or x["greet"], "body": f"{x['name']} · {x['greet']}" if x.get("own") else x["name"]}

def tell(db: Session, most: int = 400) -> int:
    """The next group of people with a phone. Returns how many were looked at; 0: all of today are done. A push follows the notice by itself, through every rule of push.py (limits, pause, focus, the person's own switches)."""
    d = F.today(); r = kv_lock(db, F.NS, "notice"); run = dict(r.value or {})
    if run.get("date") != d.isoformat(): run = {"date": d.isoformat(), "after": "", "sent": 0}
    if run.get("done"): db.commit(); return 0
    ids = db.scalars(select(M.PushToken.user_id).where(M.PushToken.user_id > run["after"]).distinct().order_by(M.PushToken.user_id).limit(most)).all(); v = F.pack(db)
    for u in db.scalars(select(M.User).where(M.User.id.in_(ids))) if ids else ():
        if not _on(db, u, "festivalNotice") or not _on(db, u, "push"): continue
        if g := greeting(v, F.mine(db, u.id), u, d):
            row = kv_lock(db, F.ME, u.id); row.value = {**(row.value or {}), "told": {"id": g["id"], "on": d.isoformat()}}
            db.add(M.Notice(user_id=u.id, module="social", kind="festival", title=g["title"][:200], body=g["body"], route="FestivalDays")); run["sent"] += 1
    run.update({"after": ids[-1]} if ids else {"done": True}); r.value = run; db.commit(); return len(ids)

def turn(db: Session) -> None:
    """One look at the clock: staff from 10, people between 9 and 20, India time. The day of a festival that is stopped is not told."""
    h = dt.datetime.fromtimestamp((M.now_ms() + F.IST) / 1000, dt.timezone.utc).hour
    if h >= 10 and _somewhere(db, "festivalRemind"):
        r = db.get(M.KV, (F.NS, "reminded"))
        if not r or (r.value or {}).get("on") != F.today().isoformat(): remind(db); kv_lock(db, F.NS, "reminded").value = {"on": F.today().isoformat()}; db.commit()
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
