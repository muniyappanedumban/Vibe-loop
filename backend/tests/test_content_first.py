"""Owner 26 Dec: the feed goes by the content: quality, a strong start, the right words. All weights 0 and all switches OFF as shipped; nothing here is paid for."""
import pytest
from app import config, models as M, ranking as RK
from app.config_resolver import BASE
from app.db import SessionLocal
from app.models_signals import PostView

PEOPLE = 60
NOTHING = {k: 0.0 for k in RK.DEFAULTS["weights"]}


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setattr(RK, "COUNTS_SEC", 0); cache.clear(); yield; cache.clear()


@pytest.fixture()
def crowd(client):
    with SessionLocal() as db:
        for i in range(PEOPLE): db.merge(M.User(id=f"cf_v{i}", handle=f"@cf_v{i}", name=f"V{i}", email=f"cf_v{i}@t.test", password_hash="x"))
        db.commit()


def put(pid, *, ms=0, n=0, done=False, author="u4", at=None, **k):
    """One post with n people who stayed ms each."""
    with SessionLocal() as db:
        db.query(PostView).filter(PostView.post_id == pid).delete()
        db.merge(M.Post(**{"id": pid, "author_id": author, "kind": "motion", "media_kind": "video", "media_url": f"/media/{pid}.mp4", "text": pid, "at": at or M.now_ms() - 60_000, **k})); db.flush()
        for i in range(n): db.add(PostView(post_id=pid, viewer_id=f"cf_v{i}", day="2026-12-01", watch_ms=ms, completed=done))
        db.commit()
    return pid


def weigh(client, admin, w=None, profiles=None):
    r = client.put("/admin/ranking/config", headers=admin, json={"changes": {"weights": {**NOTHING, **(w or {})}, "profiles": profiles or {}, "maxPerAuthorPerPage": 20, "maxSameCategoryRun": 20}, "note": "test"})
    assert r.status_code == 200, r.text


@pytest.fixture()
def start_again(client, admin):
    yield
    client.put("/admin/ranking/config", headers=admin, json={"changes": {k: RK.DEFAULTS[k] for k in ("weights", "profiles", "maxPerAuthorPerPage", "maxSameCategoryRun")}, "note": "as before"})


def test_nothing_new_counts_until_staff_say_so():
    assert RK.DEFAULTS["weights"]["hook"] == 0 == RK.DEFAULTS["weights"]["taste"]
    assert BASE["features"]["openingPlan"] is False and BASE["features"]["openingResults"] is False
    assert RK.validate({"weights": RK.PRESETS["content"]}) and all(v > 0 for v in RK.PRESETS["content"].values())


def test_a_strong_start_is_measured_against_its_own_kind(client, crowd):
    a, b, c = put("cf_strong", ms=5000, n=40), put("cf_weak", ms=700, n=40), put("cf_new", ms=0, n=3)
    p = put("cf_photo", ms=5000, n=40, kind="photo", media_kind="image", media_url="/media/cf_photo.jpg")
    with SessionLocal() as db: got = RK.strong_start(db, [db.get(M.Post, i) for i in (a, b, c, p)])
    assert got[a] > 0.7 and got[b] < 0.35
    assert 0.4 < got[c] < 0.6                   # three people are too few to sink a new post
    assert got[p] < got[a]                      # a picture that everybody looks at is usual for pictures


def test_a_video_that_was_seen_to_the_end_counts_as_stayed(client, crowd):
    a = put("cf_short", ms=1200, n=30, done=True)
    with SessionLocal() as db: assert RK.stayed_share(db, a) == 1.0 and RK.stayed_share(db, put("cf_few", ms=9000, n=5)) == 0.0


def test_a_famous_post_costs_no_more_than_any_other(client, crowd, monkeypatch):
    a = put("cf_big", ms=500, n=30)
    with SessionLocal() as db:
        for i in range(30, 50): db.add(PostView(post_id=a, viewer_id=f"cf_v{i}", day="2026-12-02", watch_ms=9000, completed=False))      # newer people stay
        db.commit(); assert RK.view_shares(db, [a, "nobody", ""]) == {a: (50, 0, 20)} and RK.completion_rates(db, [a, "nobody"]) == {a: 0.0}
        monkeypatch.setattr(RK, "NEWEST", 20); assert RK.view_shares(db, [a]) == {a: (20, 0, 20)}      # only its newest views are looked at
        monkeypatch.setattr(RK, "COUNTS_SEC", 60); RK._SHARES.clear(); first = RK.view_shares(db, [a, "nobody"])
        db.query(PostView).filter(PostView.post_id == a).delete(); db.commit(); assert RK.view_shares(db, [a, "nobody"]) == first      # kept for everybody for a while, also "nobody has seen it"
        RK._SHARES.clear(); assert RK.view_shares(db, [a]) == {}
    RK._SHARES.clear()


