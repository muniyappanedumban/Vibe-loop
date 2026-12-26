"""Top categories in the search (owner, 26 Dec 06:50). Switch features.searchCategories, OFF; it belongs to the one search (search_all.py), no second search.

GET /search/all            with a query: also {"categories": {"fits": [...], "related": [...]}}: the categories and subcategories that fit the words, or that hold what was
                           searched, best first; then their neighbours and the same kind of thing elsewhere
GET /search/categories     the empty search page: {"lists": {first, popular, trending, new, top, you}}
GET/PUT /admin/search/categories   the numbers, the rule and the choices of staff (config perm, audited)

Nothing here is a list of its own: the categories are the ones the parts already keep, each with its own switch and its own rule for the person:
  shop  shop_kinds (tree) · post  interests of Glow (tree) · group  public groups · job  hiring · biz  kinds of business · home  helpers, cooks and guides · learn  Learn Route
The order is counted, never invented (score 0 to 100, the weights are the admin's):
  popular   things live now and things sold, against the biggest category of the same part (log scale)
  trending  new things and searches of the last 7 days against the 7 days before: nothing when it doesn't grow, 100 when it tripled
  searched  different people a day whose search was a word of this category, last 7 days (search_log: no names, nothing of under-18s)
  rating    average stars, drawn to 3.5 while there are few
  fresh     the share that came in the last 7 days
Counted once in 15 minutes for everybody (cache); the admin's choices count at once."""
import logging
import re
from math import log1p
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import and_, case, func, select
from sqlalchemy.orm import Session
from . import models as M
from .cache import cache
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .security import audit, current_user

BASE["features"].setdefault("searchCategories", False); META["searchCategories"] = ("core", "vibeloop10", "normal", ["unifiedSearch"])
router = APIRouter(); CFG = perm("config"); LOG = logging.getLogger("vibeloop.search_categories")
DAY = 86_400_000; KEEP = 900; SCAN = 20_000; SHOW = 12; KEY = ("search", "categories"); FEW = 3      # fewer than FEW new things or stars say nothing yet
PARTS = ("popular", "trending", "searched", "rating", "fresh"); WEIGHTS = {"popular": 4, "trending": 3, "searched": 2, "rating": 2, "fresh": 1}
WHERE = {"shop": "Shop", "post": "Glow", "group": "Public groups", "job": "Jobs", "biz": "Businesses", "home": "Help at home", "learn": "Courses"}
KIND = {"shop": "products", "post": "posts", "group": "groups", "job": "jobs", "biz": "businesses"}      # the same thing in search_all.CATS: a side or tab switched off takes its categories along
SAY = {"it": "IT", "hr": "HR", "tech": "Technology", "local": "Local shops"}


def say(k: str) -> str: return SAY.get(k) or k.replace("_", " ").capitalize()
def _n(cond): return func.coalesce(func.sum(case((cond, 1), else_=0)), 0)
def _row(where: str, key: str, name: str, parent: str | None = None, n=0, week=0, before=0, sold=0, stars=0, rated=0, words=(), icon="") -> dict:
    return {"id": f"{where}:{key}", "where": where, "key": key, "name": name, "parent": f"{where}:{parent}" if parent else None, "n": int(n or 0), "week": int(week or 0), "before": int(before or 0),
            "sold": int(sold or 0), "stars": int(stars or 0), "rated": int(rated or 0), "words": [w for w in words if w], "icon": icon}


# ---------------------------------------------------------------- what each part holds, counted
def _shop(db: Session, w1: int, w2: int) -> list[dict]:
    from . import models_shop as S
    I, ST = S.ShopItem, S.ShopStore; kinds = {k.id: k for k in db.scalars(select(S.ShopKind).where(S.ShopKind.active.is_(True)))}
    got = db.execute(select(I.kind_id, func.count(), _n(I.at >= w1), _n(and_(I.at >= w2, I.at < w1)), func.sum(I.sold), func.sum(I.stars_sum), func.sum(I.stars_n)).join(M.Product, M.Product.id == I.product_id)
                     .join(ST, ST.id == I.store_id).where(I.state == "live", M.Product.active.is_(True), ST.state.in_(("open", "paused"))).group_by(I.kind_id)).all()
    sums = {k: [0] * 6 for k in kinds}
    for kid, *nums in got:      # what a subcategory holds counts for the categories above it too
        k, seen = kinds.get(kid), 0
        while k is not None and seen < 6: sums[k.id] = [a + int(b or 0) for a, b in zip(sums[k.id], nums)]; k = kinds.get(k.parent_id); seen += 1
    return [_row("shop", k.id, k.name, k.parent_id if k.parent_id in kinds else None, *sums[k.id], icon=k.icon) for k in kinds.values()]


