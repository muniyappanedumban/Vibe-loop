"""EM-06 / EM-08 · Help centre: support hours with live availability, help search, popular topics, views, helpful votes,
unanswered searches, categories, related articles and actions, welcome message. Extends support_help (targeted help +
verified contacts, HGV2-06) and the CMS pages; KV only, no new tables.

Support hours (KV support/hours; IST by default)
  {timezone, default: {days, open, close}, departments|langs|states|cities: {key: {days, open, close}},
   holidays: [{date, name, kind: public|festival}], special: [{date, open, close, note}], closure: {from, to, message},
   emergency: {available, note}, ai: {available}, limitedDays: [...], responseHours: {default, departments: {}}}
  GET /support/availability?department&lang&state&city
      → status available | limited | closed | holiday | temporarily_closed, opens/closes today, next opening, AI help,
        emergency, estimated response time, maintenance (from the app-config kill/maintenance flag)
  GET/PUT /admin/support/hours (content perm, audited)
Help content
  GET  /support/help/home?…context            welcome, categories → articles, popular, availability
  GET  /support/help/search?q=&…context        title / summary / body / FAQ answers; misses are counted (no user ids)
  GET  /support/help/popular?…context
  POST /support/help/{slug}/vote {helpful}     once per person; can change their mind
  Views are counted when an article is opened (support_help.help_one). Article extras (category, related, actions)
  live in KV help/meta:<slug>; categories and the welcome message are KV too.
  GET/PUT /admin/help/categories · /admin/help/welcome · /admin/help/{slug}/meta ;  GET /admin/help/stats"""
import datetime as dt
import re
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit, current_user
from .perms import perm

from .ratelimit import ip_limit as _ip_limit   # security O3
router = APIRouter()
STAFF = perm("content")
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
HHMM = r"^([01]\d|2[0-3]):[0-5]\d$"
DEFAULT_HOURS = {"timezone": "Asia/Kolkata", "default": {"days": ["mon", "tue", "wed", "thu", "fri", "sat"], "open": "09:00", "close": "18:00"},
                 "departments": {}, "langs": {}, "states": {}, "cities": {}, "holidays": [], "special": [], "closure": None,
                 "emergency": {"available": True, "note": "If you're in danger, call 112."}, "ai": {"available": False}, "limitedDays": [],
                 "responseHours": {"default": 24, "departments": {}}}


def _kv(db: Session, ns: str, key: str, default):
    r = db.get(M.KV, (ns, key)); return (r.value if r else None) or default

def _bump(db: Session, ns: str, key: str, field: str, by: int = 1):
    """Atomic counter in KV (a JSON object of counters); never breaks the request."""
    try:
        with db.begin_nested():
            db.execute(text("""INSERT INTO kv (ns, key, value) VALUES (:ns, :k, CAST(:v AS JSON))
                ON CONFLICT (ns, key) DO UPDATE SET value = CAST((COALESCE(kv.value::jsonb, '{}'::jsonb) || jsonb_build_object(CAST(:f AS TEXT), COALESCE((kv.value->>CAST(:f AS TEXT))::bigint, 0) + CAST(:by AS BIGINT))) AS JSON)"""),
                       {"ns": ns, "k": key[:80], "v": f'{{"{field}": {by}}}', "f": field, "by": by})
    except Exception:
        pass


# ---------------- hours + availability ----------------
class Slot(BaseModel):
    days: list[str] = Field(default_factory=list); open: str = Field(pattern=HHMM); close: str = Field(pattern=HHMM)

def _check_slot(s: dict, where: str):
    Slot(**s)
    if any(d not in DAYS for d in s.get("days", [])): raise HTTPException(400, f"{where}: days are {', '.join(DAYS)}")
    if s["close"] <= s["open"]: raise HTTPException(400, f"{where}: closing time must be after opening time")

def hours(db: Session) -> dict: return {**DEFAULT_HOURS, **_kv(db, "support", "hours", {})}

