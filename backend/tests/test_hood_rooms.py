"""Audio rooms inside a Hood: members only, everywhere a live is shown; who is out of the Hood is out of the room."""
import jwt, pytest
from app import hood_rooms as H, models as M, routes_live as L
from app.db import SessionLocal
from tests.test_live import CFG, on, person
pytestmark = pytest.mark.usefixtures("dated")
NEW = {"title": "Evening hangout", "townId": "town_chai", "mode": "video", "audience": "everyone"}

@pytest.fixture
def room(client, admin, riya, monkeypatch):
    """(id, a member, somebody else, calls to the media server): Riya's room in the Chai Comedy Club, whose owner is u4"""
    from app import config
    from app.cache import cache
    from app.security import make_access
    calls = []; monkeypatch.setattr(L, "close_room", lambda cfg, r: calls.append("closed") or True); monkeypatch.setattr(L, "remove_participant", lambda cfg, r, i: calls.append(i) or True)
    on(client, admin); assert client.post("/live", json=NEW, headers=riya).status_code == 403      # OFF
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(H.BASE["features"], "hoodRooms", True); cache.clear()
    r = client.post("/live", json=NEW, headers=riya); assert r.status_code == 200, r.text
    assert jwt.decode(r.json()["token"], CFG["apiSecret"], algorithms=["HS256"])["video"]["canPublishSources"] == ["microphone"] and r.json()["audience"] == "hood"
    member, other = person("usr_hr_m"), person("usr_hr_o")
    with SessionLocal() as db:
        db.add(M.TownMember(town_id="town_chai", user_id="usr_hr_m", role="member")); db.commit(); boss = {"Authorization": f"Bearer {make_access(db.get(M.User, 'u4'))}"}
    return r.json()["id"], member, other, calls, boss

def shown(client, h, q=""): return [x["id"] for x in client.get("/live" + q, headers=h).json()]

def test_members_only(client, room):
    lid, member, other, _, _ = room; q = "?town=town_chai"
    assert shown(client, member, q) == [lid] and shown(client, other, q) == [] and lid not in shown(client, member)
    assert client.post(f"/live/{lid}/join", headers=member).status_code == 200
    for m, p, b in (("POST", "join", None), ("GET", "comments", None), ("GET", "questions", None), ("GET", "reactions", None), ("POST", "comments", {"text": "hi"})): assert client.request(m, f"/live/{lid}/{p}", headers=other, json=b).status_code == 404, p
    assert lid not in client.get("/bootstrap", headers=other).text and lid not in client.get("/bootstrap", headers=member).text

def test_only_members_start_one(client, room): assert client.post("/live", json=NEW, headers=room[2]).status_code == 404

@pytest.mark.parametrize("way", ("leave", "kick"))
def test_out_of_the_hood_is_out_of_the_room(client, room, way):
    lid, member, _, calls, boss = room
    r = client.post("/towns/town_chai/leave", headers=member) if way == "leave" else client.post("/towns/town_chai/members/usr_hr_m/kick", headers=boss)
    assert r.status_code == 200 and calls == ["usr_hr_m"] and client.post(f"/live/{lid}/join", headers=member).status_code == 404

def test_the_room_ends_with_its_host_or_its_hood(client, riya, room):
    lid, _, _, calls, _ = room; assert client.post("/towns/town_chai/leave", headers=riya).status_code == 200 and calls == ["closed"]
    with SessionLocal() as db: assert db.get(M.LiveEvent, lid).status == "ended"

def test_a_suspended_hood_closes_its_rooms(client, room):
    with SessionLocal() as db: db.get(M.Town, "town_chai").suspended = True; db.commit()
    with SessionLocal() as db: assert room[3] == ["closed"] and db.get(M.LiveEvent, room[0]).status == "ended"

def test_the_hoods_staff_may_end_it(client, riya, room):
    lid, member, _, _, boss = room; assert client.post(f"/live/{lid}/end", headers=member).status_code == 403 and client.post(f"/live/{lid}/end", headers=boss).status_code == 200
    assert client.post(f"/live/{lid}/replay", headers=riya, json={"mediaUrl": "/media/x.mp4"}).status_code == 409

def test_a_moderator_who_left_the_hood_has_no_powers(client, riya, room):
    lid, member, _, _, _ = room; assert client.post(f"/live/{lid}/mods", headers=riya, json={"handle": "usr_hr_m"}).status_code == 200
    assert client.put(f"/live/{lid}/filter", headers=member, json={"words": ["spam"]}).status_code == 200 and client.post("/towns/town_chai/leave", headers=member).status_code == 200
    assert client.put(f"/live/{lid}/filter", headers=member, json={"words": []}).status_code == 403

def test_switched_off_is_an_emergency_stop(client, riya, room, monkeypatch):
    from app.cache import cache
    lid, member, _, _, _ = room; monkeypatch.setitem(H.BASE["features"], "hoodRooms", False); cache.clear()
    assert client.post(f"/live/{lid}/join", headers=member).status_code == 404 and shown(client, member, "?town=town_chai") == []
    assert client.post(f"/live/{lid}/end", headers=riya).status_code == 200      # the host can still end it
    with SessionLocal() as db: assert db.get(M.KV, (H.NS, lid)) is None

def test_leaving_a_hood_without_a_room_asks_nobody(client, room, monkeypatch):
    monkeypatch.setattr(H, "clear", lambda *a: pytest.fail("no room there"))
    with SessionLocal() as db: db.add(M.TownMember(town_id="town_indie", user_id="usr_hr_o", role="member")); db.commit()
    assert client.post("/towns/town_indie/leave", headers=room[2]).status_code == 200
