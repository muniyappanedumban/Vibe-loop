"""Glow lists (tab vibeloop7, Glow gaps batch 1). Each has its own switch, all OFF. Reads only: no new table or KV, so nothing to erase or export.

  GET /glow/festival?state=      L1326 Festival Flow: Drops of the festival live now in the state the person PICKS (the festival theme
                                 campaigns staff schedule, config_resolver.active_campaign). Tag = the campaign key. features.festivalFlow
  GET /glow/foodie?state=        L996 Foodie Streets: food Drops most viewed by people of the picked state (regional_trends.compute). features.foodieStreets
  GET /glow/desi?state=&lang=    L991 Desi Vibes: Drops most viewed by people of the picked state, in the picked language (text_lang, from the words). features.desiVibes
  GET /glow/most?by=saved|discussed&days=   L1591 Most Saved / Most Discussed: counted in different people, at least MIN_VIEWERS. features.mostLists
  GET /glow/league?state=        NP 46 State League: this week's creators of the picked state, ranked by different people who viewed their Drops
                                 (the same regional_trends.compute counts). features.stateLeague (next_phase.py; admin + per person + per state)
  GET /glow/creator-map          NP 36 Creator Map: per state, how many creators had a public Drop seen by MIN_VIEWERS people this week (counts only,
                                 no names). features.creatorMap
  GET /glow/look?emoji=          L1571 search by emoji. features.lookSearch (colour and mood: colour_search.py G16, not repeated here)

The state is the one the person picks now (?state=; the app remembers the pick); never the profile state, never a position. Counted lists are cached KEEP seconds. Every Drop shown passes
routes_feed.viewable_posts for the viewer (blocks, private accounts, circles, hidden, scheduled), then content preferences."""
import re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user
from .config_resolver import BASE
from .feature_registry import META
from .glow_limits import lim

router = APIRouter(tags=["glow-lists"])
SWITCHES = ("festivalFlow", "foodieStreets", "mostLists", "lookSearch", "desiVibes")
for _k in SWITCHES:
    BASE["features"].setdefault(_k, False); META[_k] = ("glow", "vibeloop7", "normal", [])
FOOD = {"food", "foodie", "streetfood", "recipe", "recipes", "cooking", "biryani", "dosa", "chai", "homekitchen"}
PAGE, SCAN = 20, 400

def _on(db: Session, u: M.User, k: str):
    from .realtime import feature
    if feature(db, u, k) is not True: raise HTTPException(404, "Not found")

def _state(db: Session, u: M.User, state: str | None) -> str | None:
    from .geo_india import STATES
    st = (state or "").strip().upper() or None      # only the state picked now (the app remembers the pick), never the profile's
    if st and st not in {s[0] for s in STATES}: raise HTTPException(400, "Unknown state")
    return st

LOOK_DAYS = 30  # emoji search reads Drops of the last 30 days only
KEEP = 300      # seconds a counted list is reused (MED 1: the same answer for everyone of a state; who may see each Drop is still asked per viewer)

def top_posts(db: Session, hours: int, state: str, n: int) -> list[str]:
    """regional_trends.compute's post ids, cached per (hours, state, n)."""
    from .cache import cache
    from .regional_trends import compute
    return cache.get_or_set(f"glow:top:{hours}:{state}:{n}", KEEP, lambda: [x["postId"] for x in compute(db, hours, state, None, n)["posts"]])

def _show(db: Session, u: M.User, ids: list[str], n: int = PAGE) -> list[dict]:
    """In the given order, only what this viewer may see and has not hidden."""
    from .routes_feed import viewable_posts
    from .content_prefs import active, post_blocked
    from .serial import posts_json
    ok = viewable_posts(db, ids, u); prefs = active(db, u, "glow")
    by = {p.id: p for p in db.scalars(select(M.Post).where(M.Post.id.in_(ok)))} if ok else {}
    keep = [by[i] for i in dict.fromkeys(ids) if i in by and not post_blocked(prefs, by[i])][:n]
    return posts_json(db, keep, u)