def _post(db: Session, w1: int, w2: int) -> list[dict]:
    from .interests import Interest, ensure, name
    ensure(db); P = M.Post; k = func.lower(P.interest).label("k")
    new = select(k, P.at.label("at")).where(P.at >= M.now_ms() - 30 * DAY, P.interest.is_not(None), P.hidden.is_(False), P.publish_at.is_(None), P.audience == "public").order_by(P.at.desc()).limit(SCAN).subquery()
    got = {r[0]: r[1:] for r in db.execute(select(new.c.k, func.count(), _n(new.c.at >= w1), _n(and_(new.c.at >= w2, new.c.at < w1))).group_by(new.c.k))}
    rows = [i for i in db.scalars(select(Interest).where(Interest.active.is_(True), Interest.merged_into.is_(None), Interest.module.in_(("glow", "both")))) if not i.states]
    ids = {i.id for i in rows}; out = {i.id: _row("post", i.id, name(i), i.parent if i.parent in ids else None, *got.get(name(i).lower(), ()), words=list((i.names or {}).values()), icon=i.icon) for i in rows}
    for i in rows:
        if i.parent in out:
            for x in ("n", "week", "before"): out[i.parent][x] += out[i.id][x]
    return list(out.values())


def _group(db: Session, w1: int, w2: int) -> list[dict]:
    from .public_groups import CATEGORIES
    C = M.Conv; got = {r[0]: r[1:] for r in db.execute(select(C.category, func.count(), _n(C.at >= w1), _n(and_(C.at >= w2, C.at < w1))).where(C.group.is_(True), C.visibility == "public").group_by(C.category))}
    return [_row("group", c, say(c), None, *got.get(c, ())) for c in CATEGORIES if c != "other"]


def _job(db: Session, w1: int, w2: int) -> list[dict]:
    from .models_hiring import Job as J
    from .routes_hiring import CATEGORIES
    got = {r[0]: r[1:] for r in db.execute(select(J.category, func.count(), _n(J.at >= w1), _n(and_(J.at >= w2, J.at < w1))).where(J.status == "open", J.platform.in_(("glow", "both")), J.deadline_at > M.now_ms()).group_by(J.category))}
    return [_row("job", c, say(c), None, *got.get(c, ())) for c in CATEGORIES if c != "other"]


def _biz(db: Session, w1: int, w2: int) -> list[dict]:
    from .business_page import NS
    from .models_ads import Advertiser as A
    from .routes_advertisers import CATEGORIES
    k = func.lower(A.category); got = {r[0]: r[1:] for r in db.execute(select(k, func.count(), _n(A.at >= w1), _n(and_(A.at >= w2, A.at < w1))).join(M.KV, and_(M.KV.ns == NS, M.KV.key == A.id)).where(A.status == "verified", M.KV.value["live"].as_boolean().is_(True)).group_by(k))}
    return [_row("biz", c, say(c), None, *got.get(c, ())) for c in CATEGORIES if c != "other"]


def _home(db: Session, w1: int, w2: int) -> list[dict]:
    from .home_services import PART, kinds
    from . import models_shop as S
    ST = S.ShopStore; n: dict = {}
    for ids, at in db.execute(select(ST.settings["home"]["kinds"], ST.at).where(ST.state == "open", ST.kind.in_(tuple(PART)), ST.settings["home"]["on"].as_boolean().is_(True)).limit(SCAN)):
        for i in ids or []: x = n.setdefault(i, [0, 0, 0]); x[0] += 1; x[1] += at >= w1; x[2] += w2 <= at < w1
    return [_row("home", i, k["name"], None, *n.get(i, ()), words=[k["side"]]) for i, k in kinds(db).items() if k["on"]]


