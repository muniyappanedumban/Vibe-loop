"""FSI-5 · Search v3 (spec §6 §7): one ranked answer with an explicit match level per result, Indian-language aware.

GET /search/v3?q=&type=all|people|posts|tags|hoods|loops&module=glow|hush&limit=
  → {q, normalized, expandedWith: [...synonyms used], results: [...], related: [...], restricted?: true}
Each item: {type, id, title, sub, match, score}. Ranking ladder (spec §6), best first:
  exact → phrase → prefix → synonym → title (a word starts with the query) → hashtag → partial → typo
`related` holds what matched only through a synonym group or spelling closeness when nothing matched exactly — shown
apart, never mixed into exact results. Nothing is invented: every item is a real visible record (same visibility rules
as /search/v2: blocked, suspended, hidden, private and the person's own hide/mute choices are excluded).

Text handling: Unicode NFC + casefold + zero-width removal, so "கோவை" typed on different keyboards matches.
Synonyms / spelling variants / transliterations are admin-managed groups per module (KV search/synonyms), e.g.
["coimbatore", "kovai", "கோவை"]: a query for any member also searches the others (labelled `synonym`).
Restricted keywords (KV search/restricted) return no results.
Admin (config perm, audited): GET/PUT /admin/search/synonyms, GET/PUT /admin/search/restricted, GET /admin/search/test."""
import re
import unicodedata
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .perms import perm
from .search_sides import search_follows

router = APIRouter()
CFG = perm("config")
LEVELS = ("exact", "phrase", "prefix", "synonym", "title", "hashtag", "partial", "typo")
RANK = {k: i for i, k in enumerate(LEVELS)}
DEFAULT_SYNONYMS = [["coimbatore", "kovai", "கோவை"], ["chennai", "madras", "சென்னை"], ["bengaluru", "bangalore", "ಬೆಂಗಳೂರು"],
                    ["mumbai", "bombay", "मुंबई"], ["kolkata", "calcutta", "কলকাতা"], ["thiruvananthapuram", "trivandrum", "തിരുവനന്തപുരം"],
                    ["madurai", "மதுரை"], ["hyderabad", "హైదరాబాద్"], ["delhi", "dilli", "दिल्ली"]]
ZW = re.compile("[​‌‍⁠﻿]")


def n3(s: str) -> str:
    """NFC + casefold + no zero-width characters + single spaces."""
    s = ZW.sub("", unicodedata.normalize("NFC", s or "")).casefold()
    return " ".join(s.split())[:60]

def _kv(db: Session, key: str, default):
    r = db.get(M.KV, ("search", key)); return (r.value if r else None) or default

def synonyms(db: Session, module: str) -> list[list[str]]:
    v = _kv(db, "synonyms", {}); return v.get(module, DEFAULT_SYNONYMS if module == "glow" else DEFAULT_SYNONYMS)

def restricted(db: Session, module: str) -> list[str]:
    return _kv(db, "restricted", {}).get(module, [])

def expand(db: Session, q: str, module: str) -> list[str]:
    out = []
    for g in synonyms(db, module):
        if q in g: out += [x for x in g if x != q]
    return list(dict.fromkeys(out))[:6]

def level(q: str, fields: list[str], via_synonym: bool = False) -> str | None:
    fs = [n3(f) for f in fields if f]
    if not fs: return None
    if any(f == q or f.lstrip("@#") == q.lstrip("@#") for f in fs): return "synonym" if via_synonym else "exact"
    if via_synonym:
        return "synonym" if any(q in f for f in fs) else None
    if any(re.search(rf"(^|\W){re.escape(q)}(\W|$)", f) for f in fs) and " " in q: return "phrase"
    if any(f.lstrip("@#").startswith(q.lstrip("@#")) for f in fs): return "prefix"
    if any(any(w.startswith(q) for w in f.split()) for f in fs): return "title"
    if any(q in f for f in fs): return "partial"
    return "typo"