def order(client, h, ids, path="/feed/v2?mode=foryou&kind=video"):
    got, cur = [], None
    for _ in range(12):
        r = client.get(path + (f"&cursor={cur}" if cur else ""), headers=h).json(); got += [i["id"] for i in r["items"]]; cur = r["next"]
        if not cur: break
    return [i for i in got if i in ids]


def test_the_feed_goes_by_the_start_only_when_weighted(client, riya, admin, crowd, start_again):
    now = M.now_ms(); old, new = put("cf_o", ms=6000, n=40, at=now - 7_200_000), put("cf_n", ms=500, n=40, at=now - 60_000)
    weigh(client, admin, {"recency": 1}); assert order(client, riya, {old, new}) == [new, old]
    weigh(client, admin, {"recency": 1, "hook": 5}); assert order(client, riya, {old, new}) == [old, new]


def test_videos_have_their_own_weights(client, riya, admin, crowd, start_again, monkeypatch):
    """Until 26 Dec a surface's own numbers were stored and shown to staff but ordered nothing."""
    now = M.now_ms(); old, new = put("cf_o", ms=6000, n=40, at=now - 7_200_000), put("cf_n", ms=500, n=40, at=now - 60_000)
    weigh(client, admin, {"recency": 1}, {"flicks": {"hook": 5}}); home = "/feed/v2?mode=foryou"
    assert order(client, riya, {old, new}) == [new, old]                          # rankingProfiles is off
    monkeypatch.setitem(BASE["features"], "rankingProfiles", True)
    assert order(client, riya, {old, new}) == [old, new] and order(client, riya, {old, new}, home) == [new, old]
    c = client.get("/admin/ranking/config", headers=admin).json(); assert c["surfaces"] == ["feed", "flicks"] and set(c["presets"]) == {"content"}


def test_words_somebody_likes(client, riya, crowd, start_again, admin):
    def see(pid): 
        with SessionLocal() as db: db.add(PostView(post_id=pid, viewer_id="usr_riya", day="2026-12-02", watch_ms=20_000, last_at=M.now_ms())); db.commit()
    a, b = put("cf_t1", text="Pottery on a slow wheel"), put("cf_t2", text="Clay and pottery at home", tags=["#clay"]); c = put("cf_t3", text="My pottery studio, first day")
    cfg = {**RK.DEFAULTS, "weights": {**NOTHING, "taste": 1}}
    def taste(cfg=cfg):
        with SessionLocal() as db: return RK.user_context(db, db.get(M.User, "usr_riya"), cfg)["taste"]
    see(a); assert "pottery" not in taste()                                      # one post is not an interest
    see(b); got = taste(); assert got["pottery"] > 0 and "wheel" not in got
    assert taste(RK.DEFAULTS) == {}                                              # not weighted: not even read
    with SessionLocal() as db:
        x = db.get(M.Post, c); assert RK.taste_of(x, got) == (pytest.approx(min(1, got["pottery"] / 1.5)), "pottery")
    weigh(client, admin, {"taste": 1})
    says = client.get(f"/posts/{c}/why", headers=riya).json()["reasons"]; assert "You often watch or like posts about “pottery”" in says
    client.put("/me/personalization", headers=riya, json={"activity": False})
    try: assert taste() == {}                                                    # the person's own switch wins
    finally: client.put("/me/personalization", headers=riya, json={"activity": True})


def test_why_says_it_only_when_it_counted(client, riya, admin, crowd, start_again):
    a = put("cf_w", ms=5000, n=40); line = "Most people who see it stay to watch"
    weigh(client, admin, {"recency": 1}); assert line not in client.get(f"/posts/{a}/why", headers=riya).json()["reasons"]
    weigh(client, admin, {"hook": 1}); assert line in client.get(f"/posts/{a}/why", headers=riya).json()["reasons"]


def test_a_finished_post():
    from types import SimpleNamespace as P
    base = dict(kind="photo", media_kind="image", media_url="/media/x.jpg", text="", tags=[], place=None, media=[{"url": "/media/x.jpg"}], edit=None, poll=None)
    words = "Filter coffee the slow way, at home"
    assert RK.finished(P(**base)) == 0.3 and RK.finished(P(**{**base, "text": words})) == 0.6
    assert RK.finished(P(**{**base, "text": words, "tags": ["#coffee"], "place": "Salem", "media": [{"url": "a", "alt": "A steel tumbler"}, {"url": "b"}]})) == 1.0
    v = {**base, "kind": "motion", "media_kind": "video", "text": words}
    assert RK.finished(P(**v)) == 0.6 and RK.finished(P(**{**v, "edit": {"captions": [{"text": "Hot water first"}], "coverAt": 1.5}})) == 0.85
    assert RK.finished(P(**{**base, "kind": "thought", "media_url": None, "media": None, "media_kind": None, "text": words})) == 0.6      # words are their own kind
    assert RK.finished(P(**{**base, "text": words, "tags": [f"#t{i}" for i in range(30)]})) == 0.6                                      # thirty tags are no care


