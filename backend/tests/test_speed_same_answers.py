"""Speed, 17 Dec: the quicker ways give the same answers as the slow ones."""
import asyncio, json, random, re
from types import SimpleNamespace as NS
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
    assert sum(w is not None for _, w in words) > 100      # the index does something
    paths = {(re.sub(r"\{[^}]*\}", "x1", p), m) for p, ms in _flat(app.router.routes, []) if p for m in ms}
    paths |= {("/nothing/here", "GET"), ("/", "GET"), ("//feed", "GET"), ("/feed/", "GET"), ("/feed", "DELETE"), ("/@someone", "GET")}
    assert len(paths) > 1000
    for p, m in random.Random(1).sample(sorted(paths), 700):
        seg = p.split("/", 2)[1] if p.startswith("/") else ""
        few = NS(routes=[r for r, w in words if w is None or seg in w])
        assert _first_match(app.router, p, m) == _first_match(few, p, m), (p, m)


def test_wrong_method_and_unknown_address_answer_as_before(client):
    assert client.delete("/feed").status_code in (401, 405) and client.get("/nothing/here").status_code == 404
    assert client.get("/health/live").status_code == 200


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
        kept = {k: json.dumps(v[1], sort_keys=True) for k, v in cache.parsed.items()}; assert kept
        a = R.resolve(db, u); a["features"]["e2ee"] = "spoilt"; a["languages"]["strings"]["x"] = "spoilt"; a["nav"].clear()
        b = R.resolve(db, u); assert b["features"]["e2ee"] != "spoilt" and "x" not in b["languages"]["strings"] and b["nav"]
        f = R.features_of(db, u); assert f == b["features"]; f.clear(); assert R.features_of(db, u)
    for p in ("/app-config", "/bootstrap", "/feed/v2", "/feed", "/conv"): assert client.get(p, headers=riya).status_code == 200
    assert all(json.dumps(v[1], sort_keys=True) == kept[k] for k, v in cache.parsed.items() if k in kept)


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