def _people(db, u, q, limit):
    from .routes_search2 import people
    from .indic_search import heard
    return [(x.id, x.handle, x.name, [x.handle, x.name, *heard(q, x.name)], {"verified": bool(x.verified), "state": x.state or None}) for x in people(db, u, q, limit * 2)]

def _posts(db, u, q, limit):
    from .routes_search2 import tag_posts, text_posts
    found = tag_posts(db, u, q, limit); seen = {p.id for p in found}
    found += [p for p in text_posts(db, u, q, limit) if p.id not in seen]
    return [(p.id, (p.text or "")[:80], p.author_id, [p.text or ""] + [str(t) for t in (p.tags or [])],
             {"kind": p.kind, "at": p.at, "authorId": p.author_id, "popularity": (p.views or 0) + 4 * (p.shares or 0), "category": p.interest}) for p in found[:limit * 2]]

def _tags(db, u, q, limit):
    from .routes_search2 import tags
    return [(t["tag"], t["tag"], f'{t["posts"]}{"+" if t.get("more") else ""} posts', [t["tag"]], {"posts": t["posts"]}) for t in tags(db, u, q, limit)]

def _hoods(db, u, q, limit):
    from .routes_search2 import hoods
    return [(t.id, t.name, t.about or "", [t.name, t.about or ""], {"open": t.open}) for t in hoods(db, q, limit, u.id)]

def _loops(db, u, q, limit):
    from .routes_search2 import loops
    return [(l.id, l.title, l.template, [l.title], {}) for l in loops(db, u, q, limit)]

def _like(q: str) -> str: return "%" + re.sub(r"([\\%_])", r"\\\1", q) + "%"

def _jobs(db, u, q, limit):
    """Gap L362: open jobs in Glow (hiring_jobs: open, deadline ahead, for Glow or both). Jobs are 18+ (routes_hiring._adult); never a job by
    someone blocked either way, suspended, leaving or deactivated, nor of a business suspended, rejected or whose owner is away (vibeloop4)."""
    from sqlalchemy import select, or_
    from .models_hiring import Job
    from . import models_ads as A
    from .leaving import away_sql
    from .routes_trust import is_teen
    if is_teen(u): return []
    ok_orgs = select(A.Advertiser.id).where(A.Advertiser.status.not_in(("suspended", "rejected")), away_sql(A.Advertiser.owner_id, u.id),
                                            A.Advertiser.owner_id.not_in(select(M.User.id).where(M.User.suspended == True)))      # noqa: E712
    rows = db.scalars(select(Job).where(Job.status == "open", Job.deadline_at > M.now_ms(), Job.platform.in_(("glow", "both")),
                                        away_sql(Job.poster_id, u.id), Job.poster_id.not_in(select(M.User.id).where(M.User.suspended == True)),      # noqa: E712
                                        or_(Job.org_id.is_(None), Job.org_id.in_(ok_orgs)),
                                        or_(Job.title.ilike(_like(q), escape="\\"), Job.category.ilike(_like(q), escape="\\"), Job.location.ilike(_like(q), escape="\\")))
                      .order_by(Job.at.desc()).limit(limit * 2)).all()
    return [(j.id, j.title, " · ".join(x for x in (j.location, j.work_mode) if x), [j.title, j.category, j.location], {"at": j.at}) for j in rows]

def _businesses(db, u, q, limit):
    """Gap L362: businesses with a live public page (business_page.py, KV biz_prof live; a page may be unverified, it says so), by name; never one
    whose owner is blocked either way, suspended, leaving or deactivated (vibeloop4)."""
    from sqlalchemy import select
    from . import models_ads as A
    from .leaving import away_sql
    rows = db.execute(select(A.Advertiser.id, A.Advertiser.business_name, M.KV.value).join(M.KV, (M.KV.ns == "biz_prof") & (M.KV.key == A.Advertiser.id))
                      .where(A.Advertiser.status.in_(("pending", "verified")), A.Advertiser.business_name.ilike(_like(q), escape="\\"),
                             away_sql(A.Advertiser.owner_id, u.id), A.Advertiser.owner_id.not_in(select(M.User.id).where(M.User.suspended == True)))      # noqa: E712
                      .limit(limit * 2)).all()
    return [(i, name, "@" + str(v.get("handle")) if v.get("handle") else "", [name, str(v.get("handle") or "")], {}) for i, name, v in rows if isinstance(v, dict) and v.get("live")]