def _learn(db: Session, w1: int, w2: int) -> list[dict]:
    from .routes_learn_route import _cats, _listing_rows
    n: dict = {}
    for r in _listing_rows(db):
        v = r.value or {}
        if v.get("published") and v.get("enabled", True) and not v.get("archived"): n[v.get("category")] = n.get(v.get("category"), 0) + 1
    return [_row("learn", c["id"], c["name"], None, n.get(c["id"], 0)) for c in _cats(db) if c.get("published") and c.get("enabled") and not c.get("archived")]


SOURCES = {"shop": _shop, "post": _post, "group": _group, "job": _job, "biz": _biz, "home": _home, "learn": _learn}


def _words(c: dict) -> set[str]:
    from .search_v3 import n3
    out = set()
    for w in (c["name"], *c["words"]): f = n3(w); out |= {f, *(x for x in re.split(r"[\s,&/-]+", f) if len(x) >= 3)}
    return out - {"and", "the", "for", "home_help", "home_cook", "home_guide"}


def _searched(db: Session, rows: list[dict], w1: int, w2: int) -> None:
    """Different people a day per word (search_log.who is new every day and is nobody's name), added to the categories the word belongs to."""
    from .search_ux import SearchLog as L
    by: dict[str, list] = {}
    for c in rows:
        c["searched"] = c["searchedBefore"] = 0
        for w in _words(c): by.setdefault(w, []).append(c)
    for a, b, k in ((w1, M.now_ms() + 1, "searched"), (w2, w1, "searchedBefore")):
        p = func.count(func.distinct(L.who))
        for q, n in db.execute(select(L.q, p).where(L.at >= a, L.at < b).group_by(L.q).order_by(p.desc()).limit(3000)):
            for c in {id(x): x for w in {q, *q.split()} for x in by.get(w, ())}.values(): c[k] += n


def numbers(db: Session) -> list[dict]:
    """Every category with its numbers. A part that can't be counted is left out and named in the log; the rest still come."""
    now = M.now_ms(); w1, w2 = now - 7 * DAY, now - 14 * DAY; out: list[dict] = []
    for k, f in SOURCES.items():
        sp = db.begin_nested()
        try: out += f(db, w1, w2); sp.commit()
        except Exception: sp.rollback(); LOG.exception("categories of %s could not be counted", k)
    _searched(db, out, w1, w2); top: dict = {}; most = max([c["searched"] for c in out] or [0])
    for c in out: top[c["where"]] = max(top.get(c["where"], 0), c["n"] + c["sold"])
    for c in out:
        have, was = c["week"] + c["searched"], c["before"] + c["searchedBefore"]; grow = (have + 2) / (was + 2)
        c["parts"] = {"popular": round(100 * log1p(c["n"] + c["sold"]) / log1p(top[c["where"]])) if top[c["where"]] else 0, "trending": min(100, max(0, round((grow - 1) * 50))) if have >= FEW else 0,
                      "searched": round(100 * log1p(c["searched"]) / log1p(most)) if most else 0, "rating": round(((c["stars"] + 3.5 * 5) / (c["rated"] + 5) - 1) * 25) if c["rated"] else 0,
                      "fresh": min(100, round(100 * c["week"] / c["n"])) if c["n"] and c["week"] >= FEW else 0}
    return out


# ---------------------------------------------------------------- the choices of staff
def rules(db: Session) -> dict:
    r = db.get(M.KV, KEY); v = r.value if r and isinstance(r.value, dict) else {}
    return {"v": int(v.get("v") or 0), "weights": {**WEIGHTS, **{k: x for k, x in (v.get("weights") or {}).items() if k in PARTS}}, "least": int(v.get("least", 1)), "off": list(v.get("off") or []), "first": list(v.get("first") or []), "words": dict(v.get("words") or {})}


