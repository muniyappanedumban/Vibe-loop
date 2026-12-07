"""Add-ons batch 10 (Glow): Sunrise Notes, Remix Relay, Neighbour Nod, Creator Polls Board, Compliment Cards, Event Countdowns — plus switches."""
import time
from datetime import datetime, timezone, timedelta
from tests.conftest import login
from app.db import SessionLocal
from app import models as M
from app.addons import routes_addons_b10 as B

def u(c, id): return login(c, f"{id}@demo.vibeloop.app")
def cfg(client, admin, body): r = client.put("/admin/config/base", json=body, headers=admin); assert r.status_code == 200, r.text
def off(client, admin, key): cfg(client, admin, {"addons": {"glow": {key: False}}})
def now(): return int(time.time() * 1000)
DAY = 86_400_000

def block(a: str, b: str):
    db = SessionLocal()
    try: db.add(M.Edge(user_id=a, kind="block", target=b)); db.commit()
    finally: db.close()

def test_sunrise_math():
    t = int(datetime(2026, 3, 10, 22, 0, tzinfo=timezone.utc).timestamp() * 1000)  # 03:30 on the 11th in IST (+330)
    s = B.sunrise_at("06:15", 330, t)
    assert datetime.fromtimestamp(s / 1000, timezone(timedelta(minutes=330))).strftime("%Y-%m-%d %H:%M") == "2026-03-12 06:15"
    s2 = B.sunrise_at("05:00", 0, t)
    assert datetime.fromtimestamp(s2 / 1000, timezone.utc).strftime("%Y-%m-%d %H:%M") == "2026-03-11 05:00"

def test_sunrise_notes(client, riya, admin):
    assert client.post("/addons/b10/sunrise", headers=riya, json={"text": "Morning!", "time": "13:00", "tzOffset": 330}).status_code == 400
    assert client.post("/addons/b10/sunrise", headers=riya, json={"text": "Morning!", "time": "6:00", "tzOffset": 330}).status_code == 422
    assert client.post("/addons/b10/sunrise", headers=riya, json={"text": "", "time": "06:00"}).status_code == 422
    n = client.post("/addons/b10/sunrise", headers=riya, json={"text": "Good morning, loop!", "time": "06:10", "tzOffset": 330}).json()
    assert n["state"] == "scheduled" and n["hideAt"] - n["showAt"] == DAY and n["showAt"] > now()
    assert client.post("/addons/b10/sunrise", headers=riya, json={"text": "Again", "time": "06:10", "tzOffset": 330}).status_code == 409
    o = u(client, "u1")
    assert client.get("/addons/b10/sunrise/u/usr_riya", headers=o).json()["notes"] == []  # scheduled notes stay hidden
    db = SessionLocal(); x = db.get(B.B10SunriseNote, n["id"]); x.show_at = now() - 1000; x.hide_at = now() + DAY; db.commit(); db.close()
    assert client.get("/addons/b10/sunrise/u/usr_riya", headers=o).json()["notes"][0]["text"] == "Good morning, loop!"
    assert client.get("/addons/b10/sunrise", headers=riya).json()["live"][0]["id"] == n["id"]
    assert client.delete(f"/addons/b10/sunrise/{n['id']}", headers=o).status_code == 404
    cfg(client, admin, {"addons": {"glow": {"sunriseNotesPending": 1}}})
    assert client.post("/addons/b10/sunrise", headers=riya, json={"text": "Another", "time": "07:00", "tzOffset": 0}).status_code == 429
    block("u1", "usr_riya"); assert client.get("/addons/b10/sunrise/u/usr_riya", headers=o).status_code == 404
    off(client, admin, "sunriseNotes"); assert client.get("/addons/b10/sunrise", headers=riya).status_code == 403

