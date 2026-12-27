"""Search v2: typo-tolerant people search, server-side hashtag / Loops / Hoods search, suggestions and search history.

Typo tolerance uses Postgres pg_trgm (`similarity`) when the extension is installed (migration a1c5e9b3d7f2+ creates it);
without it every query falls back to substring matching, so nothing breaks. The original /search stays unchanged.
Visibility rules match /search: suspended and blocked accounts never appear; posts go through feed can_see()."""
import unicodedata
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import String, BigInteger, select, func, or_, union_all, text, literal, literal_column
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .security import current_user
from .routes_feed import can_see

router = APIRouter()
from . import search_v3 as _S3  # noqa: E402  FSI-5 search v3
router.include_router(_S3.router)
from . import search_ux as _SUX  # noqa: E402  FSI-6 search history / saved / trending / feedback / log
from .glow_limits import lim
router.include_router(_SUX.router)

SIM = 0.3  # trigram similarity cut-off for "did you mean"


class SearchHistory(Base):
    """Per person AND per module (FSI-1): Hush searches never show up in Glow suggestions and vice versa."""
    __tablename__ = "search_history"
    user_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    module: Mapped[str] = mapped_column(String(5), primary_key=True, default="glow", server_default="glow")  # glow | hush
    q: Mapped[str] = mapped_column(String(60), primary_key=True)  # normalised (lower, trimmed)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms, index=True)


_trgm: dict[str, bool] = {}
def has_trgm(db: Session) -> bool:
    key = str(db.get_bind().url)
    if key not in _trgm:
        _trgm[key] = bool(db.execute(text("select 1 from pg_extension where extname = 'pg_trgm'")).first())
    return _trgm[key]

def esc(s: str) -> str:
    """For LIKE: the user's % _ and \\ are plain characters, not wildcards (use with escape="\\")."""
    return s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def lk(s: str) -> str: return f"%{esc(s)}%"


def norm(q: str) -> str: return " ".join(unicodedata.normalize("NFC", q).strip().lower().split())[:60]      # NFC: é and Indian vowel signs typed on any keyboard
_ONE = {unicodedata.normalize("NFD", c): c for c in map(chr, (*range(0x958, 0x960), 0x9DC, 0x9DD, 0x9DF, 0xA33, 0xA36, 0xA59, 0xA5A, 0xA5B, 0xA5E, 0xB5C, 0xB5D))}
def typed(q: str) -> list[str]:
    """q, and q with letters such as ड़ as ONE sign: NFC always takes them apart, but names are stored the way the keyboard wrote them."""
    one = q
    for two, c in _ONE.items(): one = one.replace(two, c)
    return list(dict.fromkeys((q, one)))
def has(col, q: str):
    """col (lower case) contains q. One or two letters have no trigram: only at the start of a word, so an index can still be read."""
    return or_(*(col.like(x, escape="\\") for t in typed(q) for x in ((lk(t),) if len(t) > 2 else (esc(t) + "%", f"% {esc(t)}%"))))
def tag_norm(t: str) -> str: return t.strip().lstrip("#").lower()


def here(u: M.User):
    """Accounts that are there for u at all: not suspended, not erased, not leaving, no block either way. (Oneself is.)"""
    from .leaving import LIST
    E = M.Edge
    return select(M.User.id).where(M.User.suspended == False, M.User.settings["deletedAt"].as_string().is_(None),  # noqa: E712
                                   or_(M.User.id == u.id, M.User.id.not_in(select(M.KV.key).where(M.KV.ns == LIST))),      # leaving: the same list leaving.py keeps, inside the query
                                   M.User.id.not_in(select(E.target).where(E.user_id == u.id, E.kind == "block")), M.User.id.not_in(select(E.user_id).where(E.target == u.id, E.kind == "block")))

def open_to(u: M.User):
    """The ONE answer for what somebody made (posts, tags, Loops): their account is here, and it isn't private, or u follows it, or it is u's own. Part of the same query."""
    from .private_account import private_rows
    return here(u).where(or_(M.User.id == u.id, ~func.coalesce(private_rows(), False), M.User.id.in_(select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == "follow"))))

def is_here(u: M.User):
    """here() as a condition on users itself: for a query that already reads M.User. `id IN (here(u))` read the whole users table per search
    (the database guesses one row for it and starts there): 2,000 people took 1.3 s, and it grew with the square of the accounts."""
    return here(u).whereclause

def is_open(col, u: M.User):
    """open_to() for the author of a row in hand: asked by primary key for each row that matches. OFFSET 0 keeps it a per-row question; as a
    plain IN or EXISTS the database turns it into a join that starts from every account."""
    return person_is(col, open_to(u).whereclause)

