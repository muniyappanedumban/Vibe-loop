"""R165 one search over every kind of thing (tab vibeloop9). Switch features.unifiedSearch, OFF. GET /search/all?q=&cats=&limit=

It does not search anything new by itself: each category asks the finder that already exists, with that finder's own rules, and only then
the rules below. Nothing found in one category ever shows in another.

  people, creators   routes_search2.people (here(), away_sql, leaving); creators = people whose role is creator
  posts, flicks      routes_search2.text_posts (open_to, away_sql, can_see, content prefs); flicks = posts that are a video or a motion
  hashtags           routes_search2.tags
  blinks             a Blink still alive, shown to everybody (not close friends, not a chosen list), by somebody here and open to the viewer
  groups             public groups (Conv.visibility == "public"), only while features.publicGroups is on for the viewer; banned and closed left out
  hoods              routes_search2.hoods, plus the block / leaving rule its own route lacked
  places             routes_places._found (imported places when travel is on, then labels used by enough public people)
  travel, food, stays  travel.TravelPlace by kind (travel.KINDS), each only when that travel part is open to the viewer (travel.may)
  events             live events that are public and live or planned, by a host who is here
  jobs               open job posts by somebody here, only while features.jobs is on; never for somebody under 18
  businesses         verified businesses whose page is live and visible (business_page.visible), filter businessCategory=
  products           active store products (not demo) while features.store is on; sellers through the same author rule
  services           open Loop Services posts, Glow side, through the board's own rule (loop_posts.allowed)
  offers             still-valid offers and events posted by verified businesses whose page u may see (kv biz_update)
  partnerships       creator partnerships: open briefs before their deadline (marketplace), while features.partnerships is on; not for under-18s
  ads                active admin ads marked "Sponsored", at most one, only while features.ads is on; never for somebody under 18
Under 18: the viewer sees no jobs, stays or ads; and an adult sees no under-18 person they aren't already connected to.
India-only: every place-like result is from the Indian data the app holds; there is no foreign source.
History: saved like /search/v2 unless private=1 or history is paused (search_ux). Report: each item carries what POST /speakup needs."""
from contextvars import ContextVar
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, func, or_, select, text
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from . import models as M
from . import search_more as SM
from .security import current_user

BASE["features"].setdefault("unifiedSearch", False); META["unifiedSearch"] = ("core", "vibeloop9", "normal", [])
# R187 §2: the search tabs, each the kinds it shows, each with its own switch (released kinds ON, a new kind OFF); a tab switched off is
# refused when asked and its kinds leave "All" too, on the server.
TABS = {"people": ("people", "creators"), "posts": ("posts",), "videos": ("flicks",), "hashtags": ("hashtags",), "places": ("places",),
        "audio": ("audio",), "businesses": ("businesses",)}
TAB_SWITCH = {t: "searchTab" + t.capitalize() for t in TABS}
for _t, _k in TAB_SWITCH.items():
    BASE["features"].setdefault(_k, _t != "audio"); META[_k] = ("core", "vibeloop9", "normal", ["unifiedSearch"])
BASE["features"].setdefault("searchPaging", False); META["searchPaging"] = ("core", "vibeloop9", "normal", ["unifiedSearch"])   # R187: page=N on one category, no repeats
BASE["features"].setdefault("searchNoneHelp", False); META["searchNoneHelp"] = ("core", "vibeloop8", "normal", ["unifiedSearch"])   # UX lane 1: no results → fewer words, close names, popular now (app only; words the server already gives)
BASE["features"].setdefault("searchBestFirst", False); META["searchBestFirst"] = ("core", "vibeloop10", "normal", ["unifiedSearch"])      # owner 26 Dec: best match first, and a typing slip finds what was meant
BASE["features"].setdefault("searchFilters", False); META["searchFilters"] = ("core", "vibeloop4", "normal", ["unifiedSearch"])      # UX 10, S5.10: checked accounts, people I follow, last days, my state
# What each filter can really be asked of. A kind that can't answer a chosen filter is left out: never shown as if it had passed.
_POSTS = {"checked", "following", "since"}
CAN = {"people": {"checked", "following"}, "creators": {"checked", "following", "mystate"}, "posts": _POSTS, "flicks": _POSTS, "audio": _POSTS, "businesses": {"checked"}, "stores": {"mystate"}}
router = APIRouter()
CATS = ("people", "creators", "posts", "flicks", "blinks", "hashtags", "groups", "hoods", "places", "travel", "food", "stays", "events", "jobs", "ads",
        "businesses", "products", "services", "offers", "partnerships", "audio", "items", "stores", "helpers", "orders")      # R169 s10: business search is part of this one search, not a second one
