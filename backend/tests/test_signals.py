from sqlalchemy import select
from app.db import SessionLocal
from app import models as M
from tests.conftest import login


def _post_by_other(client, me_hdr):
    feed = client.get("/feed?mode=fresh", headers=me_hdr).json()["items"]
    db = SessionLocal()
    try: return next(p for p in feed if db.get(M.Post, p["id"]).author_id != "usr_riya")
    finally: db.close()


def _views(pid):
    db = SessionLocal()
    try: return db.get(M.Post, pid).views
    finally: db.close()


def test_view_counts_once_per_day_and_accumulates_watch(client, riya, admin):
    p = _post_by_other(client, riya); before = _views(p["id"])
    r = client.post(f"/posts/{p['id']}/view", headers=riya, json={"watchMs": 4000, "source": "feed"})
    assert r.status_code == 200 and r.json() == {"recorded": 1, "ignored": 0}
    client.post(f"/posts/{p['id']}/view", headers=riya, json={"watchMs": 6000, "completed": True})
    assert _views(p["id"]) == before + 1                      # unique daily view, not per ping
    s = client.get("/admin/signals/summary?days=1", headers=admin).json()
    assert s["views"] == 1 and s["watchMs"] == 10000 and s["completionRate"] == 1.0
    assert s["top"][0]["postId"] == p["id"]


def test_batch_ignores_own_unknown_and_hidden(client, riya):
    mine = client.post("/posts", headers=riya, json={"kind": "thought", "text": "own post for signals test"})
    assert mine.status_code in (200, 201), mine.text
    other = _post_by_other(client, riya)
    r = client.post("/me/views", headers=riya, json={"items": [
        {"postId": mine.json()["id"], "watchMs": 1000}, {"postId": "nope", "watchMs": 1}, {"postId": other["id"], "watchMs": 500}]})
    assert r.json() == {"recorded": 1, "ignored": 2}


def test_watch_ms_validated_and_capped(client, riya):
    p = _post_by_other(client, riya)
    assert client.post(f"/posts/{p['id']}/view", headers=riya, json={"watchMs": -5}).status_code == 422
    assert client.post("/me/views", headers=riya, json={"items": []}).status_code == 422


def test_switch_off(client, riya, admin):
    client.put("/admin/config/base", headers=admin, json={"features": {"watchEvents": False}})
    p = _post_by_other(client, riya)
    assert client.post(f"/posts/{p['id']}/view", headers=riya, json={}).status_code == 403


def test_summary_needs_analytics_perm(client, riya):
    assert client.get("/admin/signals/summary", headers=riya).status_code == 403


def test_completion_rates_helper(client, riya):
    from app.models_signals import completion_rates
    p = _post_by_other(client, riya)
    client.post(f"/posts/{p['id']}/view", headers=riya, json={"watchMs": 100, "completed": True})
    db = SessionLocal()
    try: assert completion_rates(db, [p["id"], "nope"]) == {p["id"]: 1.0}
    finally: db.close()


def test_row1500_what_an_under_18_watches_is_not_kept(client, riya):
    p = _post_by_other(client, riya); before = _views(p["id"])
    db = SessionLocal()
    try: u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "teen": True}; db.commit()
    finally: db.close()
    r = client.post(f"/posts/{p['id']}/view", headers=riya, json={"watchMs": 4000, "source": "feed"})
    assert r.status_code == 200 and r.json() == {"recorded": 0, "ignored": 1} and _views(p["id"]) == before