def _tags(p: M.Post) -> set[str]: return {str(t).strip().lstrip("#").lower() for t in (p.tags or []) if isinstance(t, str)}

def festival_now(db: Session, state: str, now: int | None = None, u: M.User | None = None) -> dict | None:
    from . import config_resolver as R
    camps = (R.kv(db, "appcfg", "themeCampaigns") or {}).get("items", [])
    if (c := R.active_campaign(camps, R.zone_for("IN", R.zones(db), state), now)) or not u: return c
    from .festival_looks import KEY, live, pack, payload, today; from .realtime import feature      # no theme made by hand: the catalogue's festival of that state
    v = pack(db); f = payload(v, live(v, state, today()), state, today()) if feature(db, u, KEY) is True else None
    return {"key": f["id"], "name": f["name"], "startAt": f["startAt"], "endAt": f["endAt"]} if f and not f["calm"] else None

def festival_tag(c: dict) -> str: return re.sub(r"[^a-z0-9]", "", str(c.get("key", "")).lower())

@router.get("/glow/festival")
def festival(state: str | None = Query(None, max_length=4), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "festivalFlow"); st = _state(db, u, state)
    if not st: return {"state": None, "festival": None, "items": [], "note": "Pick a state"}
    c = festival_now(db, st, u=u)
    if not c: return {"state": st, "festival": None, "items": []}
    from .routes_search2 import tag_posts
    tag = festival_tag(c); local = top_posts(db, 72, st, 50)
    rows = {p.id: p for p in db.scalars(select(M.Post).where(M.Post.id.in_(local)))} if local else {}
    ids = [i for i in local if i in rows and tag in _tags(rows[i])] + [p.id for p in tag_posts(db, u, tag, PAGE)]
    return {"state": st, "festival": {"key": c["key"], "name": c.get("name") or c["key"], "tag": tag, "endAt": c["endAt"]}, "items": _show(db, u, ids)}

@router.get("/glow/foodie")
def foodie(state: str | None = Query(None, max_length=4), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "foodieStreets"); st = _state(db, u, state)
    if not st: return {"state": None, "items": [], "note": "Pick a state"}
    top = top_posts(db, 168, st, 100)
    rows = {p.id: p for p in db.scalars(select(M.Post).where(M.Post.id.in_(top)))} if top else {}
    ids = [i for i in top if i in rows and (rows[i].interest == "Food" or _tags(rows[i]) & FOOD)]
    return {"state": st, "items": _show(db, u, ids)}

@router.get("/glow/desi")
def desi(state: str | None = Query(None, max_length=4), lang: str | None = Query(None, max_length=3), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "desiVibes"); st = _state(db, u, state)
    from .text_lang import LANGS, language
    if lang and lang not in LANGS: raise HTTPException(400, "Unknown language")
    if not st: return {"state": None, "lang": lang, "items": [], "note": "Pick a state"}
    top = top_posts(db, 168, st, 100)
    rows = {p.id: p for p in db.scalars(select(M.Post).where(M.Post.id.in_(top)))} if top else {}
    ids = [i for i in top if i in rows and (not lang or language(rows[i].text) == lang)]
    return {"state": st, "lang": lang, "langs": LANGS, "items": _show(db, u, ids)}