MARK = {c: f"VL_SEARCH_SEARCH_{n}" for c, n in (("people", "PEOPLE"), ("creators", "CREATORS"), ("posts", "POSTS"), ("flicks", "FLICKS"), ("blinks", "BLINKS"),
          ("hashtags", "HASHTAGS"), ("groups", "GROUPS"), ("hoods", "COMMUNITIES"), ("places", "LOCATIONS"), ("travel", "TRAVEL"), ("food", "FOOD"),
          ("stays", "ACCOMMODATION"), ("events", "EVENTS"), ("jobs", "JOBS"), ("businesses", "BUSINESS_OPPORTUNITIES"), ("services", "BUSINESS_OPPORTUNITIES"))}      # the one id library: data/vibemarks.json (tab vibeloop6); ads carry the "Sponsored" label, no mark
EMPTY = "VL_STATE_EMPTY_SEARCH_RESULTS"
REPORT = {"people": "user", "creators": "user", "posts": "post", "flicks": "post", "audio": "post", "hoods": "hood"}      # speakup target types that exist


def _on(db: Session, u: M.User, k: str) -> bool:
    from .realtime import feature
    return feature(db, u, k)


SORT: ContextVar[str] = ContextVar("vl_search_sort", default="best")
def _first(db: Session, u: M.User, col, q: str, *then) -> tuple:
    """searchBestFirst (OFF: the order as before). Called exactly that, then beginning with it, then a word in it that begins with it; `then` decides between equals. sort=new: only `then`."""
    if SORT.get() == "new" or not _on(db, u, "searchBestFirst"): return then
    from .routes_search2 import esc
    c, e = func.lower(col), esc(q); return (case((c == q, 0), (c.like(f"{e}%", escape="\\"), 1), (c.like(f"% {e}%", escape="\\"), 2), else_=3), *then)


FLT: ContextVar[dict] = ContextVar("vl_search_filters", default={})      # only the chosen ones
def _of(u: M.User, col) -> tuple:
    """The chosen filters about a person, asked of the account in `col` inside the query: the page fills up with what fits."""
    f, w = FLT.get(), ()
    if f.get("following"): w += (col.in_(select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == "follow")),)
    if f.get("checked"): w += (M.User.verified.is_(True) if col is M.User.id else select(M.User.id).where(M.User.id == col, M.User.verified.is_(True)).exists(),)
    return w


def _minor(u: M.User) -> bool:
    from .adult import is_minor
    return bool(is_minor(u))


def _connected(db: Session, u: M.User, ids: list[str]) -> set[str]:
    if not ids: return set()
    a = set(db.scalars(select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == "follow", M.Edge.target.in_(ids))))
    b = set(db.scalars(select(M.Friend.friend_id).where(M.Friend.user_id == u.id, M.Friend.friend_id.in_(ids))))
    return a | b


def _authors_ok(db: Session, u: M.User, ids, users_out: dict | None = None) -> set[str]:
    """Authors whose things may show to u here: there (not suspended, erased or leaving, gone_for), and, for an adult viewer, not an
    under-18 they aren't already connected to (the same rule as the people category)."""
    from .leaving import gone_for
    ids = {i for i in ids if i}; users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(ids)))} if ids else {}
    if users_out is not None: users_out.update(users)      # the rows already read, so a caller never loads an author again (no N+1)
    ok = {i for i, x in users.items() if not gone_for(u, x)}
    if not _minor(u):
        young = {i for i in ok if _minor(users[i])}; ok -= young - _connected(db, u, list(young))
    return ok