FINDERS = {"people": _people, "posts": _posts, "tags": _tags, "hoods": _hoods, "loops": _loops, "jobs": _jobs, "businesses": _businesses}
MODULE_TYPES = {"glow": ("people", "posts", "tags", "loops"), "hush": ("people", "hoods")}
MORE = ("jobs", "businesses")      # gap L362, Glow only, while features.searchMoreTypes is on (OFF)

def module_types(db: Session, u: M.User, module: str) -> tuple:
    from .realtime import feature
    return MODULE_TYPES[module] + (MORE if module == "glow" and feature(db, u, "searchMoreTypes") is True else ())


FILTERS = {"people": ("verified", "following", "state"), "posts": ("following", "since", "kind", "category", "sort"), "tags": (), "hoods": (), "loops": (), "jobs": (), "businesses": ()}

def applicable(type: str, module: str) -> list[str]:
    """Only filters that make sense for the chosen tab (spec §8)."""
    types = [t for t in MODULE_TYPES[module] if type in ("all", t)]
    return sorted({f for t in types for f in FILTERS[t]})

def _keep(db: Session, u: M.User, x: dict, flt: dict, following: set) -> bool:
    if x["type"] == "people":
        if flt.get("verified") and not x.get("verified"): return False
        if flt.get("following") and x["id"] not in following: return False
        if flt.get("state") and (x.get("state") or "").upper() != flt["state"].upper(): return False
    if x["type"] == "posts":
        if flt.get("following") and x.get("authorId") not in following: return False
        if flt.get("since") and x.get("at", 0) < M.now_ms() - int(flt["since"]) * 86_400_000: return False
        if flt.get("kind") and x.get("kind") != flt["kind"]: return False
        if flt.get("category") and (x.get("category") or "").lower() != flt["category"].lower(): return False
    return True

def _expansions(db: Session, u: M.User, nq: str, module: str) -> list[str]:
    """Synonyms and the Latin spelling of the query, never through a word that can't be typed (restricted, or sensitive under safe search)."""
    from .indic_search import more
    from .safe_search import active, sensitive_terms
    no = [w for w in restricted(db, module) + (sensitive_terms(db) if active(db, u) else []) if w]      # what can't be typed isn't reached through another word either
    syn = [x for x in expand(db, nq, module) if not any(w in n3(x) for w in no)]
    syn += [x for x in more(db, u, nq, no) if x not in syn]      # its Latin spelling (OFF)
    return syn


def _collect(db: Session, u: M.User, q: str, nq: str, types: list[str], syn: list[str], limit: int) -> dict:
    """Every finder for every term; each result keeps its best match level."""
    from .routes_search2 import norm
    raw = norm(q); best: dict = {}      # raw: with the joiners that Malayalam and Marathi names are stored with
    for t in types:
        for term, via in [(nq, False)] + ([(raw, False)] if ZW.search(raw) else []) + [(s, True) for s in syn]:
            for rid, title, sub, fields, extra in FINDERS[t](db, u, term, limit):
                lv = level(nq if term == raw else term, fields, via)
                if lv is None: continue
                k = (t, rid)
                if k not in best or RANK[lv] < RANK[best[k]["match"]]:
                    best[k] = {"type": t, "id": rid, "title": title, "sub": sub, "match": lv, **extra}
    return best


