"""Friends engines of the social engines page (26 Dec 2026, all OFF): orbit, week recap, daily moment, vibe deck, areas on the friend map, the audio room's stage."""
import datetime as dt
import pytest
from app import engine_friends as EF, models as M
from app.db import SessionLocal
from tests.conftest import login
from tests.test_v6 import upload_png
from tests.test_v5 import set_features

DAY, HOUR = 86_400_000, 3_600_000
who = lambda c, x: login(c, f"{x}@demo.vibeloop.app")


def values(c, admin, **v):
    base = c.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}; d = dict(base.get("defaults") or {}); d["social"] = {**(d.get("social") or {}), **v}
    r = c.put("/admin/config/base", headers=admin, json={**base, "defaults": d}); assert r.status_code == 200, r.text


def befriend(*pairs, only=()):
    """These are friends. only: these have no other friends."""
    with SessionLocal() as db:
        for x in only: db.query(M.Friend).filter((M.Friend.user_id == x) | (M.Friend.friend_id == x)).delete()
        db.flush()
        for a, b in pairs: [db.merge(M.Friend(user_id=x, friend_id=y)) for x, y in ((a, b), (b, a))]
        db.commit()


def lines(cid, mine, theirs, at, me="usr_riya", other="u1"):
    with SessionLocal() as db: db.add_all([M.ChatMsg(conv_id=cid, sender=s, kind="text", text="hey", at=at - k) for s, n in ((me, mine), (other, theirs)) for k in range(n)]); db.commit()


def empty(*cids):
    with SessionLocal() as db: db.query(M.ChatMsg).filter(M.ChatMsg.conv_id.in_(cids)).delete(); db.commit()


def born(uid, year):
    with SessionLocal() as db: x = db.get(M.User, uid); x.profile = {**(x.profile or {}), "birthDate": f"{year}-01-01", "teen": year > 2010}; db.commit()


def test_all_off(client, riya):
    for m, p, b in (("get", "/me/friend-orbit", None), ("get", "/me/week-recap", None), ("get", "/moment", None), ("post", "/moment", {"mediaUrl": "/media/a.png"}), ("get", "/deck", None), ("post", "/deck/in", {"on": True}), ("post", "/deck/u1", {"hi": True})):
        r = getattr(client, m)(p, headers=riya, **({"json": b} if b else {})); assert r.status_code == 404 and r.json()["detail"] == "Not available", (p, r.text)
    assert client.delete("/moment", headers=riya).status_code == 200 and client.post("/deck/in", headers=riya, json={"on": False}).json() == {"in": False}      # taking back and leaving always work


def test_how_close():
    now = 100 * DAY; c = lambda a, b, days=0, drift=30: EF.closeness(a, b, now - days * DAY, now, drift)
    assert c(50, 0) == c(0, 50) == 0.04 and c(5, 5) < c(20, 20) < c(80, 80) <= 1 and c(40, 40, 7) == pytest.approx(c(40, 40) * 0.7, abs=0.002) and c(40, 40, 70, 0) == c(40, 40) and c(40, 40, 700) == 0.04


def test_orbit(client, admin, riya):
    befriend(("usr_riya", "u1"), ("usr_riya", "u2"), only=("usr_riya",)); empty("cv_u1"); now = M.now_ms(); lines("cv_u1", 30, 30, now - HOUR); lines("cv_u1", 500, 500, now - 40 * DAY); set_features(client, admin, friendOrbit=True)
    o = client.get("/me/friend-orbit", headers=riya).json(); assert o["all"] == 2 and [f["id"] for f in o["friends"]] == ["u1", "u2"] and 0.6 < o["friends"][0]["near"] < 0.65 and o["friends"][0]["quiet"] == 0 and o["friends"][1]["near"] == 0.04 and o["friends"][1]["quiet"] is None
    assert "email" not in o["friends"][0] and "text" not in str(o)
    with SessionLocal() as db: c = db.get(M.Conv, "cv_u1"); c.state = {**(c.state or {}), "usr_riya": {**((c.state or {}).get("usr_riya") or {}), "locked": True}}; db.commit()
    assert all(f["near"] == 0.04 and f["quiet"] is None for f in client.get("/me/friend-orbit", headers=riya).json()["friends"])      # a chat behind a PIN is never counted
    client.post("/edges/block/u2", headers=riya); assert [f["id"] for f in client.get("/me/friend-orbit", headers=riya).json()["friends"]] == ["u1"]


