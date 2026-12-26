"""Four marketing tools for a business (owner's yes 16 Dec 2026). Each is OFF, has its own switch (shop_ads.SWITCHES, so also one per person) and adds no second engine.

  adsFestival   GET  /business/festivals?state=TN                  festivals staff checked for that state, each with a plan of posts
                GET | PUT | DELETE /admin/ads/festivals            staff check a date: who, when and where it was read. The list is the one under Support hours (holidays.py)
  adsReach      POST /business/campaigns/reach                     how many may see it, a range from the quote and the audience count; nothing when there is too little to go on
  adsVersions   GET | POST /business/campaigns/{cid}/two-versions      two approved ads of one campaign side by side, counted by ad_parts
                POST /business/campaigns/{cid}/two-versions/{use|end}
  adsOffer      is a screen only: a photo and a price become an ordinary post, story or easy ad."""
import datetime as dt, hashlib
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_ads as A
from .ads_quote import QuoteIn
from .db import get_db
from .perms import perm
from .ratelimit import write_limit
from .realtime import feature
from .security import audit, current_user

router = APIRouter(tags=["ads-tools"])
DAY = 86_400_000
CHECKS = "adFestival"     # KV adFestival/<date|name> = {states, by, at, source}; states [] = all of India
TESTS = "adVersions"      # KV adVersions/<campaign> = {a, b, from, until, status: running|ended|chosen, use}
STAFF = perm("marketing")


# ---------------- Festival planner ----------------
# days before the festival, and whether that post may sell. On the day itself: a greeting, no selling.
PLAN = (("show", 10, True), ("early", 5, True), ("greeting", 0, False))

def _today() -> dt.date: return dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).date()
def _key(date: str, name: str) -> str: return f"{date}|{name}"[:120]
def _rows(db: Session) -> list[dict]:
    from .help_center import hours
    from .holidays import upcoming
    return upcoming(hours(db)["holidays"], _today())
def _checks(db: Session) -> dict: return {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == CHECKS))}

def _plan(d: dt.date, today: dt.date) -> list[dict]:
    return [{"step": k, "daysBefore": n, "date": x.isoformat(), "sells": s, "past": x < today} for k, n, s in PLAN for x in (d - dt.timedelta(days=n),)]