def person_is(col, *where):
    return select(literal(1)).select_from(M.User).where(M.User.id == col, *where).offset(literal_column("0")).correlate(col.expression.table).exists()

CAND, POOL, SCAN = 60, 2000, 50_000      # people per step · spellings compared · rows read where a column has no index


def people(db: Session, u: M.User, q: str, limit: int, where: tuple = ()) -> list[M.User]:
    """In steps that each read an index and stop: the exact name, people one knows, verified and other names that start so; only when these are
    too few also names that contain it, then close spellings. (Comparing the spelling of every account took longer with every new account.)"""
    from .leaving import leaving, away_sql
    handle, name = func.lower(M.User.handle), func.lower(M.User.name); es, hs = [esc(x) for x in typed(q)], esc(q.lstrip("@")); rows: dict[str, M.User] = {}
    like = lambda c, x: c.like(x, escape="\\")   # noqa: E731
    ok = (M.User.suspended == False, M.User.id != u.id, is_here(u), away_sql(M.User.id, u.id), *where)  # noqa: E712
    def add(*where, order=()):
        for x in db.scalars(select(M.User).where(*ok, *where).order_by(*order).limit(CAND)):
            if not leaving(x): rows.setdefault(x.id, x)
    short = len(hs) < 3      # one or two letters: many people, so each index (migration c4e6f8a0b2d5) is read in its own query and stops at CAND
    starts = [like(handle, hs + "%"), like(handle, "@" + hs + "%"), *(like(name, e + "%") for e in es)]; words = [like(name, "% " + e + "%") for e in es]
    inside = or_(has(handle, q), has(name, q))
    # one list, so the database starts from the people u knows and not from everybody with such a name
    mine = M.User.id.in_(union_all(select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == "follow"), select(M.Friend.friend_id).where(M.Friend.user_id == u.id)))
    add(or_(like(handle, hs), like(handle, "@" + hs), *(like(name, e) for e in es))); add(mine, inside); add(or_(*starts, *words), M.User.verified == True)      # noqa: E712  (IS TRUE wouldn't read the index of verified people)
    for s in (starts if short else [or_(*starts, *words)]): add(s)
    if len(rows) < limit and len(q) > 2: add(inside)
    from .indic_search import sounds
    if len(rows) < limit and (s := sounds(db, u, q)): add(*s)      # the same name in another script (OFF)
    if len(rows) < limit and len(q) > 2 and has_trgm(db):
        close = select(M.User.id).where(*ok, or_(handle.bool_op("%")(q), name.bool_op("%")(q))).limit(POOL)
        add(M.User.id.in_(close), order=(func.greatest(func.similarity(handle, q), func.similarity(name, q)).desc(), M.User.handle))
    return rank_people(db, u, q, list(rows.values()))[:limit]


def rank_people(db: Session, u: M.User, q: str, rows: list[M.User]) -> list[M.User]:
    """Priority order (top results first): exact @ID → @ID prefix → name prefix → people you know (friends, people you
    follow, people who follow you) → verified → popularity (followers, log-scaled) → closest spelling. The DB query
    finds candidates; this decides the order, so a famous stranger never outranks your exact match or your friend."""
    import math
    if not rows: return rows
    ids = [x.id for x in rows]; qb = q.lstrip("@"); fol: dict = {}
    i_follow = set(db.scalars(select(M.Edge.target).where(M.Edge.kind == "follow", M.Edge.user_id == u.id, M.Edge.target.in_(ids))))
    follows_me = set(db.scalars(select(M.Edge.user_id).where(M.Edge.kind == "follow", M.Edge.target == u.id, M.Edge.user_id.in_(ids))))
    friends = set(db.scalars(select(M.Friend.friend_id).where(M.Friend.user_id == u.id, M.Friend.friend_id.in_(ids))))
    def score(x: M.User) -> float:
        h = (x.handle or "").lstrip("@").lower(); n = (x.name or "").lower()
        s = 0.0
        if h == qb: s += 1000
        elif h.startswith(qb): s += 400
        if n == qb: s += 300
        elif n.startswith(qb) or any(w.startswith(qb) for w in n.split()): s += 200
        if qb in h or qb in n: s += 50
        if x.id in friends: s += 150
        if x.id in i_follow: s += 120
        if x.id in follows_me: s += 60
        if x.verified: s += 40
        s += 25 * math.log10(1 + fol.get(x.id, 0))
        return s
    pos = {x.id: i for i, x in enumerate(rows)}                         # DB order (similarity) breaks ties
    rows = sorted(rows, key=lambda x: (-score(x), pos[x.id]))[:CAND]      # followers are counted for these only
    fol.update(db.execute(select(M.Edge.target, func.count()).where(M.Edge.kind == "follow", M.Edge.target.in_([x.id for x in rows])).group_by(M.Edge.target)).all())
    return sorted(rows, key=lambda x: (-score(x), pos[x.id]))