def _hide_in_hush(db: Session, u: M.User, best: dict) -> None:
    """Hidden in Hush: friends only, as GET /users/lookup."""
    if not (ids := [i for t, i in best if t == "people"]): return
    from sqlalchemy import select
    from .routes_chat import prof
    mine = set(db.scalars(select(M.Friend.friend_id).where(M.Friend.user_id == u.id, M.Friend.friend_id.in_(ids))))
    for x in db.scalars(select(M.User).where(M.User.id.in_(ids))):
        if prof(x)["hidden"] and x.id not in mine: del best["people", x.id]


def _ordered(db: Session, u: M.User, nq: str, best: dict, types: list[str], module: str, sort: str) -> list[dict]:
    key = {"relevant": lambda x: (RANK[x["match"]], types.index(x["type"])),
           "recent": lambda x: (types.index(x["type"]), -x.get("at", 0)),
           "popular": lambda x: (types.index(x["type"]), -x.get("popularity", 0))}[sort]
    items = sorted(best.values(), key=key)
    if module == "glow" and sort == "relevant":
        from . import ai_search; items = ai_search.reorder(db, u, nq, items, RANK, types)   # R71: learned order inside a match level (OFF)
    return items


def _strong_weak(items: list[dict]) -> tuple[list[dict], list[dict]]:
    strong = [x for x in items if x["match"] not in ("typo",) and not (x["match"] == "synonym" and any(y["match"] == "exact" for y in items))]
    weak = [x for x in items if x not in strong]
    if not strong: strong, weak = [], items  # nothing really matched: everything found is shown as related, apart
    return strong, weak


def run(db: Session, u: M.User, q: str, type: str, module: str, limit: int, flt: dict | None = None) -> dict:
    flt = {k: v for k, v in (flt or {}).items() if v not in (None, "", False)}
    nq = n3(q)
    if not nq: raise HTTPException(400, "Empty query")
    if any(r and r in nq for r in restricted(db, module)):
        return {"q": q, "normalized": nq, "expandedWith": [], "results": [], "related": [], "restricted": True}
    syn = _expansions(db, u, nq, module)
    from .v2common import sides_shut
    shut = sides_shut(db, u); types = [t for t in module_types(db, u, module) if type in ("all", t) and t not in shut]
    best = _collect(db, u, q, nq, types, syn, limit)
    if module == "hush": _hide_in_hush(db, u, best)
    if flt:
        from sqlalchemy import select as _sel
        following = set(db.scalars(_sel(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == "follow"))) if flt.get("following") else set()
        best = {k: v for k, v in best.items() if _keep(db, u, v, flt, following)}
    strong, weak = _strong_weak(_ordered(db, u, nq, best, types, module, flt.get("sort", "relevant")))
    return {"q": q, "normalized": nq, "expandedWith": syn, "results": strong[:limit * len(types)], "related": weak[:limit],
            "filters": {"applicable": applicable(type, module), "applied": flt}}