def test_week_recap(client, admin, riya):
    befriend(("usr_riya", "u1"), only=("usr_riya",)); empty("cv_u1"); now = M.now_ms(); set_features(client, admin, weekRecap=True); see = lambda tz=330: client.get(f"/me/week-recap?tz={tz}", headers=riya).json()
    with SessionLocal() as db: db.query(M.Post).filter(M.Post.author_id == "usr_riya").delete(); db.query(M.Spark).filter(M.Spark.author_id == "usr_riya").delete(); db.query(M.Call).delete(); db.commit()
    assert see() == {"made": 0, "people": [], "minutes": 0, "messages": 0, "vibe": None, "peak": None}
    t = now - 2 * DAY; at = (t // DAY) * DAY + 13 * HOUR; lines("cv_u1", 12, 6, at)      # 13:00 UTC, 18:30 in India
    with SessionLocal() as db: db.add_all([M.Call(caller_id="usr_riya", callee_id="u1", media="audio", status="ended", started_at=now - DAY, answered_at=now - DAY, ended_at=now - DAY + 42 * 60_000), M.Call(caller_id="u2", callee_id="usr_riya", media="audio", status="ended", started_at=now - DAY, answered_at=now - DAY, ended_at=now - DAY + HOUR)]); db.commit()
    w = see(); assert w["messages"] == 12 and w["minutes"] == 42 and [(p["id"], p["part"]) for p in w["people"]] == [("u1", 1.0)] and w["vibe"] == "evening" and w["peak"] == dt.datetime.fromtimestamp(at / 1000, dt.timezone.utc).weekday()      # a call with somebody who isn't a friend isn't counted
    week = client.get("/me/week-recap?tz=330&days=true", headers=riya).json()["week"]; assert len(week) == 7 and "week" not in w and max(week, key=lambda x: x["n"])["d"] == w["peak"]      # weekAura
    assert see(-360)["vibe"] == "early" and client.get("/me/week-recap?tz=9000", headers=riya).status_code == 422


@pytest.fixture()
def minute(monkeypatch):
    """minute(ago): today's moment was so many ms ago."""
    def put(ago):
        now = M.now_ms(); d0 = dt.date.fromisoformat(EF.day_of(now)); monkeypatch.setattr(EF, "moment_at", lambda db, day: now - ago + (dt.date.fromisoformat(day) - d0).days * DAY)
    return put


def test_the_minute_is_a_surprise_inside_the_two_hours(client, admin):
    with SessionLocal() as db:
        at = [EF.moment_at(db, f"2026-12-{d:02d}") for d in range(1, 29)]; ist = [dt.datetime.fromtimestamp((x + EF.IST) / 1000, dt.timezone.utc) for x in at]
        assert all(t.day == d and 9 <= t.hour < 21 and t.second == 0 for d, t in enumerate(ist, 1)) and len({(t.hour, t.minute) for t in ist}) > 20 and at[0] == EF.moment_at(db, "2026-12-01")


def test_daily_moment(client, admin, riya, minute):
    befriend(("usr_riya", "u1"), only=("usr_riya",)); u1, u3 = who(client, "u1"), who(client, "u3"); set_features(client, admin, dailyMoment=True); minute(10_000); see = lambda h: client.get("/moment", headers=h).json(); photo = upload_png(client, riya)
    m = see(riya); assert m["mine"] is None and not m["open"] and m["friends"] == [] and m["sec"] == 120 and len(m["next"]) == 3 and m["next"][0] > m["now"]
    put = lambda h, url: client.post("/moment", headers=h, json={"mediaUrl": url}); assert put(u1, photo).status_code == 400 and put(riya, "/media/nope.png").status_code == 400      # somebody else's file
    r = put(riya, photo); assert r.status_code == 200 and r.json()["open"] and r.json()["mine"]["late"] is False and "sig=" in r.json()["mine"]["url"] and put(riya, photo).status_code == 409
    f = see(u1)["friends"]; assert len(f) == 1 and f[0]["person"]["id"] == "usr_riya" and f[0]["url"] is None and not see(u1)["open"] and see(u3)["friends"] == []      # friends only, and after posting
    minute(10 * 60_000); other = upload_png(client, u1); assert put(u1, other).json()["mine"]["late"] is True; link = see(u1)["friends"][0]["url"]
    assert client.get(link).status_code == 200 and client.get(photo, headers=u3).status_code in (401, 403, 404)      # a link that ends; the file itself stays private
    k = f"usr_riya:{EF.day_of(M.now_ms())}"; bad = lambda h, i=k: client.post("/speakup", headers=h, json={"category": "harassment", "targetType": "moment", "targetId": i, "details": "not ok"}); assert bad(u3).status_code == 404 and bad(riya).status_code == 404
    t = bad(u1); assert t.status_code == 200, t.text; a = client.get(f"/admin/speakup/{t.json()['id']}", headers=admin).json(); assert a["target"]["label"] == "Daily moment photo" and a["target"]["userId"] == "usr_riya"
    assert client.patch(f"/admin/speakup/{t.json()['id']}", headers=admin, json={"action": "remove_content"}).json()["status"] == "actioned" and see(u1)["friends"] == [] and see(riya)["mine"] is None
    with SessionLocal() as db: assert db.get(M.MediaFile, EF._photo(db, other).id) and EF._photo(db, photo) is None
    values(client, admin, momentSee="Any time"); put(riya, upload_png(client, riya)); assert client.delete("/moment", headers=u1).status_code == 200 and see(u1)["mine"] is None and see(u1)["open"] and see(u1)["friends"][0]["url"]
    with SessionLocal() as db:
        assert EF._photo(db, other) is None; old = dt.date.fromisoformat(EF.day_of(M.now_ms())) - dt.timedelta(days=2); db.add(M.KV(ns=EF.MOMENT, key=f"u1:{old}", value={"url": "/media/gone.png", "at": 1})); db.add(M.KV(ns=EF.MOMENT, key=f"u1:{old + dt.timedelta(days=1)}", value={"url": "/media/gone.png", "at": 1})); db.commit()
        assert EF.sweep(db) == 1 and db.get(M.KV, (EF.MOMENT, f"u1:{old + dt.timedelta(days=1)}")) and db.get(M.KV, (EF.MOMENT, k))      # yesterday's is still looked at until today's minute


def likes(c, h, names): r = c.put("/me/interests", headers=h, json={"module": "glow", "interests": names}); assert r.status_code == 200, r.text


def test_vibe_deck(client, admin, riya, dated):
    from app.cache import cache
    cache.clear(); u1, u2, u3 = (who(client, x) for x in ("u1", "u2", "u3")); set_features(client, admin, vibeDeck=True); befriend(only=("usr_riya", "u1", "u2", "u3"))
    top = client.get("/interests/catalog?module=glow", headers=riya).json()["items"]; names = [((x.get("children") or [x])[0]).get("name") or x["name"] for x in top][:6]; see = lambda h: client.get("/deck", headers=h).json(); say = lambda h, x, hi=True: client.post(f"/deck/{x}", headers=h, json={"hi": hi})
    likes(client, riya, names[:4]); likes(client, u1, names[:4]); likes(client, u2, names[:1]); likes(client, u3, names[:4]); assert see(riya) == {"in": False, "cards": [], "low": 60}
    for h in (riya, u2): assert client.post("/deck/in", headers=h, json={"on": True}).json() == {"in": True}
    assert see(riya)["cards"] == [] and say(riya, "u1").status_code == 404      # u1 and u3 haven't joined; u2 has little in common
    for h in (u1, u3): client.post("/deck/in", headers=h, json={"on": True})
    born("u3", 2012); assert client.get("/deck", headers=u3).status_code == 403 and client.post("/deck/in", headers=u3, json={"on": True}).status_code == 403 and say(riya, "u3").status_code == 404
    c = see(riya)["cards"]; assert [x["person"]["id"] for x in c] == ["u1"] and c[0]["match"] == 100 and len(c[0]["same"]) == 3
    clicks = lambda: sorted(n for (n,) in SessionLocal().query(M.Notice.user_id).filter(M.Notice.title.like("%both said hi")))
    assert say(riya, "u1").json() == {"ok": True, "clicked": False} and see(riya)["cards"] == [] and clicks() == [] and "hi" not in see(u1)["cards"][0]      # nobody is told of one side
    assert say(u1, "usr_riya").json()["clicked"] is True and clicks() == ["u1", "usr_riya"] and say(u1, "usr_riya").json()["clicked"] is True and len(clicks()) == 2      # told once
    assert say(riya, "usr_riya").status_code == 404; client.post("/edges/block/u2", headers=riya); assert say(riya, "u2").status_code == 404
    client.post("/deck/in", headers=riya, json={"on": False})
    with SessionLocal() as db: assert db.query(M.KV).filter(M.KV.ns == EF.SAID, M.KV.key.like("usr_riya:%")).count() == 0
    assert say(u1, "usr_riya").status_code == 404; values(client, admin, deckDaily=5); client.post("/deck/in", headers=riya, json={"on": True}); assert 429 in [say(riya, "u1", False).status_code for _ in range(8)]


def test_areas_on_the_friend_map(client, admin, riya, dated):
    from app.models_orbit import OrbitPosition, OrbitShare
    from app.routes_orbit import snap
    befriend(("usr_riya", "u1"), ("usr_riya", "u3")); on = lambda **f: set_features(client, admin, orbit=True, nearby=True, friendMap=True, **f); on(); at = (12.971599, 77.594566)
    share = lambda x, **b: client.post("/orbit/shares", headers=riya, json={"viewerIds": [x], "ttlMin": 60, "lat": at[0], "lng": at[1], **b}); withme = lambda x: client.get("/orbit/status", headers=who(client, x)).json()["withMe"]
    assert share("u3").status_code == 200 and "area" not in withme("u3")[0]["position"] and withme("u3")[0]["position"]["lat"] == 12.97
    with SessionLocal() as db: db.query(OrbitShare).update({"started_at": M.now_ms() - 60_000}); db.commit()
    on(friendMapAreas=True); assert share("u1").status_code == 200; p, old = withme("u1")[0]["position"], withme("u3")[0]["position"]; assert p["area"] == 350 and (p["lat"], p["lng"]) == snap(*at, 350) and "area" not in old and old["lat"] == 12.97      # started before the areas: as its owner saw it then
    assert abs(p["lat"] - at[0]) * 111_320 < 200 and snap(p["lat"], p["lng"], 350) == (p["lat"], p["lng"]) and client.get("/orbit/status", headers=riya).json()["area"] == 350
    with SessionLocal() as db: q = db.get(OrbitPosition, "usr_riya"); assert (round(q.lat, 6), round(q.lng, 6)) == snap(*at, 350)      # kept no finer than the area
    values(client, admin, mapShow="Nothing"); assert share("u1").status_code == 403 and withme("u1")[0]["position"] is None and client.delete("/orbit/shares", headers=riya).status_code == 200
    values(client, admin, mapShow="Exact spot", mapArea=900); assert share("u1", precision="precise").status_code == 200 and withme("u1")[0]["position"]["lat"] == 12.9716
    assert share("u3").status_code == 200 and withme("u3")[0]["position"]["area"] == 900


def test_the_stage_of_an_audio_room(client, admin, riya):
    from app.models_group_calls import GroupCall
    ids = ["usr_riya", "u1", "u2", "u3", "u4", "u5"]
    with SessionLocal() as db:
        db.merge(M.Conv(id="cv_room26", title="Room", group=True, members=ids, created_by="usr_riya")); db.flush(); calls = [GroupCall(conv_id="cv_room26", started_by="usr_riya", media=m, participants=[{"id": i, "joinedAt": 1, "leftAt": None} for i in ids]) for m in ("audio", "video")]; db.add_all(calls); db.commit(); audio, video = (c.id for c in calls)
    set_features(client, admin, groupCallRooms=True, voiceRooms=True, groupStage=True); put = lambda c, n: client.put(f"/calls/group/{c}/stage", headers=riya, json={"on": True, "speakers": ids[1:n]}).status_code
    assert put(audio, 6) == 200; set_features(client, admin, audioRoomPlus=True); assert put(audio, 5) == 400 and put(audio, 4) == 200 and put(video, 6) == 200
    values(client, admin, roomStage=6); assert put(audio, 6) == 200 and client.get(f"/calls/group/{audio}/stage", headers=who(client, "u5")).json()["speaking"] is True