def availability(db: Session, department: str | None = None, lang: str | None = None, state: str | None = None, city: str | None = None, now: dt.datetime | None = None) -> dict:
    h = hours(db); tz = ZoneInfo(h["timezone"]); now = (now or dt.datetime.now(dt.timezone.utc)).astimezone(tz)
    slot = (h["departments"].get(department or "") or h["cities"].get((city or "").lower()) or h["states"].get((state or "").upper())
            or h["langs"].get((lang or "").lower()) or h["default"])
    today, day = now.strftime("%Y-%m-%d"), DAYS[now.weekday()]
    resp = (h["responseHours"].get("departments") or {}).get(department or "", h["responseHours"].get("default", 24))
    base = {"timezone": h["timezone"], "now": now.isoformat(timespec="minutes"), "ai": bool(h["ai"].get("available")), "emergency": h["emergency"],
            "estimatedResponseHours": resp, "maintenance": _maintenance(db)}
    c = h.get("closure")
    if c and c.get("from", "") <= today <= c.get("to", ""): return {**base, "status": "temporarily_closed", "message": c.get("message") or "Support is temporarily closed", "nextOpen": _next_open(h, slot, now)}
    hol = next((x for x in h["holidays"] if x.get("date") == today), None)
    if hol: return {**base, "status": "holiday", "message": f"Closed for {hol.get('name', 'a holiday')}", "nextOpen": _next_open(h, slot, now)}
    sp = next((x for x in h["special"] if x.get("date") == today), None)
    o, cl = (sp["open"], sp["close"]) if sp else (slot["open"], slot["close"]) if day in slot.get("days", []) else (None, None)
    hm = now.strftime("%H:%M")
    if o and o <= hm < cl:
        return {**base, "status": "limited" if day in h.get("limitedDays", []) else "available", "opens": o, "closes": cl, **({"message": sp.get("note")} if sp and sp.get("note") else {})}
    return {**base, "status": "closed", "opens": o, "closes": cl, "nextOpen": _next_open(h, slot, now)}

def _next_open(h: dict, slot: dict, now: dt.datetime) -> str | None:
    hol = {x.get("date") for x in h["holidays"]}; c = h.get("closure") or {}
    for i in range(0, 15):
        d = now + dt.timedelta(days=i); ds = d.strftime("%Y-%m-%d")
        if ds in hol or (c and c.get("from", "") <= ds <= c.get("to", "")): continue
        sp = next((x for x in h["special"] if x.get("date") == ds), None)
        o = sp["open"] if sp else slot["open"] if DAYS[d.weekday()] in slot.get("days", []) else None
        if o and (i > 0 or now.strftime("%H:%M") < o): return f"{ds}T{o}"
    return None

def _maintenance(db: Session) -> bool:
    from .config_resolver import resolve
    return bool((resolve(db, None).get("access") or {}).get("maintenance"))      # the switch the access gate and the status page use

@router.get("/support/availability")
def get_availability(department: str | None = Query(None, max_length=30), lang: str | None = Query(None, max_length=5),
                     state: str | None = Query(None, max_length=4), city: str | None = Query(None, max_length=60), db: Session = Depends(get_db)):
    return availability(db, department, lang, state, city)

