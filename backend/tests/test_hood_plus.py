"""Audit A HD2/HD4/HD5 (vibeloop8): Hood rules re-accept, events + RSVP, reputation. features.hoodPlus OFF."""
from tests.conftest import login
from app.db import SessionLocal
from app import models as M
from app import erase_extra as E

HOUR = 3_600_000


def u(c, i): return login(c, f"{i}@demo.vibeloop.app")
def on(c, admin, v=True): r = c.put("/admin/config/base", headers=admin, json={"features": {"hoodPlus": v}}); assert r.status_code == 200, r.text


def _hood(c, owner, member, open_=True):
    t = c.post("/towns", headers=owner, json={"name": "Plus Lab", "open": open_}).json()
    if member: assert c.post(f"/towns/{t['id']}/join", headers=member, json={"acceptRules": True, "code": t.get("invite")}).status_code == 200
    return t["id"]


def test_off_by_default(client, admin):
    owner = u(client, "u1"); tid = _hood(client, owner, None)
    for m, p in (("get", "rules"), ("post", "rules/accept"), ("get", "events"), ("post", "events"), ("get", "reputation/u1")):
        assert getattr(client, m)(f"/towns/{tid}/{p}", headers=owner).status_code == 404


def test_rules_accept_and_again_after_a_change(client, admin):
    on(client, admin); owner, two = u(client, "u1"), u(client, "u2"); tid = _hood(client, owner, two)
    assert client.get(f"/towns/{tid}/rules", headers=two).json()["accepted"] is True            # no rules: nothing to accept
    assert client.post(f"/towns/{tid}/rules/accept", headers=two).status_code == 409
    client.patch(f"/towns/{tid}/settings", headers=owner, json={"rules": "Be kind."})
    assert client.get(f"/towns/{tid}/rules", headers=two).json()["accepted"] is False
    assert client.post(f"/towns/{tid}/rules/accept", headers=two).json()["accepted"]
    assert client.get(f"/towns/{tid}/rules", headers=two).json()["accepted"] is True
    client.patch(f"/towns/{tid}/settings", headers=owner, json={"rules": "Be kind. No spam."})
    r = client.get(f"/towns/{tid}/rules", headers=two).json(); assert r["accepted"] is False and r["acceptedAt"] is None


def test_events_rsvp_and_who_may(client, admin):
    on(client, admin); owner, two, three = u(client, "u1"), u(client, "u2"), u(client, "u3"); tid = _hood(client, owner, two)
    at = M.now_ms() + 2 * 86_400_000
    assert client.post(f"/towns/{tid}/events", headers=two, json={"title": "Clean-up walk", "at": at}).status_code == 403     # plain member
    assert client.post(f"/towns/{tid}/events", headers=owner, json={"title": "Old", "at": M.now_ms() - HOUR}).status_code == 400
    assert client.post(f"/towns/{tid}/events", headers=owner, json={"title": "Bad end", "at": at, "endAt": at - 1}).status_code == 400
    assert client.post(f"/towns/{tid}/events", headers=owner, json={"title": "Pay first", "at": at, "about": "visit http://x.example"}).status_code == 422
    e = client.post(f"/towns/{tid}/events", headers=owner, json={"title": "Clean-up walk", "at": at, "place": "Lake gate"}).json()
    assert e["mine"] and e["going"] == 0
    assert client.post(f"/towns/{tid}/events/{e['id']}/rsvp", headers=three, json={"answer": "yes"}).status_code == 403          # not a member
    assert client.post(f"/towns/{tid}/events/{e['id']}/rsvp", headers=two, json={"answer": "yes"}).json()["going"] == 1
    assert client.post(f"/towns/{tid}/events/{e['id']}/rsvp", headers=two, json={"answer": "maybe"}).json()["maybe"] == 1
    got = client.get(f"/towns/{tid}/events", headers=two).json()["items"]; assert [x["id"] for x in got] == [e["id"]] and got[0]["rsvp"] == "maybe"
    assert client.get(f"/towns/{tid}/events", headers=three).status_code == 200                                                   # open Hood: can look
    assert client.delete(f"/towns/{tid}/events/{e['id']}", headers=two).status_code == 403
    assert client.delete(f"/towns/{tid}/events/{e['id']}", headers=owner).json()["ok"]
    assert client.get(f"/towns/{tid}/events", headers=two).json()["items"] == []
    db = SessionLocal()
    try: assert db.query(M.KV).filter(M.KV.ns == "hoodrsvp", M.KV.key.startswith(f"{e['id']}:")).count() == 0
    finally: db.close()


def test_closed_hood_events_hidden_from_outsiders(client, admin):
    on(client, admin); owner, three = u(client, "u1"), u(client, "u3"); tid = _hood(client, owner, None, open_=False)
    assert client.get(f"/towns/{tid}/events", headers=three).status_code == 404