MANY = 1000
def tags(db: Session, u: M.User, q: str, limit: int) -> list[dict]:
    """Hashtags used on visible posts, by number of posts. Matches prefix, then substring."""
    t = tag_norm(q)
    if not t: return []
    from .leaving import away_sql
    from .post_tags import PostTag, MAX_TAG
    t = t[:MAX_TAG]; T = PostTag.tag; names: list[str] = []
    def add(match):      # the most used of the first rows with such a tag; R104: post_tags, never the tags of every public post
        some = select(T.label("tag")).where(match, ~T.startswith("@")).limit(SCAN).subquery()
        names.extend(x for x in db.scalars(select(some.c.tag).group_by(some.c.tag).order_by(func.count().desc(), some.c.tag).limit(limit * 3)) if x not in names)
    add(T == t); add(T.like(esc(t) + "%", escape="\\"))
    if len(names) < limit and (len(t) > 2 or not names): add(T.like(lk(t), escape="\\"))
    if len(names) < limit and len(t) > 2 and has_trgm(db): add(T.bool_op("%")(t))      # "travle" → #travel
    if not names: return []
    # every visibility rule, through the join to posts; counted up to MANY, so a tag with a million posts costs no more than that
    seen = lambda x: select(func.count()).select_from(select(M.Post.id).join(PostTag, PostTag.post_id == M.Post.id).where(  # noqa: E731
        T == x, PostTag.post_id.in_(select(PostTag.post_id).where(T == x).order_by(PostTag.at.desc()).limit(20 * MANY)), M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.audience == "public", is_open(M.Post.author_id, u), away_sql(M.Post.author_id, u.id)).limit(MANY).subquery()).scalar_subquery()  # noqa: E712
    close = (lambda x: func.similarity(x, t)) if has_trgm(db) else (lambda x: literal(0.0))
    rows = [(x, *db.execute(select(seen(x), close(x))).one()) for x in names[:limit * 4]]
    # exact prefix first, then substring, then closest typo match; ties by popularity
    rows = sorted((r for r in rows if r[1]), key=lambda r: (not r[0].startswith(t), t not in r[0], -r[2], -r[1], r[0]))
    return [{"tag": f"#{r[0]}", "posts": r[1], **({"more": True} if r[1] >= MANY else {})} for r in rows[:limit]]


def _seen(db: Session, u: M.User, posts=()) -> tuple:
    """can_see()'s two preloads, once per request (scale suite: one author and one follow lookup per candidate was an N+1)."""
    ck = ("vl_search_seen", u.id)
    if ck not in db.info:
        from .routes_feed import my_circles
        from .routes_v6 import hidden_private
        db.info[ck] = (my_circles(db, u), hidden_private(db, u))
    db.info[ck][1].load(p.author_id for p in posts)
    return db.info[ck]


def tag_rows(db: Session, u: M.User, t: str, n: int, after: tuple[int, str] | None = None, for_everyone: bool = False) -> list[tuple[int, M.Post]]:
    """[(when, post)] with this tag, newest first; after: the place (when, post id) an earlier page ended. Ask tag_keep() who may see them.
    for_everyone: only public posts and the viewer's own, for an answer that names a row it doesn't show (a cursor)."""
    from .post_tags import PostTag
    from .leaving import away_sql
    # R104: the tag's rows in post_tags (index tag, at), newest first; every visibility rule stays on the joined post
    q = select(PostTag.at, M.Post).join(PostTag, PostTag.post_id == M.Post.id).where(PostTag.tag == t, M.Post.hidden == False, M.Post.publish_at.is_(None), away_sql(M.Post.author_id, u.id), is_open(M.Post.author_id, u))  # noqa: E712
    if for_everyone: q = q.where(or_(M.Post.audience == "public", M.Post.author_id == u.id))
    if after: q = q.where(PostTag.at <= after[0], or_(PostTag.at < after[0], M.Post.id < after[1]))
    return [(at, p) for at, p in db.execute(q.order_by(PostTag.at.desc(), M.Post.id.desc()).limit(n))]

def tag_keep(db: Session, u: M.User, t: str, cands: list[M.Post]) -> list[M.Post]:
    from .post_tags import MAX_TAG
    from .content_prefs import active, post_blocked
    prefs = active(db, u, "glow"); circles, hid = _seen(db, u, cands)
    return [p for p in cands if t in {tag_norm(x)[:MAX_TAG] for x in (p.tags or [])} and can_see(db, p, u, circles, hid) and not post_blocked(prefs, p)]

