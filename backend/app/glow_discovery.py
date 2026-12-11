"""V2 feature registry (owner 28 Nov, .coord/OWNER_SPEC_V2_FEATURE_REGISTRY.md), Glow discovery rows built here (vlq #349).

F002 glow.discovery.timebox → features.timeBox (OFF by default)
  GET /discovery/timebox?minutes=10   a FINITE list of public Drops/Flicks that fits the chosen time (video length, or
                                      `photoSec` per photo/thought), best first; never more than maxItems. OFF → 403 and
                                      the app keeps the standard feed.
F001 glow.discovery.mood → features.moodDiscovery (OFF by default)
  GET /discovery/moods                 the admin's mood labels (on, ordered by weight); OFF → 403, the app shows normal Drift
  GET /discovery/mood?key=Happy        FINITE list (maxItems) of visible public posts tagged with that mood (post.mood or #tag)
F006 glow.pulse → features.loopPulse (OFF by default)
  GET /discovery/pulse?state=TN        public Drops by authors in that state (default: mine), ranked by DISTINCT valid
                                       commenters in the window; held comments, the author's own, and accounts newer than
                                       N days don't count; below minCommenters a Drop isn't shown (no fake activity).
F009 glow.moments → features.momentCards (OFF by default)
  POST /posts/{id}/moment {startSec, endSec?}   a Moment Card: a timestamp link to a public video Drop (anyone), or an
                                                excerpt start–end (only the Drop's author when authorOnlyExcerpts, ≤ maxExcerptSec).
                                                Nothing is copied: the card plays the original from startSec. OFF → no new cards;
                                                links already shared keep working (they're just ?t= on the original).
F010 glow.digest → features.dailyDigest (OFF by default; opt-in per person)
  GET/PUT /me/digest {on, hour (IST, one of the admin hours), categories}   opt in / out
  GET /me/digest/today         after the chosen hour: a FINITE list (maxItems) of the last 24 h's public Drops in my
                               categories, once a day; before the hour or when OFF → {ready:false}
  POST /admin/glow/digest/run  (config) sends the "Your digest is ready" notice to everyone due now — for a scheduler;
                               nothing is sent when the switch is OFF (unsent digests are simply not produced).
F013 glow.focus → features.focusViewing (OFF by default)
  The viewer's own "Focus" toggle hides the optional panels the admin lists (counts, sound chip, product tags, reaction
  strip; "sponsored" only if the admin adds it). GET /discovery/options returns {focus: [panels]} when ON.
F015 glow.reset → features.discoveryReset (OFF by default; only hides the optional shortcut)
  POST /me/discovery/reset {scope}    history (learned signals stop counting) | interests (picked interests cleared) |
                                      notInterested (hidden posts/authors restored) | all. Only scopes the admin allows.
                                      The statutory route DELETE /me/recommendation-history keeps working when OFF.
Admin (config perm): GET/PUT /admin/glow/discovery  {timebox: {durations, customMaxMin, maxItems, photoSec}, reset: {scopes}}
Stored in KV glow/discovery — no migration.
"""
from typing import Literal
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .perms import perm
from .glow_limits import lim

router = APIRouter(tags=["glow-discovery"])
STAFF = perm("config")
SCOPES = ("history", "interests", "notInterested")
MOODS = [{"key": k, "label": k, "emoji": e, "category": c, "weight": w, "on": True} for k, e, c, w in
         [("Happy", "😊", "feel", 50), ("Funny", "😂", "feel", 45), ("Inspiring", "✨", "grow", 40), ("Relaxing", "🌿", "calm", 35), ("Emotional", "💗", "feel", 30)]]
PULSE_DEFAULTS = {"windowHours": 48, "minCommenters": 3, "maxItems": 20, "excludeHeld": True, "excludeNewAccountsDays": 3}
FOCUS_PANELS = ("counts", "sound", "products", "reactionsStrip", "sponsored")
DEFAULTS = {"digest": {"hours": [7, 8, 9, 18, 20, 21], "maxItems": 10, "categories": ["Food", "Travel", "Comedy", "Music", "Tech", "Sports", "Art", "Education"]}, "moments": {"maxExcerptSec": 30, "authorOnlyExcerpts": True}, "pulse": PULSE_DEFAULTS, "focus": {"panels": ["counts", "sound", "products", "reactionsStrip"]}, "mood": {"moods": MOODS, "maxItems": 40},
            "timebox": {"durations": [5, 10, 20], "customMaxMin": 60, "maxItems": 30, "photoSec": 8},
            "reset": {"scopes": list(SCOPES)}}