def test_remix_relay(client, riya, admin):
    assert client.post("/addons/b10/relays", headers=riya, json={"title": "Night bus", "firstLine": "The bus never came.", "maxLinks": 1}).status_code == 422
    assert client.post("/addons/b10/relays", headers=riya, json={"title": "Night bus", "firstLine": "The bus never came.", "maxLinks": 500}).status_code == 422
    cfg(client, admin, {"addons": {"glow": {"remixRelayMaxLinks": 5}}})
    assert client.post("/addons/b10/relays", headers=riya, json={"title": "Night bus", "firstLine": "x" * 5, "maxLinks": 9}).status_code == 400
    r = client.post("/addons/b10/relays", headers=riya, json={"title": "Night bus", "firstLine": "The bus never came.", "maxLinks": 3}).json()
    assert r["count"] == 1 and r["links"][0]["line"] == "The bus never came." and not r["canAdd"]
    assert client.post(f"/addons/b10/relays/{r['id']}/links", headers=riya, json={"line": "Again me"}).status_code == 409
    o, p, q = u(client, "u1"), u(client, "u2"), u(client, "u3")
    assert client.post(f"/addons/b10/relays/{r['id']}/links", headers=o, json={"line": "So we walked."}).json()["count"] == 2
    assert client.post(f"/addons/b10/relays/{r['id']}/close", headers=o).status_code == 403
    done = client.post(f"/addons/b10/relays/{r['id']}/links", headers=p, json={"line": "And found the sea."}).json()
    assert done["status"] == "closed" and done["count"] == 3
    assert client.post(f"/addons/b10/relays/{r['id']}/links", headers=q, json={"line": "Too late"}).status_code == 409
    assert client.delete(f"/addons/b10/relays/{r['id']}", headers=o).status_code == 403
    assert client.get("/addons/b10/relays", headers=q).json()["closed"][0]["id"] == r["id"]
    off(client, admin, "remixRelay"); assert client.get("/addons/b10/relays", headers=riya).status_code == 403

def test_neighbour_nod(client, riya, admin):
    db = SessionLocal()      # R152: adults only
    for i in ("usr_riya", "u1", "u2"): x = db.get(M.User, i); x.profile = {**(x.profile or {}), "birthDate": "1995-01-01"}
    db.commit(); db.close()
    assert client.post("/addons/b10/nod/u1", headers=riya).status_code == 409  # no area yet
    assert client.put("/addons/b10/nod/area", headers=riya, json={"area": "I"}).status_code == 422
    client.put("/addons/b10/nod/area", headers=riya, json={"area": " Indiranagar "})
    o, p = u(client, "u1"), u(client, "u2")
    client.put("/addons/b10/nod/area", headers=o, json={"area": "indiranagar"})
    client.put("/addons/b10/nod/area", headers=p, json={"area": "Koramangala"})
    g = client.get("/addons/b10/nod", headers=riya).json()
    assert g["area"] == "Indiranagar" and [x["user"]["id"] for x in g["neighbours"]] == ["u1"]
    assert client.post("/addons/b10/nod/u2", headers=riya).status_code == 404  # different area
    assert client.post("/addons/b10/nod/usr_riya", headers=riya).status_code == 400
    r = client.post("/addons/b10/nod/u1", headers=riya).json(); assert r["matches"] == [] and r["neighbours"][0]["nodded"]
    assert client.post("/addons/b10/nod/u1", headers=riya).status_code == 409
    g1 = client.get("/addons/b10/nod", headers=o).json()
    assert g1["waiting"] == 1 and g1["matches"] == [] and not g1["neighbours"][0]["nodded"]  # anonymous until mutual
    m = client.post("/addons/b10/nod/usr_riya", headers=o).json(); assert m["matches"][0]["user"]["id"] == "usr_riya"
    assert client.get("/addons/b10/nod", headers=riya).json()["matches"][0]["user"]["id"] == "u1"
    cfg(client, admin, {"addons": {"glow": {"neighbourNodsPerDay": 1}}})
    client.put("/addons/b10/nod/area", headers=p, json={"area": "Indiranagar"})
    assert client.post("/addons/b10/nod/u2", headers=riya).status_code == 429
    off(client, admin, "neighbourNod"); assert client.get("/addons/b10/nod", headers=riya).status_code == 403