def ranked(db: Session, R: dict | None = None) -> list[dict]:
    """All categories by the rule, the ones staff put first in front."""
    R = R or rules(db); all_w = sum(R["weights"].values()) or 1; first = {i: n for n, i in enumerate(R["first"])}
    rows = [{**c, "words": [*c["words"], *(R["words"].get(c["id"]) or [])], "score": round(sum(R["weights"][p] * c["parts"][p] for p in PARTS) / all_w), "first": c["id"] in first, "off": c["id"] in R["off"]} for c in cache.get_or_set("search:categories", KEEP, lambda: numbers(db))]
    return sorted(rows, key=lambda c: (first.get(c["id"], len(first)), -c["score"], -c["n"], c["name"], c["id"]))


def _why(c: dict) -> str:
    """The one reason said beside it, and only a true one."""
    p = c["parts"]
    if c["first"]: return "first"
    if p["trending"] >= 50: return "trending"
    if c["rated"] >= FEW and c["stars"] >= 4 * c["rated"]: return "top"
    return "new" if p["fresh"] >= 25 else "popular" if p["popular"] >= 70 and c["n"] >= FEW else ""


def may_see(db: Session, u: M.User) -> set[str]:
    """The parts whose categories this person may see: the part's own switch and rule, and the side it belongs to."""
    from .feature_center import may
    from .home_services import PART, _may
    from .realtime import feature
    from .search_all import TABS, TAB_SWITCH, _minor
    from .user_app import setting
    from .v2common import sides_shut
    shut = sides_shut(db, u) | {c for t, cs in TABS.items() if not feature(db, u, TAB_SWITCH[t]) for c in cs}
    ok = {"post": True, "shop": may(db, u, "shop"), "group": feature(db, u, "publicGroups"), "job": bool(setting(db, "hiring.enabled")) and not _minor(u), "biz": feature(db, u, "businessPage"),
          "home": any(_may(db, u, p) for p in PART.values()), "learn": may(db, u, "learnRoute")}
    return {k for k, v in ok.items() if v and KIND.get(k) not in shut}


def seen(db: Session, u: M.User) -> list[dict]:
    R = rules(db); ok = may_see(db, u); return [c for c in ranked(db, R) if c["where"] in ok and not c["off"] and (c["n"] >= R["least"] or c["first"])]


def out(c: dict, names: dict, inside: int | None = None) -> dict:
    return {"id": c["id"], "where": c["where"], "key": c["key"], "name": c["name"], "in": WHERE[c["where"]], "of": names.get(c["parent"]), "n": c["n"], "why": _why(c), "icon": c["icon"], **({"inside": inside} if inside else {})}


def _mine(db: Session, u: M.User, rows: list[dict]) -> list[dict]:
    """For you: the interests this person chose and the kinds of what they put on their wish list; nothing while search is not personal for them."""
    from . import models_shop as S
    from .interests import mine
    from .search_ux import prefs
    if not prefs(u)["personalized"]: return []
    ids = {f"post:{i.id}" for _, i in mine(db, u, "glow")} | {f"shop:{k}" for k in db.scalars(select(S.ShopItem.kind_id).join(S.ShopWish, S.ShopWish.product_id == S.ShopItem.product_id).where(S.ShopWish.user_id == u.id).order_by(S.ShopWish.at.desc()).limit(40)) if k}
    return [c for c in rows if c["id"] in ids]


def lists(db: Session, u: M.User) -> dict:
    rows = seen(db, u); names = {c["id"]: c["name"] for c in rows}; by = lambda p, ok: sorted((c for c in rows if ok(c)), key=lambda c: -c["parts"][p])[:SHOW]  # noqa: E731
    got = {"first": [c for c in rows if c["first"]][:SHOW], "popular": rows[:SHOW], "trending": by("trending", lambda c: c["parts"]["trending"] > 0), "new": by("fresh", lambda c: c["parts"]["fresh"] > 0),
           "top": by("rating", lambda c: c["rated"] >= FEW and c["stars"] >= 4 * c["rated"]), "you": _mine(db, u, rows)[:SHOW]}
    return {k: [out(c, names) for c in v] for k, v in got.items() if v}