WINDOW_DAYS = 14
EMOJI_MAX = 10   # code points: one emoji incl. ZWJ sequences (family, flags); refused above, never cut (vibeloop3 LOW)


def _emoji(v) -> str:
    e = str(v or "")
    if len(e) > EMOJI_MAX: raise HTTPException(400, f"A mood's emoji is one emoji (at most {EMOJI_MAX} code points)")
    return e


def settings(db: Session) -> dict:
    r = db.get(M.KV, ("glow", "discovery")); v = (r.value if r else None) or {}
    return {k: {**d, **(v.get(k) or {})} for k, d in DEFAULTS.items()}


def feature(db: Session, u: M.User | None, key: str) -> bool:
    from .realtime import feature as f
    return f(db, u, key)

def _on(on: bool):   # callers pass feature(db, u, "<literal>") so test_switches_closed can read the name
    if not on: raise HTTPException(403, "Not enabled")


def _media_secs(db: Session, posts: list[M.Post], photo_sec: int) -> dict[str, float]:
    ids = {p.id: (p.media_url or "").split("/")[-1].split(".")[0] for p in posts if p.media_kind == "video" and p.media_url}
    durs = dict(db.execute(select(M.MediaFile.id, M.MediaFile.duration_sec).where(M.MediaFile.id.in_(set(ids.values())))).all()) if ids else {}
    return {p.id: float(durs.get(ids.get(p.id, ""), 0) or 0) or (30.0 if p.id in ids else photo_sec) for p in posts}


def mood_names(db: Session) -> list[dict]:
    """The moods staff left on, in their order. /app-config sends them too: people give a Drop one of these (AD7), whether or not mood discovery is on."""
    from .cache import cache
    return cache.get_or_set("glow:moods", 30, lambda: _mood_names(db))      # every app asks for /app-config

def _mood_names(db: Session) -> list[dict]:
    ms = sorted((m for m in settings(db)["mood"]["moods"] if m.get("on", True)), key=lambda m: -int(m.get("weight", 0)))
    return [{k: m.get(k) for k in ("key", "label", "emoji", "category")} for m in ms]