def _people(db, u, q, n, creators=False):
    from .routes_search2 import people, person_json
    w = _of(u, M.User.id)
    if creators and FLT.get().get("mystate"): w += (M.User.role == "creator", func.upper(M.User.state) == u.state.upper())
    rows = people(db, u, q, n * 3 if creators else n, w)
    from .leaving import gone_for
    rows = [x for x in rows if not gone_for(u, x)]      # the leaving rule asked here too (people() already leaves them out in SQL)
    if creators: rows = [x for x in rows if (x.role or "") == "creator"]
    if not _minor(u):      # an adult finds an under-18 only if already connected
        known = _connected(db, u, [x.id for x in rows]); rows = [x for x in rows if not _minor(x) or x.id in known]
    return [person_json(x) for x in rows[:n]]


def _posts(db, u, q, n, video=False, audio=False, author: str = ""):
    from .routes_search2 import text_posts
    from .serial import posts_json
    where = (text(M.IS_FLICK),) if video else (text(M.IS_AUDIO),) if audio else ()      # written as the partial indexes are: few videos or audio posts never mean reading every post
    if author: where += (M.Post.author_id == author,)      # search inside one person's posts (their profile); the same visibility as any search
    where += _of(u, M.Post.author_id)
    if days := FLT.get().get("since"): where += (M.Post.at >= M.now_ms() - days * 86_400_000,)
    rows = text_posts(db, u, q, n, where)
    return posts_json(db, rows[:n], u)      # one batched load for the page (as the feed), not a few queries per post


def _blinks(db, u, q, n):
    from .leaving import away_sql
    from .routes_search2 import has, is_open
    from .blink_rule import alive, for_some, removed
    rows = db.scalars(select(M.Spark).where(away_sql(M.Spark.author_id, u.id), is_open(M.Spark.author_id, u), has(func.lower(M.Spark.text), q))
                      .order_by(M.Spark.at.desc()).limit(n * 4)).all()
    from .reposts import drop_orphans; rows = drop_orphans(db, u, rows)   # a repost Blink never stays without its original (R187 s21)
    users: dict = {}; out = []; ok = _authors_ok(db, u, {s.author_id for s in rows}, users)
    for s in rows:
        a = users.get(s.author_id)
        if a is not None and alive(s) and not for_some(s) and not removed(a) and s.author_id in ok: out.append({"id": s.id, "text": (s.text or "")[:140], "at": s.at, "author": {"id": a.id, "handle": a.handle, "name": a.name}})
    return out[:n]


def _groups(db, u, q, n):
    if not _on(db, u, "publicGroups"): return []
    from .routes_search2 import esc
    from .leaving import Leaving
    rows = db.scalars(select(M.Conv).where(M.Conv.group == True, M.Conv.visibility == "public", func.lower(M.Conv.title).like(f"%{esc(q)}%", escape="\\"))  # noqa: E712
                      .order_by(*_first(db, u, M.Conv.title, q, M.Conv.last_at.desc().nulls_last())).limit(n * 3)).all()
    banned = set(db.scalars(select(M.GroupBan.conv_id).where(M.GroupBan.user_id == u.id))) if rows else set()
    from .routes_groups import closed, settings
    lv = Leaving(db, u.id).load({settings(c)["owner"] for c in rows})
    from .v2common import blocked_with
    owners = [settings(c)["owner"] for c in rows]; no = blocked_with(db, u.id, [o for o in owners if o])
    return [{"id": c.id, "title": c.title, "category": c.category, "members": len(c.members or [])} for c in rows
            if c.id not in banned and not closed(c) and settings(c)["owner"] not in no and settings(c)["owner"] not in lv][:n]


def _hoods(db, u, q, n):
    from .routes_search2 import hoods
    from .v2common import blocked_with
    rows = hoods(db, q, n * 2, u.id); no = blocked_with(db, u.id, [t.owner_id for t in rows])
    from .leaving import Leaving
    lv = Leaving(db, u.id).load({t.owner_id for t in rows})
    return [{"id": t.id, "name": t.name, "about": (t.about or "")[:140]} for t in rows if t.owner_id not in no and t.owner_id not in lv][:n]


def _travel(db, u, q, n, kinds: tuple, part: str):
    from .travel import TravelPlace, hidden_kinds, may
    if not may(db, u, part, "glow"): return []
    qq = " ".join(q.lower().split())
    w = [func.lower(TravelPlace.name).startswith(qq, autoescape=True), TravelPlace.kind.not_in({"area", *hidden_kinds(db, u)})]
    if kinds: w.append(TravelPlace.kind.in_(kinds))
    return [{"name": p.name, "area": p.area, "kind": p.kind, "lat": p.lat, "lng": p.lng} for p in db.scalars(select(TravelPlace).where(*w).order_by(TravelPlace.name).limit(n))]