def test_reputation_badges(client, admin):
    on(client, admin); owner, two, three = u(client, "u1"), u(client, "u2"), u(client, "u3"); tid = _hood(client, owner, two)
    r = client.get(f"/towns/{tid}/reputation/u1", headers=two).json(); assert "founder" in r["badges"] and r["role"] == "owner"
    r = client.get(f"/towns/{tid}/reputation/u2", headers=owner).json(); assert r["badges"] == [] and r["messages"] == 0
    assert client.get(f"/towns/{tid}/reputation/u3", headers=owner).status_code == 404       # not a member
    assert client.get(f"/towns/{tid}/reputation/u1", headers=three).status_code == 403       # outsiders don't read it


def test_erased_with_the_person():
    assert "hoodrules" in E.BY_PERSON and "hoodrsvp" in E.BY_PERSON and "hoodevent" not in E.BY_OWNER   # hood_plus.erase takes the RSVPs too


def _seed(db, tid, by):
    db.add(M.KV(ns="hoodevent", key=f"{tid}:hev_x1", value={"by": by, "title": "Walk", "at": M.now_ms() + HOUR}))
    db.add(M.KV(ns="hoodrsvp", key="hev_x1:u2", value={"a": "yes"})); db.add(M.KV(ns="hoodrsvp", key="hev_x1:u3", value={"a": "maybe"}))
    db.add(M.KV(ns="hoodrules", key=f"{tid}:u2", value={"hash": "x"})); db.commit()


def _left(db, tid):
    return [(k.ns, k.key) for k in db.query(M.KV).filter(M.KV.ns.in_(["hoodevent", "hoodrsvp", "hoodrules"])) if k.key.startswith((f"{tid}:", "hev_x1:"))]


def test_erasing_the_maker_takes_others_rsvps():
    db = SessionLocal()
    try:
        _seed(db, "town_erase1", "usr_hoodgone"); E.run(db, "usr_hoodgone")   # an id with no account: no seeded person is erased; db.commit()
        assert _left(db, "town_erase1") == [("hoodrules", "town_erase1:u2")]      # u2's own accept stays; the event and BOTH answers go
    finally:
        db.query(M.KV).filter(M.KV.ns.in_(["hoodevent", "hoodrsvp", "hoodrules"])).delete(); db.commit(); db.close()


def test_forget_town_leaves_nothing():
    from app.hood_plus import forget_town
    db = SessionLocal()
    try:
        _seed(db, "town_gone1", "u1"); forget_town(db, "town_gone1"); db.commit()
        assert _left(db, "town_gone1") == []
    finally:
        db.query(M.KV).filter(M.KV.ns.in_(["hoodevent", "hoodrsvp", "hoodrules"])).delete(); db.commit(); db.close()


def test_old_events_are_pruned_and_leavers_dont_count(client, admin):
    on(client, admin); owner, two = u(client, "u1"), u(client, "u2"); tid = _hood(client, owner, two)
    db = SessionLocal()
    try:
        old = M.now_ms() - 40 * 86_400_000
        db.add(M.KV(ns="hoodevent", key=f"{tid}:hev_old", value={"by": "u1", "title": "Long ago", "at": old, "endAt": old + HOUR}))
        db.add(M.KV(ns="hoodrsvp", key="hev_old:u2", value={"a": "yes"})); db.commit()
    finally: db.close()
    e = client.post(f"/towns/{tid}/events", headers=owner, json={"title": "Next walk", "at": M.now_ms() + 86_400_000}).json()
    db = SessionLocal()
    try: assert db.get(M.KV, ("hoodevent", f"{tid}:hev_old")) is None and db.get(M.KV, ("hoodrsvp", "hev_old:u2")) is None
    finally: db.close()
    assert client.post(f"/towns/{tid}/events/{e['id']}/rsvp", headers=two, json={"answer": "yes"}).json()["going"] == 1
    assert client.post(f"/towns/{tid}/leave", headers=two).json()["ok"]
    assert client.get(f"/towns/{tid}/events", headers=owner).json()["items"][0]["going"] == 0


import pytest
@pytest.mark.parametrize("t,bad", [("ASP.NET developer", 0), ("Socket.io and Node.js", 0), ("socket.io and node.js", 0), ("5 years experience.In Chennai", 0), ("Call me.Me too", 0),
                                   ("B.Com graduate", 0), ("Rs. 500 per day", 0), ("shop.in", 1), ("http://x", 1), ("HTTPS://x", 1), ("www.x", 1), ("WWW.x", 1), ("visit http://x.example", 1),
                                   ("scam.socket.io", 1), ("node.js.in", 1), ("asp.net/x", 1), ("I know socket.io.", 0)])
def test_link_rule(t, bad):
    from app.job_board import has_link
    assert has_link(t) is bool(bad), t