@router.get("/discovery/moods")
def moods(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(feature(db, u, "moodDiscovery"))
    return mood_names(db)

@router.get("/discovery/mood")
def mood_list(key: str = Query(..., min_length=1, max_length=30), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A short curated page of one mood, ranked by views and shares. The paged search of the same mood is /search/mood (colour_search),
    with the same mood list and the same rule (the mood or its #mood tag)."""
    _on(feature(db, u, "moodDiscovery")); cfg = settings(db)["mood"]
    m = next((x for x in cfg["moods"] if x["key"].lower() == key.lower() and x.get("on", True)), None)
    if not m: raise HTTPException(404, "Unknown mood")
    from sqlalchemy import func, or_, String
    from .glow_visible import Viewer
    from .serial import posts_json
    V = Viewer(db, u); since = M.now_ms() - 30 * 86_400_000; k = m["key"].lower()
    cands = db.scalars(select(M.Post).where(M.Post.hidden.is_(False), M.Post.audience == "public", M.Post.publish_at.is_(None), M.Post.at >= since, V.authors(M.Post.author_id),
                                            or_(func.lower(M.Post.mood) == k, func.lower(func.cast(M.Post.tags, String)).contains(f'"#{k}"')))
                       .order_by((M.Post.views + M.Post.shares * 5).desc(), M.Post.at.desc()).limit(300)).all()
    out = [p for p in cands if V.suggest(p)][: int(cfg["maxItems"])]
    return {"mood": {k2: m.get(k2) for k2 in ("key", "label", "emoji")}, "finite": True, "count": len(out), "items": posts_json(db, out, u)}

@router.get("/discovery/pulse")
def pulse(state: str | None = Query(None, pattern=r"^[A-Za-z]{2,3}$"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(feature(db, u, "loopPulse")); cfg = settings(db)["pulse"]; st = (state or u.state or "").upper()
    if not st: raise HTTPException(400, "Pick a state")
    from sqlalchemy import func, distinct
    from .glow_visible import Viewer
    from .serial import posts_json
    V = Viewer(db, u); now = M.now_ms(); since = now - int(cfg["windowHours"]) * 3_600_000; young = now - int(cfg["excludeNewAccountsDays"]) * 86_400_000
    C, P, U = M.Comment, M.Post, M.User
    au = M.User.__table__.alias("au2")
    q = (select(C.post_id, func.count(distinct(C.by)).label("n")).select_from(C).join(P, P.id == C.post_id).join(U, U.id == C.by).join(au, au.c.id == P.author_id)
         .where(C.at >= since, C.by != P.author_id, P.hidden.is_(False), P.audience == "public", P.publish_at.is_(None), U.suspended.is_(False), U.created_at <= young, V.authors(P.author_id), func.upper(au.c.state) == st))
    if cfg["excludeHeld"]: q = q.where(C.held.is_(False))
    rows = db.execute(q.group_by(C.post_id).having(func.count(distinct(C.by)) >= int(cfg["minCommenters"])).order_by(func.count(distinct(C.by)).desc()).limit(int(cfg["maxItems"]) * 2)).all()
    n = dict(rows); posts = [p for p in (db.get(P, pid) for pid, _ in rows) if p and V.suggest(p)][: int(cfg["maxItems"])]
    items = posts_json(db, posts, u)
    for it in items: it["pulse"] = {"commenters": n.get(it["id"], 0)}
    return {"state": st, "windowHours": cfg["windowHours"], "finite": True, "items": items}

class MomentIn(BaseModel):
    startSec: float = Field(ge=0, le=86_400, allow_inf_nan=False); endSec: float | None = Field(default=None, ge=0, le=86_400, allow_inf_nan=False)   # sweep: NaN/inf were a 500

@router.post("/posts/{pid}/moment")
def moment(pid: str, b: MomentIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(feature(db, u, "momentCards")); cfg = settings(db)["moments"]
    from .glow_visible import Viewer
    p = db.get(M.Post, pid)
    if not p or p.audience != "public" or not Viewer(db, u).post(p): raise HTTPException(404, "Drop not found")
    if p.media_kind != "video": raise HTTPException(400, "Moment Cards are for video Drops")
    mf = db.get(M.MediaFile, (p.media_url or "").split("/")[-1].split(".")[0]); dur = float(mf.duration_sec) if mf and mf.duration_sec else None
    if b.startSec < 0 or (dur and b.startSec >= dur): raise HTTPException(400, "Start is outside the video")
    out = {"postId": p.id, "startSec": round(b.startSec, 1), "endSec": None, "kind": "timestamp"}
    if b.endSec is not None:
        if cfg["authorOnlyExcerpts"] and p.author_id != u.id: raise HTTPException(403, "Only the creator can make excerpts — share a timestamp instead")
        if not 0 < b.endSec - b.startSec <= cfg["maxExcerptSec"] or (dur and b.endSec > dur + 0.5): raise HTTPException(400, f"Excerpts are up to {cfg['maxExcerptSec']} seconds inside the video")
        out.update(endSec=round(b.endSec, 1), kind="excerpt")
    q = f"t={out['startSec']:g}" + (f"&end={out['endSec']:g}" if out["endSec"] else "")
    out["appLink"] = f"vibeloop://open/PostDetail?id={p.id}&{q}"; out["webPath"] = f"/p/{p.id}?{q}"
    audit(db, u.handle, "moment.card", f"{p.id} {q}"); db.commit(); return out

def _ist_hour() -> int:
    import datetime as dt
    return (dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)).hour

def _digest_prefs(u: M.User) -> dict:
    d = (u.settings or {}).get("digest"); d = d if isinstance(d, dict) else {}   # one unreadable value must not stop everybody's run
    h, cats = d.get("hour"), d.get("categories")
    return {"on": d.get("on") is True, "hour": h if type(h) is int and 0 <= h <= 23 else 8, "categories": [c for c in cats if isinstance(c, str)][:10] if isinstance(cats, list) else [],
            **({"lastSent": d["lastSent"]} if isinstance(d.get("lastSent"), str) else {})}

class DigestIn(BaseModel):
    on: bool; hour: int | None = None; categories: list[str] | None = None

@router.get("/me/digest")
def get_digest(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(feature(db, u, "dailyDigest")); cfg = settings(db)["digest"]
    return {**_digest_prefs(u), "hours": cfg["hours"], "allCategories": cfg["categories"]}

@router.put("/me/digest")
def put_digest(b: DigestIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(feature(db, u, "dailyDigest"))
    from .private_account import fresh_settings; fresh_settings(db, u)   # settings are one JSON written whole: read them anew first
    cfg = settings(db)["digest"]; cur = _digest_prefs(u)
    if b.hour is not None:
        if b.hour not in cfg["hours"]: raise HTTPException(400, f"Pick one of {cfg['hours']} (India time)")
        cur["hour"] = b.hour
    if b.categories is not None:
        if any(c not in cfg["categories"] for c in b.categories) or len(b.categories) > 10: raise HTTPException(400, f"Categories: {', '.join(cfg['categories'])}")
        cur["categories"] = b.categories
    cur["on"] = b.on; u.settings = {**(u.settings or {}), "digest": cur}; db.commit()
    return {**cur, "hours": cfg["hours"], "allCategories": cfg["categories"]}

@router.get("/me/digest/today")
def digest_today(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    pr = _digest_prefs(u)
    if not feature(db, u, "dailyDigest") or not pr["on"] or _ist_hour() < int(pr["hour"]): return {"ready": False, "items": []}
    cfg = settings(db)["digest"]
    from sqlalchemy import func
    from .glow_visible import Viewer
    from .serial import posts_json
    q = select(M.Post).where(M.Post.hidden.is_(False), M.Post.audience == "public", M.Post.publish_at.is_(None), M.Post.at >= M.now_ms() - 86_400_000, M.Post.author_id != u.id, (V := Viewer(db, u)).authors(M.Post.author_id))
    if pr["categories"]: q = q.where(func.lower(M.Post.interest).in_([c.lower() for c in pr["categories"]]))
    ps = [p for p in db.scalars(q.order_by((M.Post.views + M.Post.shares * 5).desc()).limit(200)) if V.suggest(p)][: int(cfg["maxItems"])]
    return {"ready": True, "finite": True, "items": posts_json(db, ps, u)}

DIGEST_PAGE = 2000


def _digest_page(db: Session, after: str) -> list:
    """Who turned the digest on, one page by id, asked in SQL (PG says "true", SQLite 1). Each person's settings are read again under the
    lock (fresh_settings) before anything is written."""
    return db.scalars(select(M.User).where(M.User.suspended.is_(False), M.User.settings["digest"]["on"].as_string().in_(("true", "1")), M.User.id > after)
                      .order_by(M.User.id).limit(DIGEST_PAGE)).all()


@router.post("/admin/glow/digest/run")
def digest_run(after: str = Query("", max_length=40), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Scale: only people who turned the digest on (asked in SQL), in pages of DIGEST_PAGE by id; call again with ?after=<next> until next is null."""
    from .realtime import feature
    import datetime as dt
    from .private_account import fresh_settings
    h = _ist_hour(); today = (dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d"); sent = 0
    page = _digest_page(db, after)
    for u in page:
        pr = _digest_prefs(u)
        if not pr["on"] or int(pr["hour"]) != h or pr.get("lastSent") == today or not feature(db, u, "dailyDigest"): continue
        try: fresh_settings(db, u, staff=True)   # read anew under the lock; an account erased meanwhile is skipped
        except HTTPException: continue
        pr = _digest_prefs(u)
        if not pr["on"] or pr.get("lastSent") == today: continue
        db.add(M.Notice(user_id=u.id, module="social", kind="system", title="Your daily digest is ready", body="A short list picked for today", route="DailyDigest", params={}))
        u.settings = {**(u.settings or {}), "digest": {**pr, "lastSent": today}}; sent += 1
    audit(db, a.handle, "digest.run", str(sent)); db.commit()
    return {"sent": sent, "hourIST": h, "next": page[-1].id if len(page) == DIGEST_PAGE else None}

@router.get("/discovery/options")
def options(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    s = settings(db)
    return {"timebox": {k: s["timebox"][k] for k in ("durations", "customMaxMin")} if feature(db, u, "timeBox") else None,
            "reset": s["reset"]["scopes"] if feature(db, u, "discoveryReset") else None, "mood": feature(db, u, "moodDiscovery"),
            "focus": s["focus"]["panels"] if feature(db, u, "focusViewing") else None}

@router.get("/discovery/timebox")
def timebox(minutes: int = Query(..., ge=1, le=240), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(feature(db, u, "timeBox")); cfg = settings(db)["timebox"]
    if minutes not in cfg["durations"] and minutes > cfg["customMaxMin"]: raise HTTPException(400, f"Pick {', '.join(map(str, cfg['durations']))} minutes or up to {cfg['customMaxMin']}")
    from .glow_visible import Viewer
    from .serial import posts_json
    V = Viewer(db, u); since = M.now_ms() - lim(db, u, "glowDiscoveryDays") * 86_400_000
    cands = db.scalars(select(M.Post).where(M.Post.hidden.is_(False), M.Post.audience == "public", M.Post.publish_at.is_(None), M.Post.at >= since,
                                            M.Post.author_id != u.id, V.authors(M.Post.author_id)).order_by((M.Post.views + M.Post.shares * 5).desc(), M.Post.at.desc()).limit(400)).all()
    cands = [p for p in cands if V.suggest(p)]
    secs = _media_secs(db, cands, int(cfg["photoSec"])); budget = minutes * 60.0; out, used = [], 0.0
    for p in cands:
        if len(out) >= int(cfg["maxItems"]): break
        if used + secs[p.id] > budget: continue
        out.append(p); used += secs[p.id]
    return {"minutes": minutes, "seconds": round(used), "count": len(out), "finite": True, "items": posts_json(db, out, u)}


class ResetIn(BaseModel): scope: Literal["history", "interests", "notInterested", "all"] = "history"

@router.post("/me/discovery/reset")
def discovery_reset(b: ResetIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(feature(db, u, "discoveryReset")); allowed = settings(db)["reset"]["scopes"]
    want = [s for s in SCOPES if s in allowed] if b.scope == "all" else [b.scope]
    if not want or any(s not in allowed for s in want): raise HTTPException(400, f"Allowed: {', '.join(allowed) or 'none'}")
    from .private_account import fresh, fresh_settings; fresh_settings(db, u); fresh(db, u)   # settings lock first (settings_lock), then the whole row (social too) read anew under it (profile_lock)
    done = []
    if "history" in want:
        from . import ranking as RK
        p = RK.personalization(u); p["resetAt"] = M.now_ms(); u.settings = {**(u.settings or {}), "personalization": p}; done.append("history")
    if "interests" in want:
        u.social = {**(u.social or {}), "interests": []}; done.append("interests")
    if "notInterested" in want:
        from . import ranking as RK
        from .content_prefs import ContentPref
        db.query(M.Edge).filter(M.Edge.user_id == u.id, M.Edge.kind.in_(list(RK.NI_KINDS.values()))).delete(synchronize_session=False)
        db.query(ContentPref).filter(ContentPref.user_id == u.id, ContentPref.module == "glow", ContentPref.kind == "ni").delete(synchronize_session=False)
        done.append("notInterested")
    audit(db, u.handle, "discovery.reset", ",".join(done)); db.commit()
    return {"ok": True, "reset": done}


@router.get("/admin/glow/discovery")
def admin_get(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return settings(db)

@router.put("/admin/glow/discovery")
def admin_put(b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    cur = settings(db)
    if set(b) - set(DEFAULTS): raise HTTPException(400, f"Sections: {', '.join(DEFAULTS)}")
    if "timebox" in b:
        t = {**cur["timebox"], **b["timebox"]}
        if not (isinstance(t["durations"], list) and 1 <= len(t["durations"]) <= 6 and all(isinstance(x, int) and 1 <= x <= 240 for x in t["durations"])): raise HTTPException(400, "durations: 1–6 whole minutes, 1–240")
        if not (1 <= int(t["customMaxMin"]) <= 240 and 1 <= int(t["maxItems"]) <= 200 and 1 <= int(t["photoSec"]) <= 60): raise HTTPException(400, "customMaxMin 1–240, maxItems 1–200, photoSec 1–60")
        cur["timebox"] = t
    if "digest" in b:
        dg = {**cur["digest"], **b["digest"]}
        if not isinstance(dg["hours"], list) or not dg["hours"] or any(not isinstance(x, int) or not 0 <= x <= 23 for x in dg["hours"]): raise HTTPException(400, "digest.hours: 0–23")
        if not isinstance(dg["categories"], list) or not 1 <= len(dg["categories"]) <= 40 or not 1 <= int(dg["maxItems"]) <= 50: raise HTTPException(400, "digest: 1–40 categories, maxItems 1–50")
        cur["digest"] = dg
    if "moments" in b:
        mo = {**cur["moments"], **b["moments"]}
        if not isinstance(mo["maxExcerptSec"], int) or not 3 <= mo["maxExcerptSec"] <= 120 or not isinstance(mo["authorOnlyExcerpts"], bool): raise HTTPException(400, "moments: maxExcerptSec 3–120, authorOnlyExcerpts true/false")
        cur["moments"] = mo
    if "pulse" in b:
        pu = {**cur["pulse"], **b["pulse"]}
        rng = {"windowHours": (1, 720), "minCommenters": (1, 1000), "maxItems": (1, 100), "excludeNewAccountsDays": (0, 365)}
        for k, (lo, hi) in rng.items():
            if not isinstance(pu[k], int) or not lo <= pu[k] <= hi: raise HTTPException(400, f"pulse.{k} must be {lo}–{hi}")
        if not isinstance(pu["excludeHeld"], bool): raise HTTPException(400, "pulse.excludeHeld must be true/false")
        cur["pulse"] = pu
    if "focus" in b:
        ps = (b["focus"] or {}).get("panels", [])
        if not isinstance(ps, list) or any(x not in FOCUS_PANELS for x in ps): raise HTTPException(400, f"panels: {', '.join(FOCUS_PANELS)}")
        cur["focus"] = {"panels": ps}
    if "mood" in b:
        mo = {**cur["mood"], **b["mood"]}; ms = mo.get("moods")
        if not isinstance(ms, list) or not 1 <= len(ms) <= 30: raise HTTPException(400, "moods: 1–30 items")
        keys = set()
        for x in ms:
            if not isinstance(x, dict) or not 1 <= len(str(x.get("key", "")).strip()) <= 30 or not isinstance(x.get("weight", 0), int) or not 0 <= x.get("weight", 0) <= 100: raise HTTPException(400, "each mood: key (1–30 chars), weight 0–100")
            if x["key"].lower() in keys: raise HTTPException(400, f"Duplicate mood {x['key']}")
            keys.add(x["key"].lower())
        if not 1 <= int(mo["maxItems"]) <= 200: raise HTTPException(400, "maxItems 1–200")
        cur["mood"] = {"maxItems": int(mo["maxItems"]), "moods": [{"key": x["key"].strip(), "label": str(x.get("label") or x["key"])[:30], "emoji": _emoji(x.get("emoji")),
                                                              "category": str(x.get("category") or "")[:20], "weight": x.get("weight", 0), "on": bool(x.get("on", True))} for x in ms]}
    if "reset" in b:
        sc = (b["reset"] or {}).get("scopes", [])
        if not isinstance(sc, list) or any(s not in SCOPES for s in sc): raise HTTPException(400, f"scopes: {', '.join(SCOPES)}")
        cur["reset"] = {"scopes": sc}
    db.merge(M.KV(ns="glow", key="discovery", value=cur)); audit(db, a.handle, "glow.discovery", str(cur)[:300]); db.commit()
    from .cache import cache; cache.delete("glow:moods")
    return cur
