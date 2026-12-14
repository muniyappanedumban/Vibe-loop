"""A lasting guard for post audiences (vibeloop1, after .coord/AUDIENCE_AUDIT.md): seed posts a stranger must never see (members-only,
Inner Circle, "only me", and a public post on a private account), switch every non-staff feature on, and call every GET route the app
has (its own route list, so new routes are covered) as a stranger. The hidden posts' text must never come back, and their ids only where
the address itself names them. A visible control post proves the sweep reaches post content."""
import re
import secrets

import pytest
from fastapi.routing import APIRoute

from app import models as M
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from app.feature_registry import META
from app.main import app
from tests.conftest import login

pytestmark = pytest.mark.usefixtures("dated")
MARK = "AUDSWEEP" + secrets.token_hex(4)
SKIP = ("/admin", "/ws", "/docs", "/openapi", "/redoc", "/metrics", "/health")
POSTISH = re.compile(r"^(pid|post_id|postId|did|drop_id|dropId|id)$")
USERISH = re.compile(r"^(uid|user_id|userId|cid|creator_id|aid|author_id|owner|who)$")
NAMEISH = re.compile(r"^(handle|username|name)$")


def routes():
    """Every GET address, also inside included routers (the same walk as test_staff_security)."""
    def walk(rs):
        for r in rs:
            if isinstance(r, APIRoute):
                if "GET" in r.methods: yield r.path
            elif (inner := getattr(r, "original_router", None) or getattr(r, "router", None)) is not None: yield from walk(inner.routes)
            elif getattr(r, "path", None) and getattr(r, "methods", None) and "GET" in r.methods: yield r.path
    return sorted({p for p in walk(app.routes) if not p.startswith(SKIP)})


@pytest.fixture
def seeded(monkeypatch):
    for k, m in META.items():
        if m[2] != "staff": monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()
    hid, posts = {}, []
    with SessionLocal() as db:
        a, b = db.get(M.User, "usr_riya"), db.get(M.User, "u1")      # a: public account; b: made private
        b.profile = {**(b.profile or {}), "social_private": True}
        for aud, who in (("members", a), ("circle", a), ("quiet", a), ("public", b)):
            p = M.Post(author_id=who.id, kind="text", text=f"{MARK} hidden {aud}", audience=aud); db.add(p); db.flush(); hid[aud] = p.id; posts.append(p.id)
        ctl = M.Post(author_id=a.id, kind="text", text=f"{MARK} visible control", audience="public"); db.add(ctl); db.flush()
        handles = {"a": a.handle, "b": b.handle}; db.commit()
    yield hid, ctl.id, handles
    ids = [*posts, ctl.id]
    with SessionLocal() as db:
        from sqlalchemy import or_
        db.query(M.KV).filter(or_(*[M.KV.key.contains(i, autoescape=True) for i in ids])).delete(synchronize_session=False)      # view counts and markers GETs wrote
        db.query(M.Post).filter(M.Post.id.in_(ids)).delete(synchronize_session=False)
        b = db.get(M.User, "u1"); b.profile = {k: v for k, v in (b.profile or {}).items() if k != "social_private"}; db.commit()
    cache.clear()      # nothing resolved with every feature on outlives this test


def fill(path, choice):
    def one(m):
        n = m.group(1)
        if POSTISH.match(n): return choice["post"]
        if NAMEISH.match(n): return choice["name"]
        return choice["user"]
    return re.sub(r"\{([^}:]+)(?::[^}]+)?\}", one, path)


@pytest.mark.timeout(480)   # walks every GET route as a stranger (~170 s locally); CI default 120 s cut it off
def test_no_get_route_shows_a_stranger_a_hidden_post(client, seeded):
    hid, ctl, handles = seeded
    stranger = login(client, "u4@demo.vibeloop.app")
    c = type(client)(app, raise_server_exceptions=False)
    choices = [{"post": pid, "user": uid, "name": handles["a" if uid == "usr_riya" else "b"]}
               for pid in [*hid.values(), ctl] for uid in ("usr_riya", "u1")]
    leaks, saw_control, sent, codes = [], False, 0, {}
    for path in routes():
        tries = choices if "{" in path else [choices[0]]
        seen = set()
        for ch in tries:
            url = fill(path, ch)
            if url in seen: continue
            seen.add(url)
            r = c.get(url, headers=stranger); sent += 1; codes[r.status_code] = codes.get(r.status_code, 0) + 1
            body = r.text
            if f"{MARK} visible control" in body: saw_control = True
            for aud, pid in hid.items():
                if f"{MARK} hidden {aud}" in body or (pid in body and pid not in url): leaks.append(f"{url} [{r.status_code}] shows the {aud} post")
    n = len(routes())      # 892 GET routes and about 1400 requests on 11 Dec; a walk that finds few routes proves nothing
    assert n >= 500, f"only {n} GET routes found: the route walk is broken"
    assert saw_control, "the sweep never reached post content: the canary would not be caught"
    assert not leaks, "\n".join(sorted(set(leaks))[:40])
