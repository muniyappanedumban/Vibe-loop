"""Speed, 17 Dec: the quicker ways give the same answers as the slow ones."""
import asyncio, json, random, re
from types import SimpleNamespace as NS
import pytest
from sqlalchemy import select
from starlette.routing import Match, Route
from app import config_resolver as R, models as M, ranking as RK, reqcache as RC
from app.cache import Cache, cache
from app.db import SessionLocal, among


def _flat(routes, out):
    for r in routes:
        if callable(getattr(r, "effective_candidates", None)): _flat(r.effective_candidates(), out)
        else: out.append((getattr(r, "path", None) or getattr(getattr(r, "starlette_route", None), "path", ""), sorted(getattr(r, "methods", None) or getattr(getattr(r, "starlette_route", None), "methods", None) or ["GET"])))
    return out


def _first_match(router, path, method):
    scope = {"type": "http", "path": path, "method": method, "root_path": "", "headers": []}
    part = None
    for r in router.routes:
        m, _ = r.matches(scope)
        if m == Match.FULL: return id(r), "full"
        if m == Match.PARTIAL and part is None: part = id(r), "partial"
    return part


def test_every_address_finds_the_same_route():
    from app.main import app
    import app.route_index as RI
    words = [(r, RI._words(r)) for r in app.router.routes]
    known = set().union(*(w for _, w in words if w)); known |= {(one, "") for one, _ in known}
    assert sum(w is not None for _, w in words) > 100      # the index does something
    paths = {(re.sub(r"\{[^}]*\}", "x1", p), m) for p, ms in _flat(app.router.routes, []) if p for m in ms}
    paths |= {("/nothing/here", "GET"), ("/", "GET"), ("//feed", "GET"), ("/feed/", "GET"), ("/feed", "DELETE"), ("/@someone", "GET"), ("/me", "GET"), ("/me/", "GET"), ("/me/no-such-page", "GET"), ("/admin/users/", "GET"), ("", "GET")}
    assert len(paths) > 1000
    for p, m in sorted(paths):
        few = NS(routes=RI.few(words, RI.place(p, known)))
        assert _first_match(app.router, p, m) == _first_match(few, p, m), (p, m)
    assert len(RI.few(words, RI.place("/me/access", known))) < 20 < len([1 for _, w in words if w and any(one == "me" for one, _ in w)])      # one look for a page, not hundreds
    # A stranger's made-up addresses share one answer each: the lists don't grow with what is asked.
    assert {RI.place(f"/{x}/y", known) for x in ("wp-admin", "zzz", ".env")} == {("", "")} and len({RI.place(f"/me/zz{x}", known) for x in range(9)}) == 1


def test_wrong_method_and_unknown_address_answer_as_before(client):
    r = client.delete("/feed"); assert r.status_code in (401, 405) and client.get("/nothing/here").status_code == 404
    assert client.get("/health/live").status_code == 200