def _most_rows(db: Session, by: str, days: int) -> list[list]:
    """[[post id, people]], the 60 most, counted in different people (at least MIN_VIEWERS). Leaving and blocked authors are dropped per viewer by _show."""
    from .regional_trends import MIN_VIEWERS
    from .private_account import private_rows
    since = M.now_ms() - days * 86_400_000
    if by == "saved": person, pid, q = M.Edge.user_id, M.Edge.target, select(M.Edge.target, func.count(func.distinct(M.Edge.user_id))).where(M.Edge.kind == "save", M.Edge.at >= since)
    else: person, pid, q = M.Comment.by, M.Comment.post_id, select(M.Comment.post_id, func.count(func.distinct(M.Comment.by))).where(M.Comment.held == False, M.Comment.at >= since)  # noqa: E712
    n = func.count(func.distinct(person))
    pub = select(M.Post.id).join(M.User, M.User.id == M.Post.author_id).where(M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.audience == "public", ~func.coalesce(private_rows(), False))  # noqa: E712
    return [[i, c] for i, c in db.execute(q.where(pid.in_(pub)).group_by(pid).having(n >= MIN_VIEWERS).order_by(n.desc(), pid).limit(60)).all()]

@router.get("/glow/most")
def most(by: Literal["saved", "discussed"] = "saved", days: int = Query(7, ge=1, le=30), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "mostLists")
    from .cache import cache
    rows = cache.get_or_set(f"glow:most:{by}:{days}", KEEP, lambda: _most_rows(db, by, days))
    count = {i: c for i, c in rows}; items = _show(db, u, [i for i, _ in rows])
    hid = lambda p: by == "discussed" and "commentCount" in (p.get("metricsHidden") or [])     # noqa: E731  the author hid how many comment
    return {"by": by, "days": days, "items": [{**p, "people": None if hid(p) else count.get(p["id"])} for p in items]}

@router.get("/glow/look")
def look(emoji: str = Query(..., min_length=1, max_length=8), cursor: int = Query(0, ge=0), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "lookSearch")
    emoji = emoji.strip()
    if not emoji or any(c.isalnum() or c.isspace() for c in emoji): raise HTTPException(400, "Only an emoji")
    from .routes_search2 import is_open
    from .leaving import away_sql
    q = select(M.Post).where(M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.audience == "public", is_open(M.Post.author_id, u), away_sql(M.Post.author_id, u.id),  # noqa: E712
                             M.Post.text.contains(emoji, autoescape=True), M.Post.at >= M.now_ms() - lim(db, u, "glowLookDays") * 86_400_000)
    if cursor: q = q.where(M.Post.at < cursor)
    rows = list(db.scalars(q.order_by(M.Post.at.desc()).limit(SCAN)))
    items = _show(db, u, [p.id for p in rows]); at = {p.id: p.at for p in rows}
    # twenty found: go on after the last of them; fewer found among all that were looked at: go on after the last one looked at
    return {"items": items, "next": at[items[-1]["id"]] if len(items) == PAGE else rows[-1].at if len(rows) == SCAN else None}


# ---------- L304 regional calendar (features.regionalCalendar, OFF) ----------
# No second calendar: the admin's festival themes (EM-04-036 theme campaigns) that start in the next 90 days in the picked state's zone.
def upcoming_festivals(db: Session, state: str, now: int | None = None, days: int = 90) -> list[dict]:
    import time
    from . import config_resolver as R
    now = now or int(time.time() * 1000); until = now + days * 86_400_000
    zone = R.zone_for("IN", R.zones(db), state)
    camps = (R.kv(db, "appcfg", "themeCampaigns") or {}).get("items", [])
    rows = [c for c in camps if c.get("enabled", True) and c.get("endAt", 0) > now and c.get("startAt", 0) < until and (not c.get("zones") or zone in c["zones"])]
    return [{"key": c["key"], "name": c.get("name") or c["key"], "startAt": c["startAt"], "endAt": c["endAt"], "now": c["startAt"] <= now}
            for c in sorted(rows, key=lambda c: c["startAt"])][:20]

