"""R167.2 VibeSphere (bg vibeloop8): one page over what exists; each part under its own switch; counts only; never under-18s by place."""
from app import models as M
from app.db import SessionLocal
from tests.test_trust_safety import cfg
from tests.test_place_blinks import blink, age

def me(client, h): return client.get("/me", headers=h).json()["id"]

def test_off_by_default(client, riya):
    assert client.get("/sphere", headers=riya).status_code == 404

def test_parts_follow_their_own_switches(client, admin, riya):
    cfg(client, admin, {"features": {"vibeSphere": True, "orbit": False, "towns": False, "placeBlinks": False, "worldWindow": False}})
    d = client.get("/sphere", headers=riya).json()
    assert d["friends"] is None and d["hoods"] is None and d["places"] == {"worldWindow": False}

def test_own_choice_off(client, admin, riya, monkeypatch):
    cfg(client, admin, {"features": {"vibeSphere": True}})
    from app import feature_center
    monkeypatch.setattr(feature_center, "may", lambda db, u, key, *a, **k: key != "vibeSphere")
    assert client.get("/sphere", headers=riya).status_code == 404

def test_only_my_hoods_and_not_where_banned(client, admin, riya):
    cfg(client, admin, {"features": {"vibeSphere": True, "towns": True}}); uid = me(client, riya)
    with SessionLocal() as db:
        mine, banned, other = (M.Town(name=n, open=True, owner_id="u1", hue=1) for n in ("Mine", "Banned", "Other"))
        db.add_all([mine, banned, other]); db.flush()
        db.add_all([M.TownMember(town_id=mine.id, user_id=uid, role="member"), M.TownMember(town_id=mine.id, user_id="u1", role="owner"),
                    M.TownMember(town_id=banned.id, user_id=uid, role="member"), M.TownBan(town_id=banned.id, user_id=uid, by="u1")])
        db.add(M.TownBoard(town_id=mine.id, text="hello"))
        db.commit(); mid = mine.id
    hs = {h["name"]: h for h in client.get("/sphere", headers=riya).json()["hoods"]}
    assert set(hs) >= {"Mine"} and "Banned" not in hs and "Other" not in hs
    assert hs["Mine"]["members"] == 2 and hs["Mine"]["postsToday"] == 1 and set(hs["Mine"]) == {"id", "name", "hue", "members", "postsToday"} and hs["Mine"]["id"] == mid

def test_places_floor_and_never_minors(client, admin, riya):
    cfg(client, admin, {"features": {"vibeSphere": True, "placeBlinks": True}})
    for uid in ("u1", "u2", "u3", "u4", "u5", "u6"): age(uid, "1990-01-01", False)
    for uid in ("u1", "u2"): blink(uid, "Jayanagar, Bengaluru Urban")
    d = client.get("/sphere", headers=riya).json()["places"]
    assert d["active"] == []      # two people: below the floor
    blink("u3", "Jayanagar, Bengaluru Urban"); blink("u3", "jayanagar,  bengaluru urban")
    assert client.get("/sphere", headers=riya).json()["places"]["active"] == [{"place": "Jayanagar, Bengaluru Urban", "people": 3}]
    age("u3", "2012-01-01", True)
    assert client.get("/sphere", headers=riya).json()["places"]["active"] == []      # an under-18 never counts by place
    blink("u4", "Near 12.97, 77.59"); blink("u5", "Near 12.97, 77.59"); blink("u6", "Near 12.97, 77.59")
    assert all("12.97" not in x["place"] for x in client.get("/sphere", headers=riya).json()["places"]["active"])

def test_places_leave_out_expired_and_private(client, admin, riya):
    cfg(client, admin, {"features": {"vibeSphere": True, "placeBlinks": True}})
    for uid in ("u1", "u2", "u3", "u4"): age(uid, "1990-01-01", False)
    for uid in ("u1", "u2", "u3"): blink(uid, "Mylapore, Chennai")
    assert client.get("/sphere", headers=riya).json()["places"]["active"] == [{"place": "Mylapore, Chennai", "people": 3}]
    with SessionLocal() as db:
        from sqlalchemy import select
        s = db.scalars(select(M.Spark).where(M.Spark.author_id == "u3")).first(); s.expires_at = M.now_ms() - 1000
        x = db.get(M.User, "u2"); x.social = {**(x.social or {}), "privacy": {"privateAccount": True}}; db.commit()
    blink("u4", "Mylapore, Chennai")
    assert client.get("/sphere", headers=riya).json()["places"]["active"] == []      # u3's has expired, u2 is private: only u1 and u4 left