def test_search_puts_the_post_about_it_first(client, riya, monkeypatch):
    now = M.now_ms()
    put("cf_s1", text="Kolam patterns for beginners: kolam with dots, kolam with lines #kolam", at=now - 7_200_000, kind="thought", media_kind=None, media_url=None, tags=[])
    put("cf_s2", text="We went to the market, met my cousin, had tea, saw a big kolam somewhere on the way and came home late", at=now - 60_000, kind="thought", media_kind=None, media_url=None, tags=[])
    def found(): return [p["id"] for p in client.get("/search/v2?q=kolam&type=posts&limit=40", headers=riya).json()["posts"] if p["id"].startswith("cf_s")]
    assert found() == ["cf_s2", "cf_s1"]                                         # newest first, as before
    monkeypatch.setitem(BASE["features"], "keywordSignal", True); monkeypatch.setitem(BASE["features"], "contentKeywords", True)
    assert found() == ["cf_s1", "cf_s2"]
    with SessionLocal() as db: assert db.get(M.KV, ("postkw", "cf_s1")) is None  # a search writes nothing


def test_the_opening_of_ones_own_post(client, crowd, monkeypatch):
    from app.cache import cache
    from tests.conftest import login
    h = login(client, "u4@demo.vibeloop.app"); monkeypatch.setitem(BASE["features"], "creatorAnalytics", True)
    a = put("cf_i", ms=700, n=PEOPLE)
    def got(pid=a): cache.clear(); return client.get(f"/posts/{pid}/insights", headers=h).json()
    assert "opening" not in got()
    monkeypatch.setitem(BASE["features"], "openingResults", True)
    x = got()["opening"]; assert x["people"] == 60 and x["stayed"] == 0 and x["next"] == "first_picture"
    put(a, ms=9000, n=PEOPLE); assert got()["opening"]["next"] == "after_start"
    put(a, ms=9000, n=PEOPLE, done=True); assert got()["opening"]["next"] == "ask"
    put(a, ms=9000, n=20); assert got()["opening"] == {"people": 20, "need": 50}  # a share of few people would say who left


def test_four_openings_for_one_idea(client, riya, admin, monkeypatch):
    from app import hook_templates as H
    monkeypatch.setitem(BASE["features"], "hookTemplates", True)
    kinds = lambda: {t["kind"] for t in client.get("/studio/hooks", headers=riya).json()["items"]}      # noqa: E731
    assert kinds() == {"text"}
    monkeypatch.setitem(BASE["features"], "openingPlan", True); assert kinds() == set(H.KINDS)
    assert client.post("/studio/hooks/fill", headers=riya, json={"id": "s1", "topic": "x"}).status_code == 404      # a line to say never lands on the video
    with SessionLocal() as db: db.merge(M.KV(ns=H.NS, key=H.KEY, value={"items": [{"id": "h1", "title": "Old", "pattern": "{topic}", "style": "reveal", "active": False}]})); db.commit()
    ids = [t["id"] for t in client.get("/admin/hooks", headers=admin).json()["items"]]; assert ids[0] == "h1" and "p1" in ids and len(ids) == len(set(ids)) == len(H.SEED)
    r = client.post("/admin/hooks", headers=admin, json={"title": "Bell", "pattern": "A temple bell, then {topic}", "kind": "sound"}); assert r.json()["kind"] == "sound"
    assert client.post("/admin/hooks", headers=admin, json={"title": "Bell", "pattern": "x", "kind": "smell"}).status_code == 422


def test_staff_see_whether_people_stay(client, admin, crowd):
    from app.routes_signals import _today
    with SessionLocal() as db:
        db.query(PostView).filter(PostView.day == _today()).delete()
        put("cf_sum"); [db.add(PostView(post_id="cf_sum", viewer_id=f"cf_v{i}", day=_today(), watch_ms=4000 if i < 3 else 100)) for i in range(4)]; db.commit()
    s = client.get("/admin/signals/summary?days=1", headers=admin).json(); assert s["stayedRate"] == 0.75 and s["top"][0]["stayedRate"] == 0.75