@router.get("/admin/support/hours")
def get_hours(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return hours(db)

@router.put("/admin/support/hours")
def put_hours(b: dict, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    h = {**hours(db), **{k: v for k, v in b.items() if k in DEFAULT_HOURS}}
    if set(b) - set(DEFAULT_HOURS): raise HTTPException(400, f"Unknown keys: {', '.join(sorted(set(b) - set(DEFAULT_HOURS)))}")
    try: ZoneInfo(h["timezone"])
    except Exception: raise HTTPException(400, "Unknown time zone")
    _check_slot(h["default"], "default")
    for g in ("departments", "langs", "states", "cities"):
        for k, s in (h[g] or {}).items(): _check_slot(s, f"{g}.{k}")
    for x in h["holidays"]:
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", str(x.get("date", ""))): raise HTTPException(400, "holidays: {date: YYYY-MM-DD, name, kind}")
    for x in h["special"]:
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", str(x.get("date", ""))): raise HTTPException(400, "special: {date, open, close}")
        _check_slot({"days": [], "open": x.get("open", ""), "close": x.get("close", "")}, f"special {x.get('date')}")
    db.merge(M.KV(ns="support", key="hours", value=h)); audit(db, a.handle, "support.hours", ",".join(sorted(b))); db.commit(); return h


# ---------------- help content ----------------
MAX_MISS_KEYS = 500
SCRUB = re.compile(r"\S{1,64}@\S{1,253}|@[\w.]{1,64}|\d[\d\s-]{3,30}\d|\d{4}")

def miss_words(db: Session, q: str) -> str:
    """What staff may see of a missed question (vibeloop2 MED): emails, @IDs, links and every word with a digit gone; only plain words of
    letters (2 to 20 long), at most 6 of them. Nothing left: "-". (Only words our help already uses would show nothing at all: any such word
    finds an article, so it is never a miss.)"""
    ws = [w for w in _norm(SCRUB.sub(" ", re.sub(r"https?://\S{1,2000}", " ", (q or "")[:500]))).split() if 2 <= len(w) <= 20 and not any(c.isdigit() for c in w) and w.isalpha()]
    return " ".join(ws[:6])[:80] or "-"

def record_miss(db: Session, q: str):
    """One counter row per month; at most MAX_MISS_KEYS different texts, after that only "-" grows (any number of addresses can ask)."""
    m = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m"); k = miss_words(db, q)
    if k != "-" and k not in (row := _kv(db, "helpMisses", m, {})) and len(row) >= MAX_MISS_KEYS: k = "-"
    _bump(db, "helpMisses", m, k)

def _norm(q: str) -> str: return " ".join(re.findall(r"\w+", (q or "").lower()))[:80]

def _ctx(module, platform, mode, lang, state, district, appVersion):
    from .support_help import _ctx as c
    return c(module, platform, mode, lang, state, district, appVersion)

def _articles(db: Session, c) -> list[dict]:
    from .support_help import resolve
    return resolve(db, c)

def counts(db: Session, slug: str) -> dict: return _kv(db, "helpStats", slug, {})

def article_meta(db: Session, slug: str) -> dict: return _kv(db, "help", f"meta:{slug}", {})

def _card(db: Session, a: dict) -> dict:
    c = counts(db, a["slug"]); m = article_meta(db, a["slug"])
    return {"slug": a["slug"], "title": a["title"], "summary": a.get("summary", ""), "kind": a["kind"], "category": m.get("category"),
            "views": c.get("views", 0), "helpful": c.get("helpful", 0), "unhelpful": c.get("unhelpful", 0)}

def _cards(db: Session, arts: list[dict]) -> list[dict]:
    from .kv_once import ahead
    ahead(db, "helpStats", [a["slug"] for a in arts]); ahead(db, "help", [f"meta:{a['slug']}" for a in arts]); return [_card(db, a) for a in arts]      # two questions, not two for each article

C = dict(module=Query(None, pattern="^(glow|hush)$"), platform=Query(None, max_length=10), mode=Query(None, max_length=14), lang=Query(None, max_length=8),
         state=Query(None, max_length=4), district=Query(None, max_length=60), appVersion=Query(None, max_length=20))

FILLER = frozenset("a an and are be can could do does for from have how i in is it me my need of on or our please should that the this to want was we what when where which who why will with would you your loopvib app".split())

def ranked(articles: list[dict], q: str, share: float = 0) -> list[dict]:
    """Best first. An English word counts from the start of a word ("pass" finds "password", "i" finds nothing inside "this"); small words count only when there is nothing else.
    `share`: how much of the question a page must have, for an answer and not a list to look through."""
    words = _norm(q).split(); words = [w for w in dict.fromkeys(words) if w not in FILLER] or words
    has = lambda w, t: bool(re.search(r"\b" + re.escape(w), t)) if w.isascii() else w in t
    hits = []
    for a in articles:
        title, rest = a["title"].lower(), " ".join([a.get("summary", ""), a.get("body", ""), *[f"{i.get('q', '')} {i.get('a', '')}" for i in (a.get("items") or [])]]).lower()
        t, r = [w for w in words if has(w, title)], [w for w in words if has(w, rest)]
        if (t or r) and len({*t, *r}) >= share * len(words): hits.append((3 * len(t) + len(r), a))
    hits.sort(key=lambda x: (-x[0], x[1]["title"])); return [a for _, a in hits]

@router.get("/support/help/search", dependencies=[Depends(_ip_limit("help_search"))])
def search(q: str = Query(..., min_length=2, max_length=80), module: str | None = C["module"], platform: str | None = C["platform"], mode: str | None = C["mode"],
           lang: str | None = C["lang"], state: str | None = C["state"], district: str | None = C["district"], appVersion: str | None = C["appVersion"], db: Session = Depends(get_db)):
    hits = ranked(_articles(db, _ctx(module, platform, mode, lang, state, district, appVersion)), q)
    if not hits: record_miss(db, q)
    db.commit()
    return {"q": q, "items": _cards(db, hits[:20]), "contactSupport": not hits}

@router.get("/support/help/popular")
def popular(module: str | None = C["module"], platform: str | None = C["platform"], mode: str | None = C["mode"], lang: str | None = C["lang"],
            state: str | None = C["state"], district: str | None = C["district"], appVersion: str | None = C["appVersion"], db: Session = Depends(get_db)):
    cards = _cards(db, _articles(db, _ctx(module, platform, mode, lang, state, district, appVersion)))
    return sorted([x for x in cards if x["views"]], key=lambda x: -x["views"])[:10]

@router.get("/support/help/home")
def home(module: str | None = C["module"], platform: str | None = C["platform"], mode: str | None = C["mode"], lang: str | None = C["lang"],
         state: str | None = C["state"], district: str | None = C["district"], appVersion: str | None = C["appVersion"], db: Session = Depends(get_db)):
    cards = _cards(db, _articles(db, _ctx(module, platform, mode, lang, state, district, appVersion)))
    cats = _kv(db, "help", "categories", {"items": []})["items"]
    w = _kv(db, "help", "welcome", {})
    by = {c["id"]: [x for x in cards if x["category"] == c["id"]] for c in cats}
    return {"welcome": (w.get(lang or "en") or w.get("en")) if w else None,
            "categories": [{"id": c["id"], "name": (c.get("names") or {}).get(lang or "en") or c["name"], "icon": c.get("icon"), "articles": by[c["id"]]} for c in cats if by[c["id"]]],
            "other": [x for x in cards if not x["category"] or x["category"] not in by],
            "popular": sorted([x for x in cards if x["views"]], key=lambda x: -x["views"])[:5], "availability": availability(db, lang=lang, state=state)}

class VoteIn(BaseModel): helpful: bool

@router.post("/support/help/{slug}/vote")
def vote(slug: str, b: VoteIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(M.Page, slug)
    if not p or not p.published: raise HTTPException(404, "Not found")
    key = f"vote:{slug}:{u.id}"[:80]; prev = db.get(M.KV, ("helpVotes", key))
    old = (prev.value or {}).get("helpful") if prev else None
    if old == b.helpful: return counts(db, slug)
    if old is not None: _bump(db, "helpStats", slug, "helpful" if old else "unhelpful", -1)
    _bump(db, "helpStats", slug, "helpful" if b.helpful else "unhelpful")
    db.merge(M.KV(ns="helpVotes", key=key, value={"helpful": b.helpful})); db.commit(); return counts(db, slug)

def count_view(db: Session, slug: str): _bump(db, "helpStats", slug, "views")


# ---------------- admin ----------------
class Cat(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9_-]{2,30}$"); name: str = Field(min_length=2, max_length=60)
    names: dict[str, str] = Field(default_factory=dict, max_length=13); icon: str = Field(default="", max_length=30)
    feature: str | None = Field(default=None, max_length=40)   # R62: its articles show only while this switch is on (learn_centre.gated)

@router.get("/admin/help/categories")
def get_cats(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return _kv(db, "help", "categories", {"items": []})["items"]

@router.put("/admin/help/categories")
def put_cats(items: list[Cat], a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if len(items) > 40 or len({c.id for c in items}) != len(items): raise HTTPException(400, "Up to 40 categories, unique ids (order = display order)")
    db.merge(M.KV(ns="help", key="categories", value={"items": [c.model_dump() for c in items]}))
    audit(db, a.handle, "help.categories", ",".join(c.id for c in items)); db.commit(); return get_cats(a, db)

@router.get("/admin/help/welcome")
def get_welcome(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return _kv(db, "help", "welcome", {})

@router.put("/admin/help/welcome")
def put_welcome(b: dict[str, str], a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if "en" not in b or any(len(v) > 300 or len(k) > 5 for k, v in b.items()): raise HTTPException(400, "{lang: text ≤ 300}; English required")
    db.merge(M.KV(ns="help", key="welcome", value=b)); audit(db, a.handle, "help.welcome", ",".join(b)); db.commit(); return b

class Action(BaseModel): label: str = Field(min_length=2, max_length=40); route: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9]{1,39}$")
class Media(BaseModel):  # EM-08-005: images / short videos shown inside an article (uploaded through /media first)
    url: str = Field(pattern=r"^/media/[A-Za-z0-9_-]{4,40}\.[a-z0-9]{2,5}$"); alt: str = Field(min_length=3, max_length=200)
    caption: str = Field(default="", max_length=200); afterParagraph: int = Field(default=0, ge=0, le=200)
class MetaIn(BaseModel):
    category: str | None = Field(default=None, max_length=30); related: list[str] = Field(default_factory=list, max_length=8)
    actions: list[Action] = Field(default_factory=list, max_length=4); media: list[Media] = Field(default_factory=list, max_length=8)

@router.put("/admin/help/{slug}/meta")
def put_meta(slug: str, b: MetaIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if not db.get(M.Page, slug): raise HTTPException(404, "Page not found")
    if b.category and b.category not in {c["id"] for c in _kv(db, "help", "categories", {"items": []})["items"]}: raise HTTPException(400, "Unknown category")
    if any(not db.get(M.Page, r) or r == slug for r in b.related): raise HTTPException(400, "Related articles must be other existing pages")
    for m in b.media:
        f = db.get(M.MediaFile, m.url.split("/")[-1].split(".")[0])
        if not f or f.kind not in ("image", "video") or f.scan_status != "clean": raise HTTPException(400, f"{m.url}: must be an uploaded, scanned image or video")
        if f.kind == "video" and (f.duration_sec or 0) > 120: raise HTTPException(400, f"{m.url}: help videos are at most 2 minutes")
        from .media_publish import publish
        publish(db, f, a.id)  # shown to everyone with the article
    from .routes_pages import safe_md
    safe_md(*[t for m in b.media for t in (m.alt, m.caption)])
    db.merge(M.KV(ns="help", key=f"meta:{slug}", value=b.model_dump())); audit(db, a.handle, "help.meta", slug); db.commit(); return b.model_dump()

@router.get("/admin/help/stats")
def stats(month: str | None = Query(None, pattern=r"^\d{4}-\d{2}$"), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    rows = {r.key: r.value or {} for r in db.scalars(select(M.KV).where(M.KV.ns == "helpStats"))}
    pages = {p.slug: p.title for p in db.scalars(select(M.Page).where(M.Page.slug.in_(list(rows) or [""])))}
    m = month or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m")
    misses = _kv(db, "helpMisses", m, {})
    return {"articles": sorted([{"slug": s, "title": pages.get(s), **v} for s, v in rows.items()], key=lambda x: -x.get("views", 0)),
            "unansweredSearches": sorted([{"q": q, "n": n} for q, n in misses.items()], key=lambda x: -x["n"])[:50], "month": m}
