"""R53/R54 insights, growth, audience quality (vibeloop5 review): OFF; author only; coarse counts (multiples of 5, under 5 = 'fewer than 5');
no differencing between windows; blocked/leaving/erased/the author never counted; audience is a band, never a small count or a suspension."""
import pytest
from app import config
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M
from app.post_insights import k, FEW


def test_coarse():
    assert [k(0), k(1), k(4), k(5), k(7), k(12), k(25)] == [0, FEW, FEW, 5, 5, 10, 25]


@pytest.fixture()
def post(client, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    from app.models_signals import PostView
    from app.cache import cache; cache.clear()
    t0 = M.now_ms() - 2 * 3_600_000
    with SessionLocal() as db:
        db.merge(M.Post(id="pi_1", author_id="usr_riya", kind="thought", text="x", at=t0))
        ids = [f"pi_v{i}" for i in range(13)]
        for i, v in enumerate(ids):
            db.merge(M.User(id=v, handle=f"@{v}", name=v, email=f"{v}@t.test", password_hash="x", state="TN"))
            db.add(PostView(post_id="pi_1", viewer_id=v, day="2026-12-01", first_at=t0 + (60_000 if i < 5 else 20 * 60_000 if i < 7 else 40 * 60_000), source="feed"))
        db.add(PostView(post_id="pi_1", viewer_id="usr_riya", day="2026-12-01", first_at=t0 + 60_000, source="feed"))       # the author: never counted
        db.commit()
    return "pi_1"


def test_off_and_author_only(client, riya, post, monkeypatch):
    from tests.conftest import login
    assert client.get(f"/posts/{post}/insights", headers=riya).status_code == 403
    monkeypatch.setitem(BASE["features"], "creatorAnalytics", True)
    assert client.get(f"/posts/{post}/insights", headers=login(client, "u2@demo.vibeloop.app")).status_code == 404


def test_coarse_windows_and_no_differencing(client, riya, post, monkeypatch):
    monkeypatch.setitem(BASE["features"], "creatorAnalytics", True)
    w = {x["label"]: x for x in client.get(f"/posts/{post}/insights", headers=riya).json()["windows"]}
    assert w["15m"]["total"]["reach"] == 5                                   # 5 people (the author not counted)
    assert w["30m"].get("sameAsEarlier") and w["30m"]["total"]["reach"] == 5  # +2 people: shown as the earlier window, never as 7
    assert w["1h"]["total"]["reach"] == 10 and w["3h"]["reached"] is False     # 13 people → 10 (coarse)
    assert w["1h"]["states"] == {}                                            # 13 people: too few to say where anybody lives


def test_states_need_fifty_people():
    """vibeloop5: one real person and four accounts of one's own must not show a state."""
    from app.post_insights import _states
    rows = [("KL", 5), ("TN", 44), (None, 3), ("KA", 4)]
    assert _states(rows, 49) == {} and _states(rows, 50) == {"KL": 5, "TN": 40}


def test_a_blocked_viewer_isnt_counted(client, riya, post, monkeypatch):
    monkeypatch.setitem(BASE["features"], "creatorAnalytics", True)
    with SessionLocal() as db:
        for i in range(3): db.add(M.Edge(user_id="usr_riya", kind="block", target=f"pi_v{i}"))
        db.commit()
    w = {x["label"]: x for x in client.get(f"/posts/{post}/insights", headers=riya).json()["windows"]}
    assert w["15m"]["total"]["reach"] == FEW                                 # 5 - 3 blocked


def test_audience_is_a_band_and_the_request_waits_30_days(client, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    assert client.post("/me/audience/review-request", headers=riya).status_code == 403              # OFF: also the POST
    monkeypatch.setitem(BASE["features"], "audienceGrowth", True)
    q = client.get("/me/audience/quality", headers=riya).json()
    assert "score" not in q and q["band"] in ("not enough followers yet", "most look real", "some look unusual") and q["unusual"] in (None,) or isinstance(q["unusual"], int)
    assert client.post("/me/audience/review-request", headers=riya).json() == {"reviewState": "requested"}
    with SessionLocal() as db:
        r = db.get(M.KV, ("audienceReview", "usr_riya")); r.value = {**r.value, "status": "done"}; db.commit()
    assert client.post("/me/audience/review-request", headers=riya).status_code == 429


def test_growth_is_coarse(client, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "creatorAnalytics", True)
    g = client.get("/me/growth?days=7", headers=riya).json()
    assert all(v in (0, FEW) or v % 5 == 0 for v in (g["reach7d"], *g["organicVsPaid"].values()))
    assert client.get("/me/growth?days=5", headers=riya).status_code == 422


def test_review_requests_reach_moderation(client, riya, admin, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "audienceGrowth", True)
    client.post("/me/audience/review-request", headers=riya)
    assert client.get("/admin/audience/reviews", headers=riya).status_code == 403
    q = client.get("/admin/audience/reviews", headers=admin).json(); assert [x["userId"] for x in q] == ["usr_riya"]
    assert client.post("/admin/audience/reviews/usr_riya", headers=admin, json={"outcome": "looks_fine", "note": "x"}).status_code == 422
    assert client.post("/admin/audience/reviews/usr_riya", headers=admin, json={"outcome": "looks_fine", "note": "all real"}).json()["status"] == "done"
    assert client.get("/me/audience/quality", headers=riya).json()["reviewState"] == "done"


def test_audience_review_queue_is_staff_only(client, riya, admin):
    assert client.get("/admin/audience/reviews", headers=riya).status_code == 403
    assert client.post("/admin/audience/reviews/usr_riya", headers=riya, json={"outcome": "ok", "note": "x"}).status_code == 403
    assert client.get("/admin/audience/reviews", headers=admin).status_code == 200
    from tests.test_promo_center import staff
    mk = staff(client, "u3", "marketing_admin")                                  # staff, but without the moderation permission
    assert client.get("/admin/audience/reviews", headers=mk).status_code == 403
    assert client.post("/admin/audience/reviews/usr_riya", headers=mk, json={"outcome": "ok", "note": "x"}).status_code == 403
    mod = staff(client, "u4", "moderator")                                       # the role that has it
    assert client.get("/admin/audience/reviews", headers=mod).status_code == 200


def test_audience_places_are_coarse_and_off_by_default(client, riya, post, monkeypatch):
    """ONE LIST 1056: 13 people from TN, 4 from KA; nothing under the floor, then only TN; the author is never counted."""
    from app.cache import cache; from app.models_signals import PostView
    assert client.get("/me/audience/places", headers=riya).status_code == 403
    monkeypatch.setitem(BASE["features"], "creatorAnalytics", True)
    with SessionLocal() as db:
        for i in range(4):
            db.merge(M.User(id=f"pi_k{i}", handle=f"@pi_k{i}", name="k", email=f"pi_k{i}@t.test", password_hash="x", state="KA"))
            db.add(PostView(post_id=post, viewer_id=f"pi_k{i}", day="2026-12-01", first_at=M.now_ms() - 60_000, source="feed"))
        db.commit()
    cache.clear(); assert client.get("/me/audience/places", headers=riya).json()["states"] == []
    from app import small_groups as SG; monkeypatch.setattr(SG, "FLOOR", 15); cache.clear()
    r = client.get("/me/audience/places", headers=riya).json()
    assert {x["state"]: x["people"] for x in r["states"]}.get("TN") == 10 and "KA" not in {x["state"] for x in r["states"]}
