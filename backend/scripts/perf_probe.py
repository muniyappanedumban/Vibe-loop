"""Perf probe (R185 §10 / R187 §26). Not part of the test suite: copy it into backend/tests as test_zz_perf_probe.py for one run, then remove it.
Seeds N_USERS followed people with posts and one live Blink each, then times /feed, /bootstrap (Blink tray) and /search/all
as riya: 5 warm-up calls, then RUNS timed calls; p50/p95 in ms and SQL statements per request."""
import json, os, statistics, time
from sqlalchemy import event, insert
from app import models as M
from app.db import engine, SessionLocal

N_USERS, POSTS_EACH, RUNS = int(os.environ.get("PP_USERS", 200)), int(os.environ.get("PP_POSTS", 50)), 30
OUT = os.environ.get("PP_OUT", "/tmp/perf_probe.json")


def _seed(rid):
    from sqlalchemy.engine import make_url
    name = make_url(os.environ.get("DATABASE_URL", "")).database or ""
    if "test" not in name: raise SystemExit(f"perf_probe seeds 10k rows: DATABASE_URL must name a test database, not {name!r}")
    db = SessionLocal(); now = int(time.time() * 1000)
    riya = db.get(M.User, rid)
    tpl = {c.name: getattr(riya, c.key) for c in M.User.__table__.columns}
    users, edges, posts, sparks = [], [], [], []
    for i in range(N_USERS):
        uid = f"pp_u{i}"
        users.append({**tpl, "id": uid, "handle": f"pp_user{i}", "email": f"pp{i}@probe.test", "name": f"Probe {i}"})
        edges.append({"user_id": riya.id, "target": uid, "kind": "follow", "at": now})
        for j in range(POSTS_EACH):
            posts.append({"id": f"pp_p{i}_{j}", "author_id": uid, "kind": "thought", "text": f"probe post {i} {j} chai monsoon",
                          "hue": 200, "at": now - (i * POSTS_EACH + j) * 1000, "audience": "public", "hidden": False, "tags": [], "seed_reactions": {}})
        sparks.append({"id": f"pp_s{i}", "author_id": uid, "hue": 200, "text": f"probe blink {i}", "at": now - i * 1000, "expires_at": now + 86_400_000, "close": False})
    for t, rows in ((M.User, users), (M.Edge, edges), (M.Post, posts), (M.Spark, sparks)):
        for k in range(0, len(rows), 2000): db.execute(insert(t), rows[k:k + 2000])
    db.commit(); db.close()


def _measure(client, h, path, params=None):
    n = {"q": 0}
    seen = n.setdefault("s", [])
    def count(conn, cur, stmt, *a, **k): n["q"] += 1; seen.append(" ".join(stmt.split())[:160])
    for _ in range(5): assert client.get(path, headers=h, params=params).status_code == 200, path
    event.listen(engine, "before_cursor_execute", count)
    try:
        n["q"] = 0; seen.clear(); client.get(path, headers=h, params=params); per = n["q"]
        import collections; open(OUT + "." + path.strip("/").replace("/", "_") + ".sql", "w").write("\n".join(f"{c} {q}" for q, c in collections.Counter(seen).most_common(15)))
    finally:
        event.remove(engine, "before_cursor_execute", count)
    ts = []
    for _ in range(RUNS):
        t = time.perf_counter(); client.get(path, headers=h, params=params); ts.append((time.perf_counter() - t) * 1000)
    ts.sort()
    return {"p50": round(statistics.median(ts), 1), "p95": round(ts[int(0.95 * len(ts)) - 1], 1), "queries": per}


def test_perf_probe(client, riya, admin):
    from tests.test_v5 import set_features
    set_features(client, admin, unifiedSearch=True)
    _seed(client.get("/me", headers=riya).json()["id"])
    res = {"feed": _measure(client, riya, "/feed"),
           "bootstrap": _measure(client, riya, "/bootstrap"),
           "search_all": _measure(client, riya, "/search/all", {"q": "chai", "limit": 20})}
    res["seed"] = {"users": N_USERS, "posts": N_USERS * POSTS_EACH, "blinks": N_USERS}
    json.dump(res, open(OUT, "w"), indent=1); print(json.dumps(res))