@router.get("/glow/calendar")
def regional_calendar(state: str | None = Query(None, max_length=4), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "regionalCalendar"); st = _state(db, u, state)
    items = upcoming_festivals(db, st) if st else []
    from . import festival_looks as FL; from .realtime import feature
    if st and feature(db, u, FL.KEY) is True:      # the catalogue's sure days of that state; one already there by hand is not told twice
        have = {FL.find(x["name"], st) for x in items}; day = lambda x: FL.ms(FL.dt.date.fromisoformat(x["date"]))
        items = sorted([*items, *({"key": x["id"], "name": x["name"], "startAt": day(x), "endAt": day(x) + FL.DAY, "now": day(x) <= M.now_ms()} for x in FL.ahead(FL.pack(db), [st], FL.today(), 90) if x["id"] not in have)], key=lambda x: x["startAt"])[:20]
    return {"state": st, "items": items}



@router.get("/glow/league")
def state_league(state: str | None = Query(None, max_length=4), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "stateLeague"); st = _state(db, u, state)
    if not st: return {"state": None, "items": [], "note": "Pick a state"}
    from .cache import cache
    from .regional_trends import compute
    def board():
        tot: dict[str, int] = {}
        for x in compute(db, 168, st, None, 200)["posts"]: tot[x["authorId"]] = tot.get(x["authorId"], 0) + x["viewers"]
        return sorted(tot.items(), key=lambda kv: (-kv[1], kv[0]))[:50]
    rows = cache.get_or_set(f"glow:league:{st}", KEEP, board)
    from .routes_feed import blocked_ids
    blocked = blocked_ids(db, u)
    who = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_([a for a, _ in rows])))} if rows else {}
    items = [{"rank": i + 1, "userId": a, "name": who[a].name, "viewers": n} for i, (a, n) in enumerate(r for r in rows if r[0] in who and r[0] not in blocked)][:PAGE]
    return {"state": st, "days": 7, "items": items}

@router.get("/glow/creator-map")
def creator_map(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "creatorMap")
    from .cache import cache
    from .geo_india import STATES
    from .regional_trends import compute
    def counts():
        out = []
        for code, name, *_ in STATES:
            n = len({x["authorId"] for x in compute(db, 168, code, None, 200)["posts"]})
            if n: out.append({"state": code, "name": name, "creators": n})
        return out
    return {"days": 7, "states": cache.get_or_set("glow:creatormap", 3600, counts)}


# idea 8 (owner yes 21 Dec via vibeloop4; features.sellerLeague OFF, per person and per state): the state's sellers by DELIVERED orders in
# 7 days, beside the creators' league above. Open stores only; a count of real finished order parts, never money or stars.
BASE["features"].setdefault("sellerLeague", False)
from .feature_registry import META as _META  # noqa: E402
_META["sellerLeague"] = ("glow", "vibeloop4", "normal", [])

@router.get("/glow/league/sellers")
def seller_league(state: str | None = Query(None, max_length=4), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "sellerLeague"); st = _state(db, u, state)
    if not st: return {"state": None, "items": [], "note": "Pick a state"}
    from sqlalchemy import func
    from .cache import cache
    from . import models_shop as S
    def board():
        since = M.now_ms() - 7 * 86_400_000
        q = (select(S.ShopStore.id, S.ShopStore.name, S.ShopStore.town, func.count(S.ShopOrderPart.id))
             .join(S.ShopOrderPart, S.ShopOrderPart.store_id == S.ShopStore.id)
             .where(S.ShopStore.state_code == st, S.ShopStore.state == "open", S.ShopOrderPart.state == "delivered", S.ShopOrderPart.state_at >= since)
             .group_by(S.ShopStore.id, S.ShopStore.name, S.ShopStore.town).order_by(func.count(S.ShopOrderPart.id).desc(), S.ShopStore.id).limit(PAGE))
        return [list(r) for r in db.execute(q).all()]
    rows = cache.get_or_set(f"glow:sellers:{st}", KEEP, board)
    return {"state": st, "days": 7, "items": [{"rank": i + 1, "storeId": a, "name": n, "town": t, "delivered": c} for i, (a, n, t, c) in enumerate(rows)]}