@router.get("/business/festivals")
def festivals(state: str = Query("", pattern="^([A-Za-z]{2})?$"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Only dates a named member of staff checked. A person's state is never read: they choose it."""
    from .shop_ads import need
    need(db, u, "festival"); st = state.upper(); ok = _checks(db); today = _today(); out = []
    for x in _rows(db):
        c = ok.get(_key(x["date"], x["name"]))
        if not c or (c["states"] and st not in c["states"]): continue
        d = dt.date.fromisoformat(x["date"])
        out.append({"id": _key(x["date"], x["name"]), "name": x["name"], "date": x["date"], "daysAway": (d - today).days, "allIndia": not c["states"], "checkedOn": c["at"], "steps": _plan(d, today)})
    from . import festival_looks as FL
    if feature(db, u, "festivalLooks") is True:      # the catalogue's sure days too, with ready words; never a day of remembrance, and a day already checked above once
        v = FL.pack(db); have = {FL.find(x["name"], st) for x in out}
        for x in FL.ahead(v, [st], today, 400):
            if x["id"] in have or x["kind"] == "remembrance": continue
            d = max(dt.date.fromisoformat(x["date"]), today); r = FL.row(v, x["id"])
            out.append({"id": _key(x["date"], x["name"]), "name": x["name"], "date": x["date"], "daysAway": (d - today).days, "allIndia": not x["states"], "checkedOn": 0, "steps": _plan(d, today), "words": [w for w in FL.words(v, r, st, u.name or "") if w["who"] == "business"]})
        out.sort(key=lambda x: x["date"])
    return {"state": st, "items": out}

class FestIn(BaseModel):
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$"); name: str = Field(min_length=2, max_length=80)
    states: list[str] = Field(default_factory=list, max_length=40); source: str = Field(min_length=4, max_length=200)

@router.get("/admin/ads/festivals")
def admin_festivals(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    ok = _checks(db)
    return {"items": [{**x, "check": ok.get(_key(x["date"], x["name"]))} for x in _rows(db)]}

@router.put("/admin/ads/festivals")
def check_festival(b: FestIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """The name of the checker is the one signed in, never typed. A festival not on the staff's holiday list yet is added to it."""
    from .help_center import hours
    from .holidays import upcoming
    from .kvutil import kv_put
    from .geo_india import STATES
    name = b.name.strip(); states = sorted({s.upper() for s in b.states}); day = upcoming([{"date": b.date, "name": name}], _today())
    if not day: raise HTTPException(400, "Choose a real date from today to 13 months ahead, and a name")
    if bad := [s for s in states if s not in {x[0] for x in STATES}]: raise HTTPException(400, f"Unknown state: {', '.join(bad)}")
    if len(b.source.strip()) < 4: raise HTTPException(400, "Say where you checked the date")
    h = hours(db)
    if not any(x["date"] == b.date and x["name"] == name for x in _rows(db)): kv_put(db, "support", "hours", {**h, "holidays": [*h["holidays"], {"date": b.date, "name": name, "kind": "festival"}]})
    from .config_resolver import invalidate; invalidate(db)      # festival_looks reads the checked days with the settings
    kv_put(db, CHECKS, _key(b.date, name), {"states": states, "by": a.handle, "at": M.now_ms(), "source": b.source.strip()})
    audit(db, a.handle, "ads.festival.check", f"{b.date} {name} {','.join(states) or 'IN'}"); db.commit()
    return admin_festivals(a, db)

@router.delete("/admin/ads/festivals")
def uncheck_festival(date: str = Query(max_length=10), name: str = Query(max_length=80), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Takes the check back: the planner stops showing it. The holiday itself stays on the staff's list."""
    r = db.get(M.KV, (CHECKS, _key(date, name)))
    if not r: raise HTTPException(404, "Not checked")
    from .config_resolver import invalidate; invalidate(db); db.delete(r); audit(db, a.handle, "ads.festival.uncheck", f"{date} {name}"); db.commit()
    return admin_festivals(a, db)


# ---------------- Reach and budget estimate ----------------
ENOUGH = 1000       # people shown ads here in the last 30 days, before we say how often one person sees the same ad
def times_each(db: Session) -> tuple[float, float] | None:
    """How often one person saw one ad, from the last 30 days of real showings: (fewer, more). None: too little to go on."""
    from .cache import cache
    from .routes_advertisers import day
    def count() -> dict:
        E = A.AdEvent; shows, pairs = 0, 0
        one = select(func.count().label("n")).where(E.kind == "impression", E.day >= day(M.now_ms() - 30 * DAY)).group_by(E.campaign_id, E.user_id).subquery()
        shows, pairs = db.execute(select(func.coalesce(func.sum(one.c.n), 0), func.count()).select_from(one)).one()
        return {"shows": int(shows), "pairs": int(pairs)}
    got = cache.get_or_set("adreach:each", 3600, count)
    if got["pairs"] < ENOUGH: return None
    mid = max(1.0, got["shows"] / got["pairs"]); return max(1.0, mid * 0.7), mid * 1.6

def _round(n: float) -> int: return int(n // 100 * 100) if n >= 1000 else int(n // 10 * 10)

@router.post("/business/campaigns/reach")
def reach(b: QuoteIn, u: M.User = Depends(write_limit("ad_estimate")), db: Session = Depends(get_db)):
    """Never more people than match, never more than the budget can pay for. `people` is null, with the reason, when it can't be said honestly."""
    from .ad_zones import EstimateIn, estimate
    from .ads_quote import quote
    from .shop_ads import need
    need(db, u, "reach"); q = quote(b, u, db); sp = min(b.budget, b.dailyCap * q["days"]) if b.dailyCap and q["days"] else b.budget
    out = {"people": None, "days": -(-(b.endAt - b.startAt) // DAY) if b.endAt > b.startAt else 0, "most": sp, "perDay": sp // q["days"] if q["days"] else None, "problems": q["problems"], "kind": "estimated", "why": None}
    try: match = estimate(EstimateIn(targeting={k: v for k, v in b.targeting.items() if k not in ("slots", "slotPrices")}), u, db)["audience"]
    except HTTPException as e: return {**out, "problems": [*out["problems"], str(e.detail)], "why": "place"}
    each, shown = times_each(db), q.get("estImpressions")
    if match["low"] is None: return {**out, "why": "few"}
    if not each or not shown: return {**out, "why": "data"}
    hi = min(shown["max"] / each[0], match["high"] or shown["max"]); lo = min(shown["min"] / each[1], match["low"], hi)
    if hi < 100: return {**out, "why": "small"}
    return {**out, "people": {"min": _round(lo), "max": _round(hi)}}


# ---------------- Try two versions ----------------
def _test(db: Session, cid: str) -> dict | None:
    r = db.get(M.KV, (TESTS, cid)); return r.value if r else None

def version_for(db: Session, cid: str, uid: str, ok: list) -> list:
    """The delivery hook. ok = the approved ads that fit this place. While the test runs each person sees one of the two, always the same one;
    after it, the one the owner chose. When one of them can't run any more the campaign goes on as before."""
    if len(ok) < 2 or not (t := _test(db, cid)): return ok
    from .realtime import feature
    if feature(db, None, "adsVersions") is not True: return ok
    if t["status"] == "chosen": return [x for x in ok if x.id == t["use"]] or ok
    if t["status"] != "running" or M.now_ms() >= t["until"]: return ok
    two = [x for k in "ab" for x in ok if x.id == t[k]]
    if len(two) < 2: return ok
    return [two[int(hashlib.sha256(f"{cid}:{t['from']}:{uid}".encode()).hexdigest()[:8], 16) % 2]]

def result(db: Session, c: A.Campaign, t: dict) -> dict:
    """Numbers only when both have enough views. Ahead = a clear difference (95 in 100), else "too close"."""
    import math
    from .ad_parts import by_creative
    from .routes_ad_creatives import AdCreative
    from .routes_advertisers import day, policy
    from .shop_ads import settings
    need = settings(policy(db))["versionViews"]; now = M.now_ms(); end = min(now, t["until"], t.get("stopped") or now)
    days = sorted({day(x) for x in range(t["from"], end + 1, DAY)} | {day(end)}); got = by_creative(db, c.id, days); rows = []
    for k in "ab":
        cr = db.get(AdCreative, t[k]); x = got.get(t[k]) or {}; was = t["before"].get(k) or [0, 0]      # what it had that day before the test began
        x = {n: max(0, int(x.get(n) or 0) - was[i]) for i, n in enumerate(("impression", "click"))}
        rows.append({"id": t[k], "key": k.upper(), "title": cr.title if cr else "", "live": bool(cr and cr.status == "approved"), "views": x["impression"], "taps": x["click"]})
    enough = all(r["views"] >= need for r in rows); ahead = None
    if enough:
        (n1, c1), (n2, c2) = ((r["views"], min(r["taps"], r["views"])) for r in rows); p = (c1 + c2) / (n1 + n2)
        if 0 < p < 1 and abs(z := (c1 / n1 - c2 / n2) / math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))) >= 1.96: ahead = "A" if z > 0 else "B"
    else: rows = [{**r, "views": None, "taps": None} for r in rows]
    st = "ended" if t["status"] == "running" and now >= t["until"] else t["status"]
    return {"status": st, "from": t["from"], "until": t["until"], "day": min((end - t["from"]) // DAY + 1, t["days"]), "days": t["days"], "need": need, "enough": enough, "ahead": ahead, "use": t.get("use"), "versions": rows}

def _mine(db: Session, u: M.User, cid: str) -> A.Campaign:
    from .routes_advertisers import owned_campaign
    from .shop_ads import need
    need(db, u, "versions"); return owned_campaign(db, u, cid)[1]

def _view(db: Session, c: A.Campaign) -> dict:
    from .routes_ad_creatives import AdCreative
    from .routes_advertisers import policy
    from .shop_ads import settings
    t = _test(db, c.id); ads = db.scalars(select(AdCreative).where(AdCreative.campaign_id == c.id, AdCreative.status == "approved").order_by(AdCreative.at)).all()
    return {"test": result(db, c, t) if t else None, "ads": [{"id": x.id, "title": x.title, "format": x.format} for x in ads], "maxDays": settings(policy(db))["versionDays"]}

class TestIn(BaseModel): a: str = Field(max_length=40); b: str = Field(max_length=40); days: int = Field(default=5, ge=1, le=30)

@router.get("/business/campaigns/{cid}/two-versions")      # /versions is the campaign's history (campaign_wizard)
def versions(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _view(db, _mine(db, u, cid))

@router.post("/business/campaigns/{cid}/two-versions")
def start_versions(cid: str, b: TestIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Both must be approved already: a test is no way around the review. The budget stays the campaign's own."""
    from .kvutil import kv_put
    from .routes_ad_creatives import FORMAT_PLACEMENTS, AdCreative
    from .routes_ad_measure import in_experiment
    c = _mine(db, u, cid); v = _view(db, c); two = [db.get(AdCreative, x) for x in (b.a, b.b)]
    if c.status not in ("approved", "active", "paused"): raise HTTPException(409, "The campaign must be approved first")
    if b.a == b.b or any(not x or x.campaign_id != cid or x.status != "approved" for x in two): raise HTTPException(400, "Choose two approved ads of this campaign")
    if not set(FORMAT_PLACEMENTS[two[0].format]) & set(FORMAT_PLACEMENTS[two[1].format]) & set(c.placements or []): raise HTTPException(400, "These two ads never show in the same place, so they can't be compared")
    if b.days > v["maxDays"]: raise HTTPException(400, f"A test runs at most {v['maxDays']} days")
    if (v["test"] or {}).get("status") == "running": raise HTTPException(409, "A test is running already")
    if in_experiment(db, cid): raise HTTPException(409, "This campaign is in an A/B test with another campaign")
    from .ad_parts import by_creative
    from .routes_advertisers import day
    now = M.now_ms(); got = by_creative(db, cid, [day(now)]); before = {k: [got[i]["impression"], got[i]["click"]] for k, i in (("a", b.a), ("b", b.b)) if i in got}
    kv_put(db, TESTS, cid, {"before": before, "a": b.a, "b": b.b, "from": now, "until": now + b.days * DAY, "days": b.days, "status": "running", "use": None})
    audit(db, u.handle, "ads.versions.start", f"{cid} {b.a} {b.b} {b.days}d"); db.commit(); return _view(db, c)

class UseIn(BaseModel): use: str | None = Field(default=None, max_length=40)

@router.post("/business/campaigns/{cid}/two-versions/{what}")
def finish_versions(cid: str, what: Literal["use", "end"], b: UseIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """use: show only this one from now on. end: stop the test, or take the choice back; the campaign shows all its ads again."""
    from .kvutil import kv_put
    c = _mine(db, u, cid); t = _test(db, cid)
    if not t: raise HTTPException(404, "No test")
    if what == "use" and b.use not in (t["a"], t["b"]): raise HTTPException(400, "Choose version A or B")
    kv_put(db, TESTS, cid, {**t, "status": "chosen" if what == "use" else "ended", "use": b.use if what == "use" else None, "stopped": t.get("stopped") or M.now_ms()})
    audit(db, u.handle, f"ads.versions.{what}", f"{cid} {b.use or ''}"); db.commit(); return _view(db, c)