def _events(db, u, q, n):
    from .leaving import away_sql
    from .routes_search2 import esc
    rows = db.scalars(select(M.LiveEvent).where(func.lower(M.LiveEvent.title).like(f"%{esc(q)}%", escape="\\"), M.LiveEvent.status.in_(("live", "scheduled", "planned")),
                                                 M.LiveEvent.audience == "public", away_sql(M.LiveEvent.author_id, u.id)).order_by(*_first(db, u, M.LiveEvent.title, q, M.LiveEvent.id.desc())).limit(n)).all()
    ok = _authors_ok(db, u, {e.author_id for e in rows})
    return [{"id": e.id, "title": e.title, "status": e.status} for e in rows if e.author_id in ok]


def _jobs(db, u, q, n):
    if _minor(u) or not _on(db, u, "jobs"): return []
    from .leaving import away_sql
    from .routes_search2 import esc
    J = M.JobPost; like = f"%{esc(q)}%"
    rows = db.scalars(select(J).where(J.status == "open", or_(func.lower(J.title).like(like, escape="\\"), func.lower(J.place).like(like, escape="\\")),
                                      away_sql(J.owner_id, u.id)).order_by(*_first(db, u, J.title, q, J.created_at.desc())).limit(n)).all()
    ok = _authors_ok(db, u, {j.owner_id for j in rows})
    return [{"id": j.id, "title": j.title, "place": j.place, "district": j.district} for j in rows if j.owner_id in ok]


def _ads(db, u, q, n):
    if _minor(u) or not _on(db, u, "ads"): return []
    from .routes_search2 import esc
    like = f"%{esc(q)}%"
    a = db.scalars(select(M.Ad).where(M.Ad.active == True, or_(func.lower(M.Ad.title).like(like, escape="\\"), func.lower(M.Ad.body).like(like, escape="\\"))).limit(1)).first()  # noqa: E712
    return [{"id": a.id, "title": a.title, "sponsor": a.sponsor, "label": "Sponsored"}] if a else []


def _businesses(db, u, q, n, category: str = ""):
    """Verified businesses whose page is live and visible to u (business_page.visible: switch, blocks, owner gone). Public data only."""
    from .business_page import visible, public_json
    from .models_ads import Advertiser as A
    from .routes_search2 import esc
    like = f"%{esc(q)}%"; w = [A.status == "verified", or_(func.lower(A.business_name).like(like, escape="\\"), func.lower(A.category).like(like, escape="\\"))]
    if category: w.append(func.lower(A.category) == category.lower())
    out = []; rows = db.scalars(select(A).where(*w).order_by(*_first(db, u, A.business_name, q, A.business_name)).limit(n * 3)).all(); ok = _authors_ok(db, u, {a.owner_id for a in rows})
    for a in rows:
        if a.owner_id in ok and (p := visible(db, a, u)): out.append({"id": a.id, "name": a.business_name, "category": a.category, **public_json(db, a, p, u, True)})
    return out[:n]


def _products(db, u, q, n):
    from .routes_money import feature_on
    if not feature_on(db, u, "store"): return []
    from .routes_search2 import esc
    like = f"%{esc(q)}%"; P = M.Product; no_shop = ()
    if SM._shop(db, u):      # what the Shop sells is said under "items", with its own card
        from .models_shop import ShopItem
        no_shop = (P.id.not_in(select(ShopItem.product_id)),)
    from .leaving import away_sql
    rows = db.scalars(select(P).where(P.active == True, P.demo == False, *no_shop, away_sql(P.creator_id, u.id), or_(func.lower(P.title).like(like, escape="\\"), func.lower(P.desc).like(like, escape="\\"))).order_by(*_first(db, u, P.title, q, P.at.desc())).limit(n * 3)).all()  # noqa: E712
    ok = _authors_ok(db, u, {p.creator_id for p in rows})
    return [{"id": p.id, "title": p.title, "price": p.price, "currency": p.currency, "kind": p.kind, "sellerId": p.creator_id} for p in rows if p.creator_id in ok][:n]


