"""Scale readiness for 1M-10M people (owner's top worry; vibeloop8, runner vibeloop6). Every failure names the endpoint.

(1) Query counts: each hot read costs the same number of SQL queries with 12 more rows behind it (no N+1).
(2) Lists are bounded: every GET that takes a page size caps it; hot lists return at most their cap and page on.
(4) Writes are rate limited: the hot write routes carry a write_limit bucket, and one bucket really answers 429.
(3) EXPLAIN index checks live in tests/test_scale_explain.py (vibeloop6)."""
import inspect
import pytest
from sqlalchemy import event
from fastapi.routing import APIRoute
from app import models as M
from app.db import SessionLocal, engine
from app.security import make_access

import os
SERIAL = pytest.mark.skipif(int(os.environ.get("PYTEST_XDIST_WORKER_COUNT", "1") or 1) > 1,
                            reason="query counts compare two measurements of a shared database: other xdist workers write between them; run this file with -n 0")
N = 12          # rows added: an N+1 would add >= N queries
SLACK = 2       # allowed wobble (a cache filled on one side, a lazy config read); far below N


def count(fn) -> int:
    n = [0]
    def hook(*a): n[0] += 1
    event.listen(engine, "before_cursor_execute", hook)
    try: fn()
    finally: event.remove(engine, "before_cursor_execute", hook)
    return n[0]


def steady(fn) -> int:
    """The fewest queries of three identical requests: a cache that expires inside one of them (the config cache lives 5 s) is not a query per row; an N+1 is in all three."""
    return min(count(fn) for _ in range(3))


def person(uid: str) -> dict:
    with SessionLocal() as db:
        db.merge(M.User(id=uid, email=f"{uid}@t.example", handle=f"@{uid}", name=uid, role="user", password_hash="!x")); db.commit()
        return {"Authorization": f"Bearer {make_access(db.get(M.User, uid))}"}


def grow(client, riya, lo=0, hi=N):
    """Rows lo..hi-1 of everything around riya: authors she follows, their posts (#scaletest), comments by others, notices, one group chat."""
    hs = [person(f"usr_scale{i}") for i in range(lo, hi)]
    with SessionLocal() as db:
        for i in range(lo, hi):
            uid = f"usr_scale{i}"
            db.add(M.Post(id=f"p_scale{i}", author_id=uid, kind="thought", text=f"scale walk number {i} #scaletest", tags=["scaletest"]))
            db.add(M.Edge(user_id="usr_riya", kind="follow", target=uid))
            db.add(M.Notice(user_id="usr_riya", kind="like", title=f"{uid} liked your post", route="Post", params={"id": "x", "by": uid}))
        db.flush()
        for i in range(lo, hi): db.add(M.Comment(post_id=f"p_scale{i}", by=f"usr_scale{max(lo, (i + 1) % hi)}", text="nice"))
        db.commit()
    cid = client.post("/conv", headers=riya, json={"members": [f"usr_scale{i}" for i in range(lo, hi)], "group": True, "name": f"Scale {lo}"}).json().get("id")
    for i, h in enumerate(hs):
        if cid: client.post(f"/conv/{cid}/messages", headers=h, json={"text": f"hello {i}"})
    return cid


SEEN = {"/notices": "usr_scale", "/users/usr_scale0/posts": "p_scale0", "/search/v2?q=scale&type=all": "p_scale", "/feed/v2?mode=circle": "p_scale"}


HOT = ["/feed/v2", "/feed/v2?mode=trending", "/feed/v2?mode=circle", "/bootstrap", "/conv", "/users/usr_scale0/posts", "/users/me/posts",
       "/search/v2?q=scale&type=all", "/notices"]


@SERIAL
def test_hot_reads_cost_the_same_queries_with_more_data(client, riya):
    def measure(path):
        client.get(path, headers=riya)                        # warm caches (config, ranking config, session)
        r = client.get(path, headers=riya); assert r.status_code == 200, f"{path}: {r.status_code} {r.text[:200]}"
        return steady(lambda: client.get(path, headers=riya))
    grow(client, riya, 0, 1)                                 # one of everything first: every hydration branch already runs in the baseline
    first = {p: measure(p) for p in HOT}
    cid = grow(client, riya, 1, N + 1)
    after = {p: measure(p) for p in HOT}
    for p, needle in SEEN.items():                           # a cached old page would look flat: the new rows must be in the answer
        assert needle in client.get(p, headers=riya).text, f"GET {p}: the {N} new rows are not in the answer (cached?), so its count proves nothing"
    bad = {p: (first[p], after[p]) for p in HOT if after[p] > first[p] + SLACK}
    assert not bad, f"queries grew with {N} more rows (N+1?): " + "; ".join(f"{p}: {a} -> {b}" for p, (a, b) in bad.items())
    assert cid, "/conv: could not open the group chat for the messages check"