# ---------------------------------------------------------------- with a query
def _inside(db: Session, u: M.User, q: str, ok: set[str]) -> dict[str, int]:
    """Where the things are that this search finds: {category id: how many}. Each part asks its own indexed column."""
    from .routes_search2 import esc
    like = f"%{esc(q)}%"; got: dict[str, int] = {}
    def add(where, stmt):
        sp = db.begin_nested()
        try: got.update({f"{where}:{k}": n for k, n in db.execute(stmt) if k}); sp.commit()
        except Exception: sp.rollback(); LOG.exception("what a search finds in %s could not be counted", where)
    if "shop" in ok:
        from . import models_shop as S, shop_view as V
        I, ST = S.ShopItem, S.ShopStore; n = func.count()
        add("shop", select(I.kind_id, n).select_from(I).join(M.Product, M.Product.id == I.product_id).join(ST, ST.id == I.store_id).join(M.User, M.User.id == ST.owner_id).where(*V.visible(u), *(I.find.like(f"%{esc(w)}%", escape="\\") for w in q.split()[:6])).group_by(I.kind_id).order_by(n.desc()).limit(SHOW))
    if "job" in ok:
        from .models_hiring import Job as J
        n = func.count(); add("job", select(J.category, n).where(J.status == "open", J.platform.in_(("glow", "both")), J.deadline_at > M.now_ms(), func.lower(J.title).like(like, escape="\\")).group_by(J.category).order_by(n.desc()).limit(SHOW))
    if "biz" in ok:
        from .models_ads import Advertiser as A
        n = func.count(); k = func.lower(A.category); add("biz", select(k, n).where(A.status == "verified", func.lower(A.business_name).like(like, escape="\\")).group_by(k).order_by(n.desc()).limit(SHOW))
    return got


FIT = {"exact": 100, "phrase": 90, "prefix": 80, "synonym": 75, "title": 60, "hashtag": 60, "partial": 40, "typo": 25}


def _level(q: str, c: dict) -> str | None:
    """How the words fit a category's names. search_v3.level says "typo" for whatever it can't place, so nearness is asked here: a word of it that is really close."""
    from difflib import get_close_matches
    from .search_v3 import level
    l = level(q, [c["name"], *c["words"]])
    if l != "typo": return l
    return "typo" if len(q) >= 4 and get_close_matches(q, _words(c), 1, .75) else None


def fits(db: Session, u: M.User, q: str, alts: list[str] | None = None) -> dict:
    """{"fits": best first, "related": neighbours}. A name that fits counts most, then how much of what was found lies there, then the rule."""
    from .search_v3 import expand, n3, restricted
    q = n3(q)
    if not q or any(w in q for w in restricted(db, "glow")): return {"fits": [], "related": []}
    rows = seen(db, u); names = {c["id"]: c["name"] for c in rows}; got: list[tuple] = []
    found = _inside(db, u, q, {c["where"] for c in rows}) if len(q) >= 2 else {}; also = expand(db, q, "glow")
    for c in rows:
        l = _level(q, c); n = found.get(c["id"], 0)
        if l in (None, "typo"): l = next((x for a in (alts or []) if (x := _level(n3(a), c)) not in (None, "typo")), None) or ("synonym" if any(_level(n3(a), c) in ("exact", "phrase", "prefix") for a in also) else None) or l
        if l or n: got.append((FIT.get(l or "", 0) + 12 * log1p(n) + c["score"] / 10 + (20 if c["first"] else 0), n, c))
    got.sort(key=lambda x: (-x[0], x[2]["name"], x[2]["id"])); best = [c for _, _, c in got[:SHOW]]; have = {c["id"] for c in best}
    near = [c for b in best[:3] for c in rows if c["id"] not in have and c["where"] == b["where"] and (c["parent"] == b["id"] or (b["parent"] and (c["parent"] == b["parent"] or c["id"] == b["parent"])))]
    return {"fits": [out(c, names, n or None) for _, n, c in got[:SHOW]], "related": [out(c, names) for c in {x["id"]: x for x in near}.values()][:SHOW]}


def _known(db: Session) -> list[str]:
    """Words a slip may have meant: those of the categories, and searches of the last 30 days that found something for many different people (search_pause: never a private person's name)."""
    def make():
        from .search_pause import PEOPLE, no_names
        from .search_ux import SearchLog as L
        p = func.count(func.distinct(L.who)); rows = [tuple(r) for r in db.execute(select(L.q, p).where(L.at >= M.now_ms() - 30 * DAY, L.results > 0).group_by(L.q).having(p >= PEOPLE).order_by(p.desc()).limit(3000))]
        return sorted({w for q, _ in no_names(db, rows) for w in q.split() if len(w) >= 4} | {w for c in ranked(db) for w in _words(c) if len(w) >= 4})
    return cache.get_or_set("search:known", KEEP, make)