def _services(db, u, q, n):
    """Open service requests and offers on the Loop Services board (loopServices), Glow side only, through that board's own rule."""
    from .loop_posts import LoopPost, allowed
    if not allowed(db, u, "loopServices", "glow"): return []
    from .routes_search2 import esc
    like = f"%{esc(q)}%"
    from .leaving import away_sql
    rows = db.scalars(select(LoopPost).where(LoopPost.module == "loopServices", LoopPost.side == "glow", LoopPost.status == "open", away_sql(LoopPost.owner_id, u.id),
                                             or_(func.lower(LoopPost.title).like(like, escape="\\"), func.lower(LoopPost.about).like(like, escape="\\"))).order_by(*_first(db, u, LoopPost.title, q, LoopPost.at.desc())).limit(n * 3)).all()
    ok = _authors_ok(db, u, {p.owner_id for p in rows})
    return [{"id": p.id, "title": p.title, "kind": p.kind, "area": p.area} for p in rows if p.owner_id in ok][:n]


def _offers(db, u, q, n):
    """Offers and events that verified businesses posted (routes_business_buzz, kv biz_update), still valid, from a page u may see."""
    from .business_page import visible
    from .models_ads import Advertiser as A
    from .routes_search2 import esc
    now = M.now_ms(); out = []
    # only the offer's own text and kind are read (not the whole JSON cast to text), newest keys first, at most n * 5 rows
    v = M.KV.value
    rows = db.scalars(select(M.KV).where(M.KV.ns == "biz_update", v["kind"].as_string().in_(("offer", "event")),
                                         func.lower(v["text"].as_string()).like(f"%{esc(q)}%", escape="\\")).order_by(M.KV.key.desc()).limit(n * 5)).all()
    advs = {r.key.split(":", 1)[0] for r in rows}; byid = {a.id: a for a in db.scalars(select(A).where(A.id.in_(advs)))} if advs else {}
    ok = _authors_ok(db, u, {a.owner_id for a in byid.values()})      # the same owner rule as businesses: no offer from a business that search hides
    for r in rows:
        v = r.value or {}
        if v.get("kind") not in ("offer", "event") or (v.get("validUntil") or now + 1) < now: continue
        a = byid.get(r.key.split(":", 1)[0])
        if a and a.status == "verified" and a.owner_id in ok and visible(db, a, u) and q.lower() in (v.get("text") or "").lower():
            out.append({"id": r.key, "kind": v["kind"], "text": v.get("text", "")[:200], "validUntil": v.get("validUntil"), "business": {"id": a.id, "name": a.business_name}})
    return out[:n]


def _partnerships(db, u, q, n):
    """Creator partnerships (marketplace.Brief, tab vibeloop3): open briefs before their deadline only, while features.partnerships is on;
    never for somebody under 18 (a paid brand deal); owners through the same author rule. The listing's own answer (marketplace.bj)."""
    if _minor(u) or not _on(db, u, "partnerships"): return []
    from .marketplace import Brief, bj
    from .routes_search2 import esc
    like = f"%{esc(q)}%"
    from .leaving import away_sql
    rows = db.scalars(select(Brief).where(Brief.status == "open", Brief.deadline > M.now_ms(), away_sql(Brief.owner_id, u.id), or_(func.lower(Brief.title).like(like, escape="\\"), func.lower(Brief.body).like(like, escape="\\")))
                      .order_by(Brief.at.desc()).limit(n * 3)).all()
    ok = _authors_ok(db, u, {b.owner_id for b in rows})
    return [bj(b, db, u) for b in rows if b.owner_id in ok][:n]


def _places(db, u, q, n):
    from .routes_places import _found
    return _found(db, u, q)[:n] if len(q) >= 2 else []