@router.get("/search/v3")
@search_follows
def search_v3(req: Request, q: str = Query(..., min_length=1, max_length=60), type: Literal["all", "people", "posts", "tags", "hoods", "loops", "jobs", "businesses"] = "all",
              module: Literal["glow", "hush"] = "glow", limit: int = Query(10, ge=1, le=40), save: bool = False, private: bool = False,
              verified: bool = False, following: bool = False, state: str | None = Query(None, pattern=r"^[A-Za-z]{2,4}$"),
              since: int | None = Query(None, ge=1, le=3650), kind: str | None = Query(None, pattern=r"^(thought|photo|carousel|motion|audio)$"),
              category: str | None = Query(None, max_length=30), sort: Literal["relevant", "recent", "popular"] = "relevant",
              u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Filters (spec §8) apply only where they make sense (`filters.applicable`). private=1: nothing is saved or logged
    against you (private search mode)."""
    import time
    from .ratelimit import enforce_write, client_ip
    enforce_write("search", u.id, client_ip(req))
    t0 = time.perf_counter()
    out = run(db, u, q, type, module, limit, {"verified": verified, "following": following, "state": state, "since": since, "kind": kind,
                                               "category": category, "sort": sort if sort != "relevant" else None})
    from .safe_search import apply as _safe; out = _safe(db, u, out)  # EM-13-098
    from . import search_ux
    search_ux.log(db, u, out, module, int((time.perf_counter() - t0) * 1000), private)
    if module == "glow" and out.get("results") and not private:   # private search: nothing is kept against you, no click token either
        from . import ai_search
        if ai_search.ai.on(db, u, ai_search.NAME, "glow"): out["clickToken"] = ai_search.token(u, out["normalized"], out["results"])   # R71 (OFF)
    if save and not private and not out.get("restricted") and not search_ux.prefs(u)["historyPaused"]:
        from .routes_search2 import save_history
        save_history(db, u, out["normalized"], module)
    db.commit()
    return out


# ---------------- admin ----------------
def _clean_groups(v) -> list[list[str]]:
    if not isinstance(v, list) or len(v) > 2000: raise HTTPException(400, "synonyms: a list of groups (≤ 2000)")
    out = []
    for g in v:
        if not isinstance(g, list) or not 2 <= len(g) <= 20: raise HTTPException(400, "Each group lists 2–20 words")
        w = list(dict.fromkeys(n3(str(x)) for x in g if n3(str(x))))
        if len(w) < 2 or any(len(x) > 40 for x in w): raise HTTPException(400, "Words are 1–40 characters, at least 2 per group")
        out.append(w)
    return out

@router.get("/admin/search/synonyms")
def get_syn(module: Literal["glow", "hush"] = "glow", a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    return {"module": module, "groups": synonyms(db, module)}

@router.put("/admin/search/synonyms")
def put_syn(b: dict, module: Literal["glow", "hush"] = "glow", a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    groups = _clean_groups(b.get("groups"))
    cur = dict(_kv(db, "synonyms", {})); cur[module] = groups
    db.merge(M.KV(ns="search", key="synonyms", value=cur)); audit(db, a.handle, "search.synonyms", f"{module} {len(groups)} groups"); db.commit()
    return {"module": module, "groups": groups}

@router.get("/admin/search/restricted")
def get_res(module: Literal["glow", "hush"] = "glow", a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    return {"module": module, "words": restricted(db, module)}

@router.put("/admin/search/restricted")
def put_res(b: dict, module: Literal["glow", "hush"] = "glow", a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    words = b.get("words")
    if not isinstance(words, list) or len(words) > 5000: raise HTTPException(400, "words: a list (≤ 5000)")
    w = sorted({n3(str(x)) for x in words if 2 <= len(n3(str(x))) <= 40})
    cur = dict(_kv(db, "restricted", {}))
    if set(cur.get(module) or []) - set(w):
        from .settings_guard import need; need(db, a, "moderation.write", "Taking words off the list")
    cur[module] = w
    db.merge(M.KV(ns="search", key="restricted", value=cur)); audit(db, a.handle, "search.restricted", f"{module} {len(w)} words"); db.commit()
    return {"module": module, "words": w}

@router.get("/admin/search/test")
def test_search(q: str = Query(..., min_length=1, max_length=60), module: Literal["glow", "hush"] = "glow", a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    """Preview what search returns for this query, as seen by the staff member running it."""
    return run(db, a, q, "all", module, 10)


def _insert_ignore(db: Session, ns: str, key: str, value: dict) -> bool:
    """True when this call made the row (two at once: only one wins)."""
    from sqlalchemy.dialects import postgresql, sqlite
    ins = (postgresql if db.bind.dialect.name == "postgresql" else sqlite).insert
    return db.execute(ins(M.KV).values(ns=ns, key=key, value=value).on_conflict_do_nothing().returning(M.KV.key)).first() is not None   # RETURNING: a row only when this call made it
