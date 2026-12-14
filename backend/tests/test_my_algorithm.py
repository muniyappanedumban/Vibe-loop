"""Your algorithm: an addition. Off (admin, the person, or nothing chosen) every feed keeps its order; on, chosen topics move up or down and nothing is hidden."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")


@pytest.fixture
def on(client, monkeypatch):
    from app import config
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "myAlgorithm", True)
    return lambda v: monkeypatch.setitem(BASE["features"], "myAlgorithm", v)

@pytest.fixture
def posts(client):
    """Twelve equal public posts of one stranger each: six topics, two of each."""
    with SessionLocal() as db:
        now = M.now_ms()
        for i in range(12):
            u = M.User(id=f"ua{i}", handle=f"@algo{i}", name=f"Algo {i}", email=f"algo{i}@demo.vibeloop.app", password_hash="x"); db.add(u); db.flush()
            db.add(M.Post(id=f"pa{i}", author_id=u.id, kind="thought", text=f"words {i}", interest=["Food", "Travel", "Music", "Art", "Sports", "Books"][i % 6], mood="Chill", audience="public", at=now - 3_600_000 - i * 1000))
        db.commit()

def order(c, h, path="/feed/v2"): return [x["id"] for x in c.get(f"{path}?mode=foryou", headers=h).json()["items"]]
def every(c, h, path):
    """All pages: a post that went down is on a later page, not gone."""
    out, cur = [], None
    for _ in range(9):
        r = c.get(path, params={"mode": "foryou", **({"cursor": cur} if cur else {})}, headers=h).json(); out += [x["id"] for x in r["items"]]; cur = r.get("nextCursor", r.get("next"))      # /feed and /feed/v2 name it differently
        if not cur: break
    assert not cur and len(out) == len(set(out)); return out
def put(c, h, **b): r = c.put("/me/algorithm", json=b, headers=h); assert r.status_code == 200, r.text; return r.json()
PATHS = ("/feed/v2", "/feed")


def test_off_is_exactly_as_before(client, riya, posts, on):
    base = {p: order(client, riya, p) for p in PATHS}; put(client, riya, more=["books"], less=["food"])
    assert all(order(client, riya, p) != base[p] for p in PATHS)
    put(client, riya, on=False); assert {p: order(client, riya, p) for p in PATHS} == base                              # the person's own switch
    put(client, riya, on=True); on(False); assert {p: order(client, riya, p) for p in PATHS} == base                    # the admin's switch
    for m in ("GET", "PUT", "DELETE"): assert client.request(m, "/me/algorithm", json={}, headers=riya).status_code == 404
    on(True); assert client.get("/me/algorithm", headers=riya).json()["more"] == ["books"]                              # kept for when it is on again
    r = client.delete("/me/algorithm", headers=riya).json(); assert r["on"] and r["more"] == r["less"] == [] and {p: order(client, riya, p) for p in PATHS} == base


def test_more_rises_less_sinks_and_nothing_is_hidden(client, riya, posts, on, monkeypatch):
    from app import cache
    from app.config_resolver import BASE
    for pool in (False, True):
        monkeypatch.setitem(BASE["features"], "feedPrecompute", pool); cache.cache.clear()
        for p in PATHS:
            client.delete("/me/algorithm", headers=riya); a = every(client, riya, p); put(client, riya, more=["books"], less=["food"]); b = every(client, riya, p)
            mine = [x for x in b if x.startswith("pa")]; assert set(a) == set(b), (p, pool)
            was = [x for x in a if x.startswith("pa")]; at = lambda xs, *ids: sum(xs.index(x) for x in ids)      # noqa: E731
            assert at(mine, "pa5", "pa11") < at(was, "pa5", "pa11") and at(mine, "pa0", "pa6") > at(was, "pa0", "pa6"), (p, pool, was, mine)      # the per-page rules (discovery, no long runs) still have the last word
    other = login(client, "u5@demo.vibeloop.app"); assert client.get("/me/algorithm", headers=other).json()["more"] == []
    assert any("more Books" in x for x in client.get("/posts/pa5/why", headers=riya).json()["reasons"])
    for m in ("trending", "fresh"): assert "pa0" in [x["id"] for x in client.get(f"/feed/v2?mode={m}", headers=riya).json()["items"]]


def test_a_parent_topic_brings_its_subtopics_and_a_score_below_zero_still_sinks(client, riya, posts, on):
    from app import my_algorithm as MA
    from app.interests import Interest
    put(client, riya, more=["food"])
    with SessionLocal() as db:
        db.add_all([Interest(id="street-food", names={"en": "Street food"}, parent="food"), Interest(id="snacks", names={"en": "Snacks"}, parent="food")]); db.commit()
    put(client, riya, less=["snacks"])
    with SessionLocal() as db:
        u = db.query(M.User).filter(M.User.email == "riya@demo.vibeloop.app").first() or db.get(M.User, client.get("/me", headers=riya).json()["id"])
        t = MA.tuning(db, u); assert t["food"] == t["street food"] == 1.6 and t["snacks"] == pytest.approx(0.4)
        q = M.Post(interest="Music"); assert MA.apply(db, u, [(2.0, q), (-1.0, q)]) == [(2.0, q), (-1.0, q)]      # a topic nobody chose keeps its score
        p = M.Post(interest="Snacks"); assert MA.apply(db, u, [(-1.0, p)])[0][0] < -1 and MA.apply(db, u, [(1.0, p)])[0][0] == pytest.approx(0.4)


def test_what_is_refused(client, riya, on):
    bad = lambda **b: client.put("/me/algorithm", json=b, headers=riya).status_code      # noqa: E731
    assert bad(more=["nope"]) == 400 and bad(more=["food"], less=["food"]) == 400 and bad(x=1) == 422 and client.get("/me/algorithm").status_code == 401
    r = put(client, riya, more=["food", "food"]); assert r["more"] == ["food"] and r["suggested"][:2] == ["travel", "food"] and {"id", "name", "icon", "parent"} == set(r["topics"][0])


def test_admin_sets_strength_count_and_suggestions(client, admin, riya, on):
    u = "/admin/my-algorithm"; ok = {"moreBy": 100, "lessBy": 50, "maxTopics": 2, "suggested": ["music"]}
    assert client.get(u, headers=riya).status_code == 403 and client.put(u, json=ok, headers=riya).status_code == 403
    for b in ({**ok, "moreBy": 1000}, {**ok, "lessBy": 100}, {**ok, "maxTopics": 0}): assert client.put(u, json=b, headers=admin).status_code == 422
    assert client.put(u, json={**ok, "suggested": ["nope"]}, headers=admin).status_code == 400
    put(client, riya, more=["food", "travel", "art"]); r = client.put(u, json=ok, headers=admin).json(); assert r["moreBy"] == 100 and r["switch"] is True
    assert client.get("/me/algorithm", headers=riya).json()["suggested"] == ["music"]
    assert client.put("/me/algorithm", json={"more": ["food", "travel", "art", "music"]}, headers=riya).status_code == 400      # the new limit
    assert put(client, riya, more=["food", "travel"])["more"] == ["food", "travel"]                                             # fewer always works


def test_choices_never_reach_ads_and_are_only_written_here(client, riya, on):
    from app.interests import for_ads
    put(client, riya, more=["gaming"]); uid = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db: assert "gaming" not in for_ads(db.get(M.User, uid)) and "Gaming" not in ((db.get(M.User, uid).social or {}).get("interests") or [])
    client.patch("/me", json={"settings": {"myAlgo": {"on": True, "more": ["evil"]}}}, headers=riya); assert client.get("/me/algorithm", headers=riya).json()["more"] == ["gaming"]