@pytest.mark.timeout(300)   # about 10,000 requests in all, twice over: slow by nature, not stuck
@pytest.mark.parametrize("part", range(4))
def test_handler_rights_and_errors_are_the_same_with_and_without_the_index(client, riya, monkeypatch, part):
    """Every address: asked signed out, the admin's ones also by an ordinary person, and with a method it doesn't have."""
    from app.main import app
    from app import ratelimit as RL
    monkeypatch.setattr(RL.limiter, "hit", lambda *a, **k: 0)
    flat = _flat(app.router.routes, []); ways: dict = {}
    for p, ms in flat: ways.setdefault(re.sub(r"\{[^}]*\}", "x1", p), set()).update(ms)
    quick = type(app.router); slow = quick.__mro__[1]; assert quick.__name__ == "Indexed"
    asks = [("GET", p, None) for p, ms in ways.items() if "GET" in ms and not p.startswith(("/ws", "/openapi", "/docs", "/redoc"))]
    asks += [("GET", p, riya) for p, ms in ways.items() if "GET" in ms and p.startswith("/admin")]
    asks += [(next(m for m in ("PATCH", "DELETE", "PUT") if m not in ms), p, None) for p, ms in ways.items() if p.startswith("/") and not {"PATCH", "DELETE", "PUT"} <= ms]
    whole = len(asks); assert whole > 2000; asks = asks[part::4]
    asks += [("GET", "/nothing/here", None), ("GET", "/feed/", None), ("GET", "/admin/nothing", riya)]
    def all_of(cls):
        out = []; monkeypatch.setattr(app.router, "middleware_stack", cls.app.__get__(app.router))
        for m, p, h in asks:
            r = client.request(m, p, headers=h or {}, follow_redirects=False); out.append((m, p, bool(h), r.status_code, r.headers.get("allow")))
        return out
    a, b = all_of(slow), all_of(quick); assert len(a) >= whole // 4
    assert a == b, [x for x in zip(a, b) if x[0] != x[1]][:10]
    codes = {x[3] for x in a}; assert {401, 403, 404, 405} <= codes, codes
    assert not [x for x in b if x[1].startswith("/admin/") and x[0] == "GET" and x[3] == 200], "an admin page open to others"


def test_one_process_sees_what_another_changed_at_once():
    class Shared(dict):      # what Redis does, for two caches standing for two workers
        def get(self, k): return dict.get(self, k)
        def set(self, k, v, px=None): self[k] = v.encode()
        def delete(self, *ks): [self.pop(k, None) for k in ks]
        def incr(self, k): self[k] = str(int(self.get(k) or 0) + 1).encode(); return int(self[k])
    r = Shared(); one, two = Cache("redis://x"), Cache("redis://x"); one.r = two.r = r
    one.put("cfg:meta", {"v": 1}, 60); assert one.shared("cfg:meta") == two.shared("cfg:meta") == {"v": 1}
    two.put("cfg:meta", {"v": 2}, 60); assert one.shared("cfg:meta") == {"v": 2}
    two.delete("cfg:meta"); assert one.shared("cfg:meta") is None


def test_for_you_keeps_its_order_and_two_of_one_writer_a_page(client, riya, monkeypatch):
    real = RK.diversify
    with SessionLocal() as db:
        now = M.now_ms(); who = list(db.scalars(select(M.User.id).where(M.User.suspended == False).limit(5)))  # noqa: E712
        for i in range(90): db.add(M.Post(id=f"sp{i}", author_id=who[i % len(who)], kind="thought", text=f"words {i}", interest=["food", "art", "cars"][i % 3], at=now - i * 60_000))
        db.commit()
    def pages():
        out, cur = [], None
        for _ in range(4):
            r = client.get("/feed/v2", headers=riya, params={"mode": "foryou", **({"cursor": cur} if cur else {})}); assert r.status_code == 200
            out.append([x["id"] for x in r.json()["items"]]); cur = r.json()["next"]
            if not cur: break
        return out
    start = M.now_ms(); monkeypatch.setattr(M, "now_ms", lambda: start)
    quick = pages(); monkeypatch.setattr(RK, "diversify", lambda ranked, cfg, upto=None: real(ranked, cfg)); assert quick == pages() and len(quick) > 2
    flat = [i for pg in quick for i in pg]; assert len(flat) == len(set(flat))


def test_a_suspended_persons_live_is_not_listed(client, riya):
    with SessionLocal() as db:
        other = db.scalar(select(M.User).where(M.User.id != "usr_riya", M.User.role == "creator", M.User.suspended == False))  # noqa: E712
        db.add(M.LiveEvent(id="lv_speed", author_id=other.id, title="Speed live", at=M.now_ms() + 3_600_000, hue=1, status="scheduled", audience="public")); db.commit(); oid = other.id
    def listed(): return "lv_speed" in [x["id"] for x in client.get("/bootstrap", headers=riya).json()["social"]["lives"]]
    assert listed()
    with SessionLocal() as db: db.get(M.User, oid).suspended = True; db.commit()
    assert not listed()