def tag_posts(db: Session, u: M.User, tag: str, limit: int) -> list[M.Post]:
    from .post_tags import MAX_TAG
    t = tag_norm(tag)[:MAX_TAG]; return tag_keep(db, u, t, [p for _, p in tag_rows(db, u, t, limit * 3)])[:limit]


def text_posts(db: Session, u: M.User, q: str, limit: int, where: tuple = ()) -> list[M.Post]:
    """Posts whose caption matches q (substring, or trigram-close when pg_trgm is on). Visibility via can_see().
    where: more conditions in the same query (a kind of post), so a narrow kind is never crowded out by others."""
    from .leaving import away_sql
    body = func.lower(M.Post.text)
    ok = (M.Post.hidden == False, M.Post.publish_at.is_(None), away_sql(M.Post.author_id, u.id), is_open(M.Post.author_id, u), *where)  # noqa: E712
    from .content_keywords import by_match, words_first
    cands = list(db.scalars(select(M.Post).where(*ok, has(body, q)).order_by(M.Post.at.desc()).limit(limit * (8 if words_first(db) else 3))))      # a wider choice when the best match goes first
    if len(cands) < limit and len(q) >= 4 and has_trgm(db):      # too few: a word of the caption spelt nearly so
        db.execute(text("SET LOCAL pg_trgm.word_similarity_threshold = 0.5"))
        # how near each one is comes from the pool itself: ordering the posts by it made the database work it out for every post there is (vibeloop2, 26 Dec)
        close = select(M.Post.id, func.word_similarity(q, body).label("near")).where(*ok, body.bool_op("%>")(q), M.Post.id.not_in([p.id for p in cands])).limit(POOL).subquery()
        cands += db.scalars(select(M.Post).join(close, close.c.id == M.Post.id).order_by(close.c.near.desc(), M.Post.at.desc()).limit(limit * 3))
    from .content_prefs import active, post_blocked
    prefs = active(db, u, "glow")
    circles, hid = _seen(db, u, cands)
    return by_match(db, [p for p in cands if can_see(db, p, u, circles, hid) and not post_blocked(prefs, p)], q)[:limit]      # keywordSignal (OFF): posts about these words first


def loops(db: Session, u: M.User, q: str, limit: int) -> list[M.Loop]:
    """A released Loop: its title, template and owner. Nothing of the drafts."""
    title = func.lower(M.Loop.title); hit = has(title, q)      # not named "match": after ";" ruff 0.8 reads it as a match statement (CI E9)
    if has_trgm(db) and len(q) > 2: hit = or_(hit, title.bool_op("%")(q))      # % reads the index; similarity() > 0.3 compared every row
    return db.scalars(select(M.Loop).where(M.Loop.status == "released", is_open(M.Loop.owner_id, u), hit).order_by(M.Loop.opened_at.desc()).limit(limit)).all()


def hoods(db: Session, q: str, limit: int, uid: str) -> list[M.Town]:
    """A closed Hood is found by its members only; with the invite code one joins it without searching."""
    name = func.lower(M.Town.name); hit = or_(has(name, q), has(func.lower(M.Town.about), q))
    if has_trgm(db) and len(q) > 2: hit = or_(hit, name.bool_op("%")(q))
    return db.scalars(select(M.Town).where(M.Town.suspended == False, or_(M.Town.open == True, M.Town.id.in_(select(M.TownMember.town_id).where(M.TownMember.user_id == uid))), hit).order_by(M.Town.open.desc(), M.Town.name).limit(limit)).all()  # noqa: E712


def person_json(x: M.User) -> dict:
    return {"id": x.id, "handle": x.handle, "name": x.name, "hue": x.hue, "verified": bool(getattr(x, "verified", False)), "avatar": x.avatar_social}

def save_history(db: Session, u: M.User, q: str, module: str = "glow"):
    from .search_pause import paused
    if paused(u): return
    from .adult import is_minor
    if is_minor(u): return      # L1500: what an under-18 searches for is not kept (as their views, routes_signals.record), so nothing profiles them
    from sqlalchemy.dialects.postgresql import insert as pg_insert
    db.execute(pg_insert(SearchHistory).values(user_id=u.id, module=module, q=q, at=M.now_ms())
               .on_conflict_do_update(index_elements=["user_id", "module", "q"], set_={"at": M.now_ms()}))
    mine = (SearchHistory.user_id == u.id) & (SearchHistory.module == module)
    from .search_ux import TYPING
    db.query(SearchHistory).filter(mine, SearchHistory.at >= M.now_ms() - TYPING, SearchHistory.q != q, func.left(q, func.length(SearchHistory.q)) == SearchHistory.q).delete(synchronize_session=False)      # the letters typed on the way to these words
    old = db.scalars(select(SearchHistory.q).where(mine).order_by(SearchHistory.at.desc()).offset(lim(db, u, "searchHistoryMax"))).all()
    if old: db.query(SearchHistory).filter(mine, SearchHistory.q.in_(old)).delete(synchronize_session=False)
    db.commit()