def nearest(db: Session, u: M.User, q: str) -> str | None:
    """"sheos" -> "shoes": each word this app doesn't know becomes the nearest one it knows. None: nothing is near, or it would be a word that may not be searched."""
    from difflib import get_close_matches
    from .safe_search import active, sensitive_terms
    from .search_v3 import restricted
    known = _known(db); have = set(known)
    alt = " ".join(w if len(w) < 4 or w in have else next(iter(get_close_matches(w, [k for k in known if abs(len(k) - len(w)) <= 2], 1, .75)), w) for w in q.split()[:6])
    return alt if alt != q and not any(w in alt for w in restricted(db, "glow") + (sensitive_terms(db) if active(db, u) else []) if w) else None


@router.get("/search/categories")
def top(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    from .search_all import _on
    if not _on(db, u, "unifiedSearch") or not feature(db, u, "searchCategories"): raise HTTPException(404, "Not available")
    return {"lists": lists(db, u), "in": WHERE}


# ---------------------------------------------------------------- admin
class RuleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    v: int; weights: dict[str, int] = Field(max_length=len(PARTS)); least: int = Field(ge=0, le=1000)
    off: list[str] = Field(max_length=1000); first: list[str] = Field(max_length=SHOW); words: dict[str, list[str]] = Field(default_factory=dict, max_length=1000)


@router.get("/admin/search/categories")
def admin_get(q: str = Query("", max_length=60), a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    """The table with every number behind the order; with q: what this search would show this member of staff."""
    R = rules(db); rows = ranked(db, R); names = {c["id"]: c["name"] for c in rows}
    return {"rule": R, "standard": WEIGHTS, "in": WHERE, "items": [{**{k: c[k] for k in ("id", "where", "name", "n", "week", "before", "sold", "rated", "searched", "searchedBefore", "parts", "score", "first", "off")}, "of": names.get(c["parent"]), "stars": round(c["stars"] / c["rated"], 1) if c["rated"] else None,
                                                                    "extra": R["words"].get(c["id"]) or []} for c in rows], **({"test": fits(db, a, q)} if q.strip() else {})}


@router.put("/admin/search/categories")
def admin_put(b: RuleIn, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    from .search_v3 import n3
    kv_lock(db, *KEY); was = rules(db); ids = {c["id"] for c in ranked(db, was)}
    if b.v != was["v"]: raise HTTPException(409, "Somebody else saved this meanwhile. Load it again")
    if set(b.weights) - set(PARTS) or any(not 0 <= x <= 10 for x in b.weights.values()): raise HTTPException(400, "Each number of the rule is 0 to 10")
    if not any({**was["weights"], **b.weights}.values()): raise HTTPException(400, "At least one number of the rule must be more than 0")
    if len(set(b.first)) != len(b.first) or set(b.first) & set(b.off): raise HTTPException(400, "A category can be first once, and not while it is hidden")
    if bad := (set(b.first) | set(b.off) | set(b.words)) - ids - set(was["off"]) - set(was["first"]) - set(was["words"]): raise HTTPException(400, f"Not a category: {', '.join(sorted(bad)[:3])}")
    words = {k: list(dict.fromkeys(w for x in v if 2 <= len(w := n3(x)) <= 40))[:20] for k, v in b.words.items()}
    new = {"v": was["v"] + 1, "weights": {**was["weights"], **b.weights}, "least": b.least, "off": sorted(set(b.off)), "first": b.first, "words": {k: v for k, v in words.items() if v}}
    db.merge(M.KV(ns=KEY[0], key=KEY[1], value=new)); said = [f"{k} {was[k]} -> {new[k]}" for k in ("weights", "least", "off", "first", "words") if was[k] != new[k]]
    audit(db, a.handle, "search.categories", "; ".join(said)[:600] or "no change"); db.commit(); return admin_get("", a, db)