def test_the_first_posts_are_the_same_when_only_those_are_asked_for():
    rnd = random.Random(7); cfg = {"pageSize": 20, "maxPerAuthorPerPage": 2, "maxSameCategoryRun": 3}
    for n in (0, 5, 60, 300):
        ps = [NS(id=i, author_id=f"a{rnd.randrange(12)}", interest=rnd.choice(["food", "art", None, "cars"])) for i in range(n)]
        whole = RK.diversify(ps, cfg)
        for upto in (0, 20, 40, 400):
            part = RK.diversify(ps, cfg, upto)
            assert part[:upto] == whole[:upto] and sorted(p.id for p in part) == sorted(p.id for p in ps)


def test_the_shared_settings_are_never_changed_and_a_copy_is_the_callers_own(client, riya):
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); R.resolve(db, u)
        assert cache.parsed
        a = R.resolve(db, u); a["features"]["e2ee"] = "spoilt"; a["languages"]["strings"]["x"] = "spoilt"; a["nav"].clear()
        b = R.resolve(db, u); assert b["features"]["e2ee"] != "spoilt" and "x" not in b["languages"]["strings"] and b["nav"]
        f = R.features_of(db, u); assert f == b["features"]; f.clear(); assert R.features_of(db, u)
    for p in ("/app-config", "/bootstrap", "/feed/v2", "/feed", "/conv"): assert client.get(p, headers=riya).status_code == 200
    # Each shared object still says exactly what its stored text says. Comparing with the text kept above failed on a slow run: the entry had
    # ended meanwhile and was stored anew, which is allowed; changing a shared object is not.
    assert cache.parsed and all(v[1] == json.loads(v[0]) for v in cache.parsed.values())


def test_a_new_text_is_read_at_once():
    c = Cache(None); c.put("k", {"a": 1}, 60); one = c.shared("k"); assert c.shared("k") is one
    c.put("k", {"a": 2}, 60); assert c.shared("k") == {"a": 2}
    c.delete("k"); assert c.shared("k") is None


def test_within_one_request_a_write_is_seen():
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); tok = RC.begin()
        try:
            key = "loops"; was = R.features_of(db, u).get(key); assert was is True
            db.merge(M.KV(ns=R.USER_NS, key=u.id, value={"features": {key: False}})); db.commit()
            assert R.features_of(db, u)[key] is False
            db.delete(db.get(M.KV, (R.USER_NS, u.id))); db.commit(); assert R.features_of(db, u)[key] is True
        finally: RC.end(tok)


def test_a_list_as_one_value_finds_the_same_rows():
    with SessionLocal() as db:
        ids = list(db.scalars(select(M.User.id).limit(5))) + ["nobody"]
        assert set(db.scalars(select(M.User.id).where(among(M.User.id, ids)))) == set(ids) - {"nobody"}
        assert db.scalars(select(M.User.id).where(among(M.User.id, []))).all() == []


def test_a_plain_answer_is_written_as_before():
    from app.plain_json import answer
    from datetime import date
    assert json.loads(answer({"a": [1, None, "ä"], "b": 1.5}).body) == {"a": [1, None, "ä"], "b": 1.5}
    assert json.loads(answer({"d": date(2026, 12, 17)}).body) == {"d": "2026-12-17"}


def test_the_index_is_made_before_the_first_visitor(monkeypatch):
    import inspect
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app import main, route_index as RI
    small = FastAPI()
    @small.get("/hello/you")
    def hello(): return {"ok": True}
    RI.install(small.router); RI.warm(small)
    def late(_): raise AssertionError("the index was made by a visitor")
    monkeypatch.setattr(RI, "_words", late)
    assert TestClient(small).get("/hello/you").json() == {"ok": True}
    src = inspect.getsource(main.lifespan); assert 0 < src.index("_warm(_app)") < src.index("yield")
    RI.warm(FastAPI())      # without an index: nothing to do
