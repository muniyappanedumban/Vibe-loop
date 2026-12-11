"""R167.11 VibeQuest check-ins (bg vibeloop8): a place NAME, never coordinates; switch + own choice + place gate; never under-18s; one per place a day."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.test_trust_safety import cfg
from tests.test_place_blinks import age

PLACE = "Jayanagar, Bengaluru Urban"

@pytest.fixture()
def gate(monkeypatch):
    from app import location_gate as G
    monkeypatch.setattr(G, "allowed", lambda db, u: True)      # the gate itself is tested in test_location_gate; here: what it lets through
    age("usr_riya", "1990-01-01", False)      # a known adult (the demo account has no date of birth)

def me(client, h): return client.get("/me", headers=h).json()["id"]

def test_off_closed_by_default(client, riya):
    assert client.post("/quest/checkin", headers=riya, json={"place": PLACE}).status_code == 404
    assert client.get("/quest/checkins", headers=riya).status_code == 404

def test_the_real_place_gate_keeps_it_closed(client, admin, riya):
    cfg(client, admin, {"features": {"vibeQuest": True}})
    assert client.post("/quest/checkin", headers=riya, json={"place": PLACE}).status_code == 403      # no stage, no testers: closed

def test_check_in_once_a_day_and_missions_see_it(client, admin, riya, gate):
    cfg(client, admin, {"features": {"vibeQuest": True}}); uid = me(client, riya); before = M.now_ms() - 1
    a = client.post("/quest/checkin", headers=riya, json={"place": f"  {PLACE} "}).json()
    b = client.post("/quest/checkin", headers=riya, json={"place": PLACE.upper()}).json()
    assert a["new"] and not b["new"] and a["key"] == b["key"] and a["place"] == PLACE
    from app.quest_checkin import checked_in
    with SessionLocal() as db:
        assert checked_in(db, uid, PLACE, before) and checked_in(db, uid, PLACE.lower(), before)
        assert not checked_in(db, uid, PLACE, M.now_ms() + 60_000) and not checked_in(db, uid, "Basavanagudi", before) and not checked_in(db, "u1", PLACE, before)
    assert [x["place"] for x in client.get("/quest/checkins", headers=riya).json()["items"]] == [PLACE]

def test_coordinates_are_refused(client, admin, riya, gate):
    cfg(client, admin, {"features": {"vibeQuest": True}})
    assert client.post("/quest/checkin", headers=riya, json={"place": "Near 12.97, 77.59"}).status_code == 400

def test_never_under_18(client, admin, riya, gate):
    cfg(client, admin, {"features": {"vibeQuest": True}}); age(me(client, riya), "2012-01-01", True)
    assert client.post("/quest/checkin", headers=riya, json={"place": PLACE}).status_code == 403

def test_own_choice_off_closes_it(client, admin, riya, gate, monkeypatch):
    cfg(client, admin, {"features": {"vibeQuest": True}})
    from app import feature_center
    monkeypatch.setattr(feature_center, "may", lambda db, u, key, *a, **k: key != "vibeQuest")
    assert client.post("/quest/checkin", headers=riya, json={"place": PLACE}).status_code == 404

def test_take_back_own_only_even_when_off(client, admin, riya, gate):
    cfg(client, admin, {"features": {"vibeQuest": True}}); k = client.post("/quest/checkin", headers=riya, json={"place": PLACE}).json()["key"]
    from tests.conftest import login
    other = login(client, "u1@demo.vibeloop.app")
    assert client.delete(f"/quest/checkins/{k}", headers=other).status_code == 404
    cfg(client, admin, {"features": {"vibeQuest": False}})
    assert client.delete(f"/quest/checkins/{k}", headers=riya).status_code == 200
    with SessionLocal() as db: assert db.get(M.KV, ("questci", k)) is None

def test_marks_own_travel_place_visited(client, admin, riya, gate):
    cfg(client, admin, {"features": {"vibeQuest": True}}); uid = me(client, riya)
    from app.travel import TravelSave
    with SessionLocal() as db: db.add(TravelSave(user_id=uid, place=PLACE.lower())); db.add(TravelSave(user_id="u1", place=PLACE)); db.commit()
    client.post("/quest/checkin", headers=riya, json={"place": PLACE})
    with SessionLocal() as db:
        from sqlalchemy import select
        got = {r.user_id: r.visited for r in db.scalars(select(TravelSave))}
    assert got[uid] is True and got["u1"] is False      # only the person's own list

def test_a_day_has_a_limit(client, admin, riya, gate, monkeypatch):
    cfg(client, admin, {"features": {"vibeQuest": True}})
    from app import quest_checkin as Q
    monkeypatch.setattr(Q, "PER_DAY", 2)
    assert [client.post("/quest/checkin", headers=riya, json={"place": f"Place {i}"}).status_code for i in range(3)] == [200, 200, 429]

def test_long_place_names_keep_their_own_key(client, admin, riya, gate):
    cfg(client, admin, {"features": {"vibeQuest": True}}); uid = me(client, riya); before = M.now_ms() - 1
    a, b = "A" * 60 + " Market Road, Bengaluru Urban Karnataka", "A" * 60 + " Temple Street, Bengaluru Urban Karnataka"
    ka, kb = (client.post("/quest/checkin", headers=riya, json={"place": p}).json() for p in (a, b))
    assert ka["new"] and kb["new"] and ka["key"] != kb["key"] and len(ka["key"]) <= 80 and ka["key"].endswith(":" + ka["key"].rsplit(":", 1)[1])
    from app.quest_checkin import checked_in
    with SessionLocal() as db: assert checked_in(db, uid, a, before) and checked_in(db, uid, b, before)
    assert {x["place"] for x in client.get("/quest/checkins", headers=riya).json()["items"]} == {a, b}