@SERIAL
def test_chat_messages_cost_the_same_with_more_senders(client, riya):
    h1 = person("usr_scalem0")
    cid = client.post("/conv", headers=riya, json={"members": ["usr_scalem0"], "group": True, "name": "Scale msgs"}).json()["id"]
    client.post(f"/conv/{cid}/messages", headers=h1, json={"text": "first"})
    path = f"/conv/{cid}/messages"
    client.get(path, headers=riya); a = steady(lambda: client.get(path, headers=riya))
    hs = [person(f"usr_scalem{i}") for i in range(1, N + 1)]
    r = client.post(f"/conv/{cid}/members", headers=riya, json={"ids": [f"usr_scalem{i}" for i in range(1, N + 1)]})
    if r.status_code >= 400:
        with SessionLocal() as db:
            c = db.get(M.Conv, cid); c.members = list(dict.fromkeys([*(c.members or []), *[f"usr_scalem{i}" for i in range(1, N + 1)]])); db.commit()
    for i, h in enumerate(hs): client.post(path, headers=h, json={"text": f"m{i}"})
    client.get(path, headers=riya); b = steady(lambda: client.get(path, headers=riya))
    assert b <= a + SLACK, f"GET {path}: queries {a} -> {b} with {N} more senders (N+1?)"


# ---------- (2) bounded lists ----------
PAGE_PARAMS = ("limit", "pageSize", "size", "per_page", "perPage", "count", "n", "take", "top", "max", "pageLen", "first", "last")
MAX_PAGE = 500          # what a person's app can ask for in one page
MAX_STAFF = 1000        # staff and business desks (/admin, /business): a few people, bigger screens
PRICES = {("/shop/search", "max")}      # a highest price in paise, not a page size: that page has its own limit (le 60)
EXPORTS = {"/admin/audit.csv": "a staff download, streamed; capped at 50000"}


def _le(field) -> int | None:
    for m in getattr(field.field_info, "metadata", []) or []:
        for k in ("le", "lt"):
            if getattr(m, k, None) is not None: return int(getattr(m, k))
    return None


def all_routes(routes=None, prefix=""):
    """(path, APIRoute) for every route, also inside routers that newer FastAPI keeps wrapped (_IncludedRouter)."""
    if routes is None:
        from app.main import app; routes = app.routes
    for r in routes:
        if isinstance(r, APIRoute): yield prefix + r.path, r
        elif getattr(r, "original_router", None) is not None:
            yield from all_routes(r.original_router.routes, prefix + (getattr(r.include_context, "prefix", "") or ""))


def get_routes():
    return [(p, r) for p, r in all_routes() if "GET" in r.methods]


def test_every_page_size_is_capped():
    """A GET that takes a page size must cap it: Query(le=...) or a clamp in its body (min(<name>…) / page(<name>)). Otherwise ?limit=10000000 reads the table.
    Not covered here: a GET with no page parameter that returns a whole table; the hot ones are in CAPPED / the paging tests below."""
    import re
    bad = []
    for path, r in get_routes():
        src = None
        for q in r.dependant.query_params:
            if q.name not in PAGE_PARAMS and q.alias not in PAGE_PARAMS: continue
            if str in (getattr(getattr(q, 'field_info', None), 'annotation', None), *getattr(getattr(getattr(q, 'field_info', None), 'annotation', None), '__args__', ())): continue      # a text value (an id such as ?first=<comment>), not a page size
            if getattr(q.field_info, "annotation", None) in (str, str | None): continue      # text, not a size (GET /posts/{pid}/comments?first=<comment id>)
            if path in EXPORTS or (path, q.alias) in PRICES: continue
            le = _le(q)
            if le is not None and le <= (MAX_STAFF if path.startswith(("/admin", "/business")) else MAX_PAGE): continue
            src = src or inspect.getsource(r.endpoint)
            if re.search(rf"\b(?:min|page)\((?:int\(|max\(\s*1\s*,\s*)?{re.escape(q.name)}\b", src): continue        # clamped in the body (page() = min(limit, PAGE_MAX))
            bad.append(f"GET {path} ?{q.alias} (le={le})")
    assert not bad, "page size not capped: " + ", ".join(sorted(bad))


CAPPED = [("/notices?limit=100", 100), ("/conv?limit=100", 100), ("/towns?limit=1000", 100)]