def finders():
    from .travel import KINDS
    food, stays = tuple(KINDS.get("travelFood") or ()), tuple(KINDS.get("travelStays") or ())
    return {"people": _people, "creators": lambda db, u, q, n: _people(db, u, q, n, True), "posts": _posts, "flicks": lambda db, u, q, n: _posts(db, u, q, n, True), "audio": lambda db, u, q, n: _posts(db, u, q, n, audio=True),
            "blinks": _blinks, "hashtags": lambda db, u, q, n: __import__("app.routes_search2", fromlist=["tags"]).tags(db, u, q, n),
            "groups": _groups, "hoods": _hoods, "places": _places, "travel": lambda db, u, q, n: _travel(db, u, q, n, (), "travel"),
            "food": lambda db, u, q, n: _travel(db, u, q, n, food, "travelFood"), "stays": lambda db, u, q, n: [] if _minor(u) else _travel(db, u, q, n, stays, "travelStays"),
            "events": _events, "jobs": _jobs, "ads": _ads, "businesses": _businesses, "products": _products, "services": _services, "offers": _offers, "partnerships": _partnerships, "items": SM.items, "stores": SM.stores, "helpers": SM.helpers, "orders": SM.orders}


@router.get("/search/all")
def search_all(q: str = Query(..., min_length=1, max_length=60), cats: str = Query("", max_length=300), limit: int = Query(5, ge=1, le=20), private: bool = False,
               businessCategory: str = Query("", max_length=40), page: int = Query(0, ge=0, le=9), tab: str = Query("", max_length=20),
               author: str = Query("", max_length=40), sort: Literal["best", "new"] = "best",
               checked: bool = False, following: bool = False, since: int = Query(0, ge=0, le=365), mystate: bool = False,
               u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Every category asked (or those in cats=a,b), up to `limit` each. A category that fails is named in "failed", the rest still come."""
    if not _on(db, u, "unifiedSearch"): raise HTTPException(404, "Not available")
    from .ratelimit import enforce_write
    enforce_write("search", u.id, "", db, u)
    from .routes_search2 import norm
    qq = norm(q).lstrip("#@"); began = __import__("time").perf_counter()
    if not qq: return {"q": q, "results": {}, "failed": []}
    short = len(qq) < MIN_LIKE      # one letter: only names and tags that start with it (their indexes); LIKE '%q%' would read the other tables whole
    if tab and tab != "all":
        if tab not in TABS or not _on(db, u, TAB_SWITCH[tab]): raise HTTPException(404, "Not available")
        cats = ",".join(TABS[tab])
    from .v2common import sides_shut
    off = sides_shut(db, u) | {c for t, cs in TABS.items() if not _on(db, u, TAB_SWITCH[t]) for c in cs}
    want = [c for c in (cats.split(",") if cats else CATS) if c in CATS and c not in off]
    if author: want = [c for c in want if c in POST_CATS]      # R187 §3: from a profile, only that person's posts, Videos and Audio
    flt = {k: v for k, v in (("checked", checked), ("following", following), ("since", since), ("mystate", mystate)) if v}
    if flt:
        if not _on(db, u, "searchFilters"): raise HTTPException(404, "Not available")
        if mystate and not u.state: raise HTTPException(400, "Choose your state first (Region & Lingo)")
        want = [c for c in want if set(flt) <= CAN.get(c, set())]
    FLT.set(flt); paging = _on(db, u, "searchPaging")
    if page:      # R187: more of ONE category (searchPaging, OFF); the same order every time, so a page never repeats an earlier one
        if not paging: raise HTTPException(404, "Not available")
        if len(want) != 1: raise HTTPException(400, "Ask for one category to see more")
        enforce_write("search_page", u.id, "", db, u)      # a late page reads up to ten times the rows of the first
    out, failed, F, more = {}, [], finders(), {}
    alts = _indic_alts(db, u, qq); SORT.set(sort)
    def one(c: str, words: str, alts=()) -> None:
        sp = db.begin_nested()
        try:
            n = limit * (page + 1) + 1 if paging else limit      # OFF: exactly the query as before
            def find(text: str, c=c, n=n) -> list:
                if c == "businesses": return _businesses(db, u, text, n, businessCategory)
                if author: return _posts(db, u, text, n, video=c == "flicks", audio=c == "audio", author=author)
                return F[c](db, u, text, n)
            items = find(words)
            if alts and c in INDIC_CATS and len(items) < n: items = _with_alts(items, (find(a) for a in alts), n)
            if c in POST_CATS and items:      # R193: adult-marked posts this viewer may not see (empty set while adultBlock is OFF)
                from .adult_posts import hidden_for
                if hide := hidden_for(db, u, [x["id"] for x in items if isinstance(x, dict) and x.get("id")]): items = [x for x in items if not (isinstance(x, dict) and x.get("id") in hide)]
            sp.commit()
            if paging: items, more[c] = _page_of(items, page, limit, n)
            out[c] = [{**x, **({"report": {"targetType": REPORT[c], "targetId": x.get("id")}} if c in REPORT and isinstance(x, dict) and x.get("id") else {})} for x in items]
        except Exception:
            sp.rollback(); failed.append(c)
            import logging; from .log_safe import one_line; logging.getLogger("vibeloop.search_all").exception("search category %s failed", one_line(c))
    for c in ([c for c in want if c in ONE_LETTER] if short else want): one(c, qq, alts)
    instead = None
    if not page and not author and not any(out.values()) and _on(db, u, "searchBestFirst"):      # nothing at all: the nearest word that is known, and the answer says so
        from .search_categories import nearest
        if instead := nearest(db, u, qq):
            for c in want: one(c, instead)
    top = None
    if not page and not author and not flt and _on(db, u, "searchCategories"):      # top categories that fit (search_categories, OFF)
        from .search_categories import fits
        sp = db.begin_nested()
        try: top = fits(db, u, instead or qq, alts); sp.commit()
        except Exception: sp.rollback(); failed.append("categories"); __import__("logging").getLogger("vibeloop.search_all").exception("the categories of a search failed")
    from . import search_ux
    if not page and not author: search_ux.log_one(db, u, qq, "glow", sum(map(len, out.values())), any(str(x.get(k) or "").strip().lower().lstrip("#@") == qq for v in out.values() for x in v if isinstance(x, dict) for k in ("name", "title", "handle", "tag")), int((__import__("time").perf_counter() - began) * 1000), private)      # so what is trending counts this search too
    if not private and any(out.values()) and not search_ux.prefs(u)["historyPaused"]:
        from .routes_search2 import save_history
        save_history(db, u, qq, "glow")
    db.commit()
    return {"q": qq, "results": out, "failed": failed, "marks": {c: MARK[c] for c in out if c in MARK}, "emptyMark": EMPTY, **({"page": page, "more": more} if paging else {}), **({"categories": top} if top else {}), **({"instead": instead} if instead and any(out.values()) else {})}


MIN_LIKE, ONE_LETTER = 2, ("people", "creators", "hashtags")      # the shortest query every category is searched for, and what a shorter one finds
INDIC_CATS = ("posts", "flicks", "audio", "hashtags")      # R187: a query in an Indian script also finds its Latin spelling here (people() has its own)
POST_CATS = ("posts", "flicks", "audio")      # R187 §3: what a search inside one person's profile shows


def _indic_alts(db, u, q: str) -> list[str]:
    """The query's Latin spellings (indic_search.more: features.indicSearch, OFF), never through a word that can't be typed (as search_v3)."""
    from .indic_search import more
    from .safe_search import active, sensitive_terms
    from .search_v3 import restricted
    no = [w for w in restricted(db, "glow") + (sensitive_terms(db) if active(db, u) else []) if w]
    return more(db, u, q, no)


def _key(x) -> str | None:
    """What makes a result the same result: its id, or a hashtag's tag (hashtag rows carry a tag, not an id)."""
    if not isinstance(x, dict): return None
    if x.get("id") is not None: return f"id:{x['id']}"
    return f"tag:{str(x['tag']).lstrip('#').lower()}" if x.get("tag") else None


def _with_alts(items: list, extra, n: int) -> list:
    """What the query found, then what its other spellings found, each id once, at most n."""
    out = list(items); seen = {k for k in map(_key, out) if k}
    for found in extra:
        for x in found:
            k = _key(x)
            if k is not None and k in seen: continue
            seen.add(k); out.append(x)
            if len(out) >= n: return out
    return out


def _page_of(items: list, page: int, limit: int, asked: int) -> tuple[list, bool]:
    """The page asked, each id once (a finder that lists one row twice never shows it twice), and whether more follow:
    more when the finder filled what was asked, counted before the ids are made unique, so dropping a repeat never hides a page."""
    seen, uniq = set(), []
    for x in items:
        k = _key(x)
        if k is not None and k in seen: continue
        if k is not None: seen.add(k)
        uniq.append(x)
    start = page * limit
    return uniq[start:start + limit], len(items) >= asked