def test_creator_polls_board(client, riya, admin):
    assert client.post("/addons/b10/polls", headers=riya, json={"question": "Next episode?", "options": ["A"]}).status_code == 422
    assert client.post("/addons/b10/polls", headers=riya, json={"question": "Next episode?", "options": ["Chai", "chai"]}).status_code == 422
    qs = [client.post("/addons/b10/polls", headers=riya, json={"question": f"Question number {i}?", "options": ["Yes", "No"]}).json() for i in range(3)]
    assert client.post("/addons/b10/polls", headers=riya, json={"question": "One too many?", "options": ["Yes", "No"]}).status_code == 409
    o = u(client, "u1")  # u1 is followed by riya; riya is not private
    assert client.post(f"/addons/b10/polls/{qs[0]['id']}/vote", headers=riya, json={"option": 0}).status_code == 400
    assert client.post(f"/addons/b10/polls/{qs[0]['id']}/vote", headers=o, json={"option": 2}).status_code == 400
    v = client.post(f"/addons/b10/polls/{qs[0]['id']}/vote", headers=o, json={"option": 1}).json(); assert v["tally"] == [0, 1] and v["myVote"] == 1
    assert client.post(f"/addons/b10/polls/{qs[0]['id']}/outcome", headers=o, json={"note": "Not mine"}).status_code == 403
    c = client.post(f"/addons/b10/polls/{qs[0]['id']}/outcome", headers=riya, json={"note": "No it is — new set next week"}).json()
    assert c["status"] == "closed" and c["outcome"]
    assert client.post(f"/addons/b10/polls/{qs[0]['id']}/vote", headers=o, json={"option": 0}).status_code == 409
    b = client.get("/addons/b10/polls/u/usr_riya", headers=o).json(); assert len(b["pinned"]) == 2 and b["answered"][0]["id"] == qs[0]["id"]
    assert client.post("/addons/b10/polls", headers=riya, json={"question": "Room again now?", "options": ["Yes", "No"]}).status_code == 200
    block("usr_riya", "u1"); assert client.get("/addons/b10/polls/u/usr_riya", headers=o).status_code == 404
    off(client, admin, "creatorPollsBoard"); assert client.get("/addons/b10/polls", headers=riya).status_code == 403

def test_compliment_cards(client, riya, admin):
    assert client.post("/addons/b10/cards", headers=riya, json={"to": "u1", "template": "nope", "message": "You rock"}).status_code == 400
    assert client.post("/addons/b10/cards", headers=riya, json={"to": "u2", "template": "sunbeam", "message": "You rock"}).status_code == 403  # not a friend
    assert client.post("/addons/b10/cards", headers=riya, json={"to": "u1", "template": "sunbeam", "message": ""}).status_code == 422
    assert any(f["id"] == "u1" for f in client.get("/addons/b10/cards/friends", headers=riya).json())
    c = client.post("/addons/b10/cards", headers=riya, json={"to": "u1", "template": "sunbeam", "message": "Your dosa reels make my mornings"}).json()
    assert c["status"] == "pending"
    o = u(client, "u1")
    assert client.get("/addons/b10/cards/shelf/u1", headers=riya).json()["cards"] == []  # recipient decides
    assert client.post(f"/addons/b10/cards/{c['id']}/shelf", headers=riya, json={"show": True}).status_code == 404  # sender can't shelve
    assert client.get("/addons/b10/cards", headers=o).json()["inbox"][0]["id"] == c["id"]
    assert client.post(f"/addons/b10/cards/{c['id']}/shelf", headers=o, json={"show": True}).json()["status"] == "shown"
    assert client.get("/addons/b10/cards/shelf/u1", headers=u(client, "u2")).json()["cards"][0]["message"].startswith("Your dosa")
    client.post(f"/addons/b10/cards/{c['id']}/shelf", headers=o, json={"show": False})
    assert client.get("/addons/b10/cards/shelf/u1", headers=riya).json()["cards"] == []
    cfg(client, admin, {"addons": {"glow": {"complimentCardsPerDay": 1}}})
    assert client.post("/addons/b10/cards", headers=riya, json={"to": "u3", "template": "anchor", "message": "Thanks for the SIP tips"}).status_code == 429
    off(client, admin, "complimentCards"); assert client.get("/addons/b10/cards", headers=riya).status_code == 403

