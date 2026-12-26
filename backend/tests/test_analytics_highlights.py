from app.db import SessionLocal
from app import models as M
from app import activity as A
from tests.conftest import login


def u(c, id): return login(c, f"{id}@demo.vibeloop.app")

def _seed_days(rows):
    db = SessionLocal()
    for uid, d in rows: db.add(A.ActiveDay(user_id=uid, day=d))
    db.commit(); db.close()


# ---------- activity analytics ----------
def test_request_marks_user_active_once_per_day(client, riya, admin):
    A.reset_memo()
    client.get("/admin/analytics/active", headers=admin)
    for _ in range(3): client.get("/me/highlights", headers=riya)
    db = SessionLocal(); rows = db.query(A.ActiveDay).filter_by(user_id="usr_riya").all(); db.close()
    assert len(rows) == 1 and rows[0].day == A.today()


def test_dau_wau_mau_and_permissions(client, riya, admin):
    A.reset_memo(); t = A.today()
    _seed_days([("u2", t), ("u3", A.day_add(t, -3)), ("u4", A.day_add(t, -20)), ("u5", A.day_add(t, -40))])
    assert client.get("/admin/analytics/active", headers=riya).status_code == 403
    r = client.get("/admin/analytics/active?days=7", headers=admin).json()
    # riya and admin are active today too (both made signed-in requests)
    assert r["dau"] == 3 and r["wau"] == 4 and r["mau"] == 5
    assert len(r["series"]) == 7 and r["series"][-1] == {"day": t, "dau": 3}
    assert 0 < r["stickiness"] <= 1


def test_retention_cohorts(client, admin):
    A.reset_memo(); t = A.today(); d0 = A.day_add(t, -14)
    _seed_days([("u2", d0), ("u3", d0), ("u2", A.day_add(d0, 7)), ("u2", A.day_add(d0, 14)), ("u3", A.day_add(d0, 14))])
    r = client.get("/admin/analytics/retention?unit=week&cohorts=3", headers=admin).json()
    first = r["cohorts"][0]
    assert first["size"] == 2 and first["periods"][0] == 100.0 and first["periods"][1] == 50.0 and first["periods"][2] == 100.0


def test_funnel(client, admin):
    A.reset_memo(); t = A.today()
    _seed_days([("u2", A.day_add(t, -2)), ("u2", t), ("u3", t)])
    r = client.get("/admin/analytics/funnel?days=7", headers=admin).json()
    steps = {s["step"]: s for s in r["steps"]}
    assert steps["new"]["users"] >= 2 and steps["returned"]["users"] >= 1
    # 26 Dec: a message in Hush counts (until then only the small old chat was looked at, so the last step stayed at nothing)
    db = SessionLocal(); db.query(M.ChatMsg).filter_by(sender="u3").delete(); db.query(M.Message).filter_by(sender="u3").delete(); cid = db.query(M.Conv.id).limit(1).scalar(); db.commit(); db.close()
    messaged = lambda: {s["step"]: s["users"] for s in client.get("/admin/analytics/funnel?days=7", headers=admin).json()["steps"]}["messaged"]      # noqa: E731
    was = messaged(); db = SessionLocal(); db.add(M.ChatMsg(conv_id=cid, sender="u3", text="hello")); db.commit(); db.close()
    assert messaged() == was + 1


# ---------- Blink archive + highlights ----------
def _blink(c, h, text, close=False):
    r = c.post("/sparks", json={"hue": 200, "text": text, "hours": 1, "close": close}, headers=h); assert r.status_code == 200, r.text
    return r.json()["id"]

def _expire(sid):
    db = SessionLocal(); s = db.get(M.Spark, sid); s.expires_at = M.now_ms() - 1000; db.commit(); db.close()


def test_archive_includes_expired_own_only(client, riya):
    a = _blink(client, riya, "one"); b = _blink(client, riya, "two"); _expire(a)
    r = client.get("/me/blinks/archive?limit=1", headers=riya).json()
    assert len(r["items"]) == 1 and r["next"]
    r2 = client.get(f"/me/blinks/archive?before={r['next']}&limit=50", headers=riya).json()
    ids = [x["id"] for x in r["items"] + r2["items"]]
    assert a in ids and b in ids and any(x["expired"] for x in r["items"] + r2["items"] if x["id"] == a)
    other = client.get("/me/blinks/archive", headers=u(client, "u4")).json()["items"]
    assert not {a, b} & {x["id"] for x in other}


def test_highlight_crud_and_visibility(client, riya):
    a = _blink(client, riya, "public one"); c = _blink(client, riya, "close one", close=True); _expire(a)
    bob = u(client, "u4")
    bob_blink = _blink(client, bob, "bob's")
    assert client.post("/me/highlights", json={"title": "Trips", "sparkIds": [a, bob_blink]}, headers=riya).status_code == 400
    h = client.post("/me/highlights", json={"title": "Trips", "sparkIds": [a, c, a]}, headers=riya).json()
    assert h["count"] == 2 and [x["id"] for x in h["items"]] == [a, c]
    # viewers don't see close-friends Blinks
    seen = client.get("/users/usr_riya/highlights", headers=bob).json()
    assert len(seen) == 1 and [x["id"] for x in seen[0]["items"]] == [a]
    p = client.patch(f"/me/highlights/{h['id']}", json={"title": "Trips 2026", "sparkIds": [c]}, headers=riya).json()
    assert p["title"] == "Trips 2026" and p["count"] == 1
    assert client.get("/users/usr_riya/highlights", headers=bob).json() == []  # only close items left → hidden from viewers
    assert client.patch(f"/me/highlights/{h['id']}", json={"title": "x"}, headers=bob).status_code == 404
    assert client.delete(f"/me/highlights/{h['id']}", headers=bob).status_code == 404
    assert client.delete(f"/me/highlights/{h['id']}", headers=riya).json() == {"ok": True}
    assert client.get("/me/highlights", headers=riya).json() == []


def test_private_profile_highlights_need_follow(client, riya):
    a = _blink(client, riya, "x")
    client.post("/me/highlights", json={"title": "Me", "sparkIds": [a]}, headers=riya)
    db = SessionLocal(); usr = db.get(M.User, "usr_riya"); usr.profile = {**(usr.profile or {}), "social_private": True}; db.commit(); db.close()
    stranger = u(client, "u5")
    db = SessionLocal(); follows = db.get(M.Edge, ("u5", "follow", "usr_riya")); db.close()
    if not follows: assert client.get("/users/usr_riya/highlights", headers=stranger).status_code == 403