@router.get("/search/v2")
def search_v2(q: str = Query(..., min_length=1, max_length=60), type: Literal["all", "people", "tags", "posts", "loops", "hoods"] = "all",
              save: bool = False, limit: int = Query(10, ge=1, le=40), module: Literal["glow", "hush"] = "glow",
              u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """type=posts with q='#tag' (or a bare word) returns posts carrying that hashtag. save=1 records q in your history."""
    nq = norm(q)
    if not nq: raise HTTPException(400, "Empty query")
    from .v2common import sides_shut
    out: dict = {"q": q, "fuzzy": has_trgm(db)}; shut = sides_shut(db, u)
    if type in ("all", "people"): 
        from .profile_parts import together
        who = people(db, u, nq, limit); n = together(db, u, [x.id for x in who])
        out["people"] = [person_json(x) | ({"together": n[x.id]} if x.id in n else {}) for x in who]
    if type in ("all", "tags") and "tags" not in shut: out["tags"] = tags(db, u, nq, limit)
    if type in ("all", "posts") and "posts" not in shut:
        from .serial import posts_json
        found = tag_posts(db, u, nq, limit)
        if not nq.startswith("#"):  # plain words also search captions (typo-tolerant), tagged posts first
            seen = {p.id for p in found}
            found += [p for p in text_posts(db, u, nq, limit) if p.id not in seen][:max(0, limit - len(found))]
        out["posts"] = posts_json(db, found, u)
    if type in ("all", "loops") and "loops" not in shut: out["loops"] = [{"id": l.id, "title": l.title, "template": l.template, "ownerId": l.owner_id} for l in loops(db, u, nq, limit)]
    if type in ("all", "hoods") and "hoods" not in shut: out["hoods"] = [{"id": t.id, "name": t.name, "about": t.about, "hue": t.hue, "open": t.open} for t in hoods(db, nq, limit, u.id)]
    if save: save_history(db, u, nq, module)
    return out


@router.get("/search/suggest")
def suggest(q: str = Query(..., min_length=1, max_length=60), module: Literal["glow", "hush"] = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Type-ahead: up to 8 mixed suggestions (your past searches first, then people, tags, Hoods)."""
    nq = norm(q); out: list[dict] = []
    if not nq: return out      # only spaces: nothing to suggest (before, every person matched)
    for h in db.scalars(select(SearchHistory.q).where(SearchHistory.user_id == u.id, SearchHistory.module == module, SearchHistory.q.startswith(nq)).order_by(SearchHistory.at.desc()).limit(3)):
        out.append({"kind": "history", "text": h})
    out += [{"kind": "person", "text": x.handle, "id": x.id} for x in people(db, u, nq, 3)]
    out += [{"kind": "tag", "text": t["tag"]} for t in tags(db, u, nq, 3)]
    out += [{"kind": "hood", "text": t.name, "id": t.id} for t in hoods(db, nq, 2, u.id)]
    from .v2common import sides_shut
    shut = sides_shut(db, u); out = [s for s in out if s["kind"] not in shut]
    seen, dedup = set(), []
    for s in out:
        k = (s["kind"], s["text"].lower())
        if k not in seen: seen.add(k); dedup.append(s)
    return dedup[:8]


@router.get("/me/search-history")
def history(module: Literal["glow", "hush"] = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return [{"q": h.q, "at": h.at} for h in db.scalars(select(SearchHistory).where(SearchHistory.user_id == u.id, SearchHistory.module == module).order_by(SearchHistory.at.desc()).limit(lim(db, u, "searchHistoryMax")))]

@router.delete("/me/search-history")
def clear_history(q: str | None = None, module: Literal["glow", "hush", "all"] = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    qry = db.query(SearchHistory).filter(SearchHistory.user_id == u.id)
    if module != "all": qry = qry.filter(SearchHistory.module == module)
    if q is not None: qry = qry.filter(SearchHistory.q == norm(q))
    n = qry.delete(synchronize_session=False); db.commit()
    return {"deleted": n}