def test_event_countdowns(client, riya, admin):
    assert client.post("/addons/b10/countdowns", headers=riya, json={"title": "Launch", "eventAt": now() + 60_000}).status_code == 400
    assert client.post("/addons/b10/countdowns", headers=riya, json={"title": "", "eventAt": now() + 5 * DAY}).status_code == 422
    c = client.post("/addons/b10/countdowns", headers=riya, json={"title": "Ep 5 premiere", "eventAt": now() + 3 * DAY}).json()
    assert c["mine"] and c["subscribers"] == 0
    assert client.post(f"/addons/b10/countdowns/{c['id']}/subscribe", headers=riya).status_code == 400
    o = u(client, "u1")
    assert client.post(f"/addons/b10/countdowns/{c['id']}/subscribe", headers=o).json()["subscribed"]
    assert client.get("/addons/b10/countdowns/u/usr_riya", headers=o).json()["countdowns"][0]["subscribers"] == 1
    db = SessionLocal(); x = db.get(B.B10Countdown, c["id"]); x.event_at = now() + 3_600_000 * 5; db.commit(); db.close()
    assert client.post("/admin/addons/b10/countdowns/remind", headers=riya).status_code == 403
    assert client.post("/admin/addons/b10/countdowns/remind", headers=admin).json()["sent"] == 1
    assert client.post("/admin/addons/b10/countdowns/remind", headers=admin).json()["sent"] == 0  # only once
    assert client.delete(f"/addons/b10/countdowns/{c['id']}", headers=o).status_code == 404
    cfg(client, admin, {"addons": {"glow": {"eventCountdownsMax": 1}}})
    assert client.post("/addons/b10/countdowns", headers=riya, json={"title": "Second", "eventAt": now() + 4 * DAY}).status_code == 409
    off(client, admin, "eventCountdowns"); assert client.get("/addons/b10/countdowns", headers=riya).status_code == 403

def test_admin_overview_b10(client, admin, riya):
    r = client.get("/admin/addons/b10", headers=admin).json(); assert r["module"] == "glow" and len(r["items"]) == 6 and all(i["on"] for i in r["items"])
    assert {"name", "flag", "on", "week"} <= set(r["items"][0])
    assert client.get("/admin/addons/b10", headers=riya).status_code == 403

def test_b10_switch_blocks_writes_and_deletes(client, riya, admin):
    n = client.post("/addons/b10/sunrise", headers=riya, json={"text": "Hello sun", "time": "06:00", "tzOffset": 0}).json()
    r = client.post("/addons/b10/relays", headers=riya, json={"title": "Switch test", "firstLine": "Once upon", "maxLinks": 3}).json()
    c = client.post("/addons/b10/countdowns", headers=riya, json={"title": "Show", "eventAt": now() + 3 * DAY}).json()
    cfg(client, admin, {"addons": {"glow": {k: False for k in ("sunriseNotes", "remixRelay", "eventCountdowns", "neighbourNod", "complimentCards", "creatorPollsBoard")}}})
    assert client.delete(f"/addons/b10/sunrise/{n['id']}", headers=riya).status_code == 403
    assert client.delete(f"/addons/b10/relays/{r['id']}", headers=riya).status_code == 403
    assert client.delete(f"/addons/b10/countdowns/{c['id']}", headers=riya).status_code == 403
    assert client.delete("/addons/b10/nod/area", headers=riya).status_code == 403
    assert client.post("/addons/b10/cards", headers=riya, json={"to": "u1", "template": "sunbeam", "message": "Hi there"}).status_code == 403
    assert client.post("/addons/b10/polls", headers=riya, json={"question": "Still on?", "options": ["Yes", "No"]}).status_code == 403

def test_b10_private_owner_hides_relay_and_cards_idor(client, riya, admin):
    r = client.post("/addons/b10/relays", headers=riya, json={"title": "Private tale", "firstLine": "Shh now", "maxLinks": 3}).json()
    db = SessionLocal(); x = db.get(M.User, "usr_riya"); x.profile = {**(x.profile or {}), "social_private": True}; db.commit(); db.close()
    q = u(client, "u3")
    follows = client.get("/addons/b10/relays", headers=q).json()
    db = SessionLocal(); followed = db.get(M.Edge, ("u3", "follow", "usr_riya")) is not None; db.close()
    if not followed:
        assert all(x["id"] != r["id"] for x in follows["open"])
        assert client.get(f"/addons/b10/relays/{r['id']}", headers=q).status_code == 404
        assert client.post(f"/addons/b10/relays/{r['id']}/links", headers=q, json={"line": "Peek"}).status_code == 404
    c = client.post("/addons/b10/cards", headers=u(client, "u1"), json={"to": "usr_riya", "template": "anchor", "message": "Steady"})
    if c.status_code == 200:
        cid = c.json()["id"]
        assert client.post(f"/addons/b10/cards/{cid}/shelf", headers=q, json={"show": True}).status_code == 404
        assert client.delete(f"/addons/b10/cards/{cid}", headers=q).status_code == 404