@pytest.mark.parametrize("path,cap", CAPPED)
def test_hot_lists_return_at_most_their_cap(client, riya, path, cap):
    r = client.get(path, headers=riya)
    assert r.status_code in (200, 422), f"GET {path}: {r.status_code}"
    if r.status_code == 200:
        j = r.json(); items = j if isinstance(j, list) else (j.get("items") or j.get("results") or [])
        assert len(items) <= cap, f"GET {path}: {len(items)} rows > cap {cap}"


def test_notices_page_on_without_repeats(client, riya):
    with SessionLocal() as db:
        for i in range(25): db.add(M.Notice(user_id="usr_riya", kind="like", title=f"page {i}", at=1_700_000_000_000 + i // 3))   # shared milliseconds
        db.commit()
    seen, before, before_id = [], None, None
    for _ in range(20):
        q = "/notices?limit=7" + (f"&before={before}&beforeId={before_id}" if before is not None else "")
        r = client.get(q, headers=riya); assert r.status_code == 200, f"GET {q}: {r.status_code}"
        j = r.json(); items = j if isinstance(j, list) else j.get("items", [])
        assert len(items) <= 7, f"GET {q}: {len(items)} > 7"
        if not items: break
        seen += [x["id"] for x in items]; before, before_id = items[-1]["at"], items[-1]["id"]
    assert len(seen) == len(set(seen)), "GET /notices: keyset paging repeated a notice"
    assert sum(1 for x in seen if x) >= 25, "GET /notices: paging stopped early"


def test_feed_pages_are_bounded_and_move_on(client, riya):
    grow(client, riya)
    r = client.get("/feed/v2?mode=fresh", headers=riya); assert r.status_code == 200, f"/feed/v2: {r.status_code}"
    j = r.json(); items = j.get("items") or j.get("posts") or []
    from app import ranking as RK
    with SessionLocal() as db: size = int(RK.get_config(db)["pageSize"])
    assert len(items) <= size, f"GET /feed/v2: {len(items)} > pageSize {size}"
    nxt = j.get("next") or j.get("cursor")
    if nxt:
        r2 = client.get(f"/feed/v2?mode=fresh&cursor={nxt}", headers=riya).json(); items2 = r2.get("items") or r2.get("posts") or []
        assert not {x["id"] for x in items} & {x["id"] for x in items2}, "GET /feed/v2: the next page repeats posts"


# ---------- (4) rate limits on writes ----------
HOT_WRITES = [("POST", "/posts"), ("POST", "/posts/{pid}/comments"), ("POST", "/conv"), ("POST", "/conv/{cid}/messages"),
              ("POST", "/reports"), ("POST", "/status"), ("POST", "/towns/{tid}/channels/{cid}/messages"),
              ("POST", "/edges/{kind}/{target}"), ("POST", "/posts/{pid}/react"), ("POST", "/comments/{cid}/like"), ("POST", "/uploads"), ("POST", "/media"),
              ("POST", "/friends/request")]


def _deps(d, out):
    for s in d.dependencies:
        out.add(getattr(s.call, "__name__", "")); _deps(s, out)
    return out


def test_hot_writes_carry_a_write_limit():
    routes = {(m, p): r for p, r in all_routes() for m in r.methods}
    missing = [f"{m} {p}" for m, p in HOT_WRITES if (m, p) not in routes]
    assert not missing, f"hot write routes not found (renamed?): {missing}"
    def limited(r): return any(n.startswith("write_limit_") for n in _deps(r.dependant, set())) or "enforce_write(" in inspect.getsource(r.endpoint)
    bare = [f"{m} {p}" for m, p in HOT_WRITES if not limited(routes[(m, p)])]
    assert not bare, f"hot writes without a write_limit bucket: {bare}"


def test_comment_bucket_answers_429(client):
    from app.ratelimit import WRITE_LIMITS, limiter
    h = person("usr_scalerl")
    with SessionLocal() as db: db.add(M.Post(id="p_scalerl", author_id="usr_scalerl", kind="thought", text="rate me")); db.commit()
    per_user = WRITE_LIMITS["comment"][0]; codes = []
    try:
        words = ["lovely", "great", "nice", "super", "cool", "wow", "neat", "fine", "sweet", "grand", "bright", "calm"]
        for i in range(per_user + 1):
            text = f"{words[i % 12]} {words[(i * 5 + 1) % 12]} shot number {i} from {words[(i * 7 + 3) % 12]} hills"
            codes.append(client.post("/posts/p_scalerl/comments", headers=h, json={"text": text}).status_code)
    finally: limiter.reset()
    assert codes[-1] == 429, f"POST /posts/{{pid}}/comments: comment {per_user + 1} got {codes[-1]}, not 429 (codes {sorted(set(codes))})"
    assert all(c in (200, 201) for c in codes[:per_user]), f"POST /posts/{{pid}}/comments: not all of the first {per_user} were accepted ({sorted(set(codes[:per_user]))})"
    assert per_user < WRITE_LIMITS["comment"][1], "comment bucket: per-IP limit must be above per-person, or this test measures the IP bucket"


def test_react_limit_admin_key_wins(client, admin):
    """R96: limits.reactRatePerUser10m (default 300) is the admin's; set to 10, the 11th reaction is refused."""
    from app.ratelimit import limiter
    r = client.put("/admin/config/base", headers=admin, json={"limits": {"reactRatePerUser10m": 10}}); assert r.status_code == 200, r.text
    h = person("usr_scalerx")
    with SessionLocal() as db: db.add(M.Post(id="p_scalerx", author_id="usr_scalerx", kind="thought", text="react to me")); db.commit()
    keys = ["heart", "fire", "laugh", "touch", "clap", "boom"]
    try: codes = [client.post("/posts/p_scalerx/react", headers=h, json={"key": keys[i % 6]}).status_code for i in range(11)]
    finally: limiter.reset()
    assert all(c == 200 for c in codes[:10]) and codes[10] == 429, f"POST /posts/{{pid}}/react with limits.reactRatePerUser10m=10: {codes}"


def test_admin_limit_keys_are_clamped():
    from app.ratelimit import admin_limits
    import app.user_app as UA
    real = UA.setting
    try:
        UA.setting = lambda db, k, u=None: {"limits.reactRatePerUser10m": 1, "limits.reactRatePerIp10m": "x"}.get(k)
        assert admin_limits(None, "react") == (10, 30000)            # below the range → its floor; junk → the default
        from app.ratelimit import WRITE_LIMITS
        assert admin_limits(None, "comment") == WRITE_LIMITS["comment"][:2]   # R96 rate table: every bucket has keys now; unset → the code values
        assert admin_limits(None, "no_such_bucket") is None                  # an unknown bucket has no keys
    finally: UA.setting = real


# ---------- (1b) hot WRITES cost the same with more data (vibeloop2: writes weren't measured) ----------
@SERIAL
def test_hot_writes_cost_the_same_with_more_followers_and_comments(client, riya):
    """Posting, commenting, reacting and following must not do one query per follower / comment / reaction (fan-out goes to a job, not the request)."""
    from app.ratelimit import limiter
    h = person("usr_scalew"); fans = [f"usr_scalewf{i}" for i in range(N + 1)]
    for f in fans: person(f)
    with SessionLocal() as db:
        db.add(M.Edge(user_id=fans[0], kind="follow", target="usr_scalew")); db.add(M.Post(id="p_scalew", author_id="usr_scalew", kind="thought", text="base"))
        db.flush(); db.add(M.Comment(post_id="p_scalew", by=fans[0], text="c0")); db.commit()

    def writes(tag):
        out, codes = {}, {}
        def go(name, fn):
            r = {}
            out[name] = count(lambda: r.setdefault("r", fn())); codes[name] = r["r"].status_code
        go("POST /posts", lambda: client.post("/posts", headers=h, json={"kind": "thought", "text": f"write {tag}"}))
        go("POST /posts/{pid}/comments", lambda: client.post("/posts/p_scalew/comments", headers=riya, json={"text": f"a kind note {tag} today"}))
        go("POST /posts/{pid}/react", lambda: client.post("/posts/p_scalew/react", headers=riya, json={"key": {"w": "fire", "a": "heart", "b": "fire"}[tag]}))   # a change every time: fire→heart, then heart→fire
        client.post("/edges/follow/usr_scalew", headers=riya, json={"on": False})        # outside the count: so each measured follow is a real follow
        go("POST /edges/follow", lambda: client.post("/edges/follow/usr_scalew", headers=riya, json={"on": True}))
        bad = {k: c for k, c in codes.items() if c not in (200, 201)}
        assert not bad, f"writes refused, so their counts prove nothing: {bad}"
        limiter.reset(); return out

    writes("w")                                                   # warm caches
    a = writes("a")
    with SessionLocal() as db:
        for i, f in enumerate(fans[1:]):
            db.add(M.Edge(user_id=f, kind="follow", target="usr_scalew")); db.add(M.Comment(post_id="p_scalew", by=f, text=f"c{i}"))
        db.commit()
    for f in fans[1:]: client.post("/posts/p_scalew/react", headers={"Authorization": person(f)["Authorization"]}, json={"key": "clap"})
    limiter.reset()
    b = writes("b")
    bad = {k: (a[k], b[k]) for k in a if b[k] > a[k] + SLACK}
    assert not bad, f"writes grew with {N} more followers/comments/reactions (N+1 on the write path?): " + "; ".join(f"{k}: {x} -> {y}" for k, (x, y) in bad.items())
