"""Add-ons batch 15 (Hush): Expense Cards, House Rules, Place Note Drop, Countdown Together, Wake-up Buddy, Gratitude Round — plus switches."""
import time
from tests.conftest import login
from app.db import SessionLocal
from app.addons.routes_addons_b15 import B15Countdown, B15WakeCall, B15Appreciation, fire_due, ring_due, tick, week_of

def u(c, id): return login(c, f"{id}@demo.vibeloop.app")
def cfg(client, admin, body): r = client.put("/admin/config/base", json=body, headers=admin); assert r.status_code == 200, r.text
def off(client, admin, key): cfg(client, admin, {"addons": {"hush": {key: False}}})
def now(): return int(time.time() * 1000)
G, DM = "cv_weekend", "cv_u1"  # seed: Weekend Plan group (riya, u1, u4, u6 — created by u4) · riya↔u1 DM

def test_expense_cards(client, riya, admin):
    assert client.post("/addons/b15/cards", headers=riya, json={"name": "Riya", "upi": "not a upi"}).status_code == 422
    c = client.post("/addons/b15/cards", headers=riya, json={"name": "Riya K", "upi": "Riya.K@okaxis", "note": "Flat share"}).json()
    assert c["upi"] == "riya.k@okaxis" and c["mine"]
    o = u(client, "u1"); x = u(client, "u2")
    assert client.patch(f"/addons/b15/cards/{c['id']}", headers=o, json={"name": "Hijack"}).status_code == 404  # owner only
    assert client.post(f"/addons/b15/convs/{DM}/cards", headers=o, json={"cardId": c["id"]}).status_code == 404  # not their card
    assert client.post(f"/addons/b15/convs/{DM}/cards", headers=riya, json={"cardId": c["id"]}).status_code == 200
    assert client.post(f"/addons/b15/convs/{DM}/cards", headers=riya, json={"cardId": c["id"]}).status_code == 409
    client.patch(f"/addons/b15/cards/{c['id']}", headers=riya, json={"upi": "riya@ybl"})
    seen = client.get(f"/addons/b15/convs/{DM}/cards", headers=o).json(); assert seen[0]["upi"] == "riya@ybl" and not seen[0]["mine"]  # edits show everywhere
    assert client.get(f"/addons/b15/convs/{DM}/cards", headers=x).status_code == 404  # not a member
    cfg(client, admin, {"addons": {"hush": {"expenseCardsMax": 1}}})
    assert client.post("/addons/b15/cards", headers=riya, json={"name": "Two", "upi": "two@okhdfc"}).status_code == 429
    assert client.get("/admin/addons/b15/cards", headers=riya).status_code == 403
    assert len(client.get("/admin/addons/b15/cards?q=ybl", headers=admin).json()) == 1
    client.delete(f"/addons/b15/convs/{DM}/cards/{c['id']}", headers=riya); assert client.get(f"/addons/b15/convs/{DM}/cards", headers=o).json() == []
    off(client, admin, "expenseCards"); assert client.get("/addons/b15/cards", headers=riya).status_code == 403

def test_house_rules(client, riya, admin):
    z = u(client, "u4"); o = u(client, "u1")  # u4 created the group → first rule-keeper
    r = client.get(f"/addons/b15/convs/{G}/rules", headers=riya).json(); assert r["version"] == 0 and not r["isKeeper"]
    assert client.put(f"/addons/b15/convs/{G}/rules", headers=riya, json={"rules": ["Be kind"]}).status_code == 403
    assert client.put(f"/addons/b15/convs/{G}/rules", headers=z, json={"rules": []}).status_code == 422
    assert client.put(f"/addons/b15/convs/{G}/rules", headers=z, json={"rules": ["x" * 201]}).status_code == 400
    assert client.post(f"/addons/b15/convs/{G}/rules/ack", headers=riya).status_code == 409
    r = client.put(f"/addons/b15/convs/{G}/rules", headers=z, json={"rules": ["Be kind", " No spam "]}).json()
    assert r["rules"] == ["Be kind", "No spam"] and r["version"] == 1 and len(r["acknowledged"]) == 1
    r = client.post(f"/addons/b15/convs/{G}/rules/ack", headers=riya).json(); assert r["acked"] and len(r["acknowledged"]) == 2 and len(r["pending"]) == 2
    r = client.post(f"/addons/b15/convs/{G}/rules/keepers", headers=z, json={"userId": "u1", "keeper": True}).json(); assert len(r["keepers"]) == 2
    r = client.put(f"/addons/b15/convs/{G}/rules", headers=o, json={"rules": ["Be kind", "No spam", "Plans by Thursday"]}).json()
    assert r["version"] == 2 and not client.get(f"/addons/b15/convs/{G}/rules", headers=riya).json()["acked"]  # new version needs a fresh ack
    assert client.post(f"/addons/b15/convs/{G}/rules/keepers", headers=riya, json={"userId": "usr_riya", "keeper": True}).status_code == 403
    assert client.post(f"/addons/b15/convs/{G}/rules/keepers", headers=z, json={"userId": "u2", "keeper": True}).status_code == 404
    client.post(f"/addons/b15/convs/{G}/rules/keepers", headers=z, json={"userId": "u1", "keeper": False})
    assert client.post(f"/addons/b15/convs/{G}/rules/keepers", headers=z, json={"userId": "u4", "keeper": False}).status_code == 409  # last keeper
    assert client.get(f"/addons/b15/convs/{DM}/rules", headers=riya).status_code == 400  # groups only
    assert client.get(f"/addons/b15/convs/{G}/rules", headers=u(client, "u2")).status_code == 404
    off(client, admin, "houseRules"); assert client.get(f"/addons/b15/convs/{G}/rules", headers=riya).status_code == 403

def test_place_note_drop(client, riya, admin):
    o = u(client, "u1")
    assert client.post(f"/addons/b15/convs/{DM}/place-notes", headers=riya, json={"place": "Cafe", "minutes": 2}).status_code == 422
    assert client.post(f"/addons/b15/convs/{DM}/place-notes", headers=riya, json={"place": "Cafe", "minutes": 13 * 60}).status_code == 400  # default max 12h
    a = client.post(f"/addons/b15/convs/{DM}/place-notes", headers=riya, json={"place": "Third Wave Cafe", "note": "until 6", "minutes": 90}).json()
    assert a["minutesLeft"] == 90
    b = client.post(f"/addons/b15/convs/{DM}/place-notes", headers=riya, json={"place": "Library", "minutes": 30}).json()
    notes = client.get(f"/addons/b15/convs/{DM}/place-notes", headers=o).json()["notes"]
    assert [n["id"] for n in notes] == [b["id"]]  # the newer note replaced the older one
    assert client.delete(f"/addons/b15/place-notes/{b['id']}", headers=o).status_code == 403
    assert client.get(f"/addons/b15/convs/{DM}/place-notes", headers=u(client, "u2")).status_code == 404
    db = SessionLocal()
    try:
        from app.addons.routes_addons_b15 import B15PlaceNote
        db.get(B15PlaceNote, b["id"]).until_at = now() - 2 * 86_400_000; db.commit()
    finally: db.close()
    assert client.get(f"/addons/b15/convs/{DM}/place-notes", headers=o).json()["notes"] == []  # expired
    db = SessionLocal()
    try: assert tick(db) >= 1 and db.get(B15PlaceNote, b["id"]) is None
    finally: db.close()
    off(client, admin, "placeNoteDrop"); assert client.get(f"/addons/b15/convs/{DM}/place-notes", headers=riya).status_code == 403

def test_countdown_together(client, riya, admin):
    o = u(client, "u1")
    assert client.post(f"/addons/b15/convs/{G}/countdowns", headers=riya, json={"title": "Goa", "targetAt": now() - 1000}).status_code == 400
    d = client.post(f"/addons/b15/convs/{G}/countdowns", headers=riya, json={"title": "Goa trip", "targetAt": now() + 3 * 86_400_000}).json()
    assert not d["done"] and d["msLeft"] > 0
    assert client.post(f"/addons/b15/countdowns/{d['id']}/react", headers=o, json={"emoji": "💩"}).status_code == 400
    r = client.post(f"/addons/b15/countdowns/{d['id']}/react", headers=o, json={"emoji": "🔥"}).json(); assert r["reactions"] == [{"emoji": "🔥", "count": 1}]
    r = client.post(f"/addons/b15/countdowns/{d['id']}/react", headers=o, json={"emoji": "🔥"}).json(); assert r["reactions"] == [] and r["myReaction"] is None
    assert client.post(f"/addons/b15/countdowns/{d['id']}/react", headers=u(client, "u2"), json={"emoji": "🔥"}).status_code == 404
    assert client.delete(f"/addons/b15/countdowns/{d['id']}", headers=o).status_code == 403
    db = SessionLocal()
    try:
        db.get(B15Countdown, d["id"]).target_at = now() - 1000; db.commit()
        assert fire_due(db) == 1 and db.get(B15Countdown, d["id"]).fired and fire_due(db) == 0  # pushes once
    finally: db.close()
    assert client.get(f"/addons/b15/convs/{G}/countdowns", headers=o).json()["countdowns"][0]["done"]
    cfg(client, admin, {"addons": {"hush": {"countdownsPerChat": 1}}})
    client.post(f"/addons/b15/convs/{G}/countdowns", headers=riya, json={"title": "A", "targetAt": now() + 86_400_000})
    assert client.post(f"/addons/b15/convs/{G}/countdowns", headers=riya, json={"title": "B", "targetAt": now() + 86_400_000}).status_code == 429
    off(client, admin, "countdownTogether"); assert client.get(f"/addons/b15/convs/{G}/countdowns", headers=riya).status_code == 403

def test_wake_up_buddy(client, riya, admin):
    o = u(client, "u1")
    assert client.post("/addons/b15/wake", headers=riya, json={"to": "u2", "dueAt": now() + 3_600_000}).status_code == 403  # not friends
    assert client.post("/addons/b15/wake", headers=riya, json={"to": "u1", "dueAt": now() + 3 * 86_400_000}).status_code == 400
    w = client.post("/addons/b15/wake", headers=riya, json={"to": "@aanya.eats", "dueAt": now() + 3_600_000, "note": "Gym!"}).json()
    assert w["to"]["id"] == "u1" and w["status"] == "pending"
    assert client.post("/addons/b15/wake", headers=riya, json={"to": "u1", "dueAt": now() + 3_600_000 + 60_000}).status_code == 409
    assert client.post(f"/addons/b15/wake/{w['id']}/awake", headers=riya).status_code == 404  # only the sleeper confirms
    assert client.post(f"/addons/b15/wake/{w['id']}/awake", headers=o).status_code == 409  # too early
    db = SessionLocal()
    try:
        db.get(B15WakeCall, w["id"]).due_at = now() - 60_000; db.commit()
        assert ring_due(db) == 1 and db.get(B15WakeCall, w["id"]).status == "rung"
    finally: db.close()
    r = client.post(f"/addons/b15/wake/{w['id']}/awake", headers=o).json(); assert r["status"] == "awake" and r["onTime"] and r["me"]["streak"] == 1
    assert client.post(f"/addons/b15/wake/{w['id']}/awake", headers=o).status_code == 409
    w2 = client.post("/addons/b15/wake", headers=riya, json={"to": "u1", "dueAt": now() + 7_200_000}).json()
    assert client.post(f"/addons/b15/wake/{w2['id']}/cancel", headers=u(client, "u3")).status_code == 404
    assert client.post(f"/addons/b15/wake/{w2['id']}/cancel", headers=o).json()["status"] == "cancelled"
    lst = client.get("/addons/b15/wake", headers=riya).json(); assert lst["sent"][0]["buddyStreak"] == 1 and lst["received"] == []
    cfg(client, admin, {"addons": {"hush": {"wakePerDay": 2}}})
    assert client.post("/addons/b15/wake", headers=riya, json={"to": "u3", "dueAt": now() + 3_600_000}).status_code == 429
    off(client, admin, "wakeUpBuddy"); assert client.get("/addons/b15/wake", headers=riya).status_code == 403

def test_gratitude_round(client, riya, admin):
    hs = {m: u(client, m) for m in ("u1", "u4", "u6")}
    assert client.get(f"/addons/b15/convs/{DM}/gratitude", headers=riya).status_code == 400  # groups only
    assert client.post(f"/addons/b15/convs/{G}/gratitude", headers=riya, json={"toId": "usr_riya", "text": "Me!"}).status_code == 400
    assert client.post(f"/addons/b15/convs/{G}/gratitude", headers=riya, json={"toId": "u2", "text": "Nice"}).status_code == 404
    assert client.post(f"/addons/b15/convs/{G}/gratitude", headers=riya, json={"toId": "u1", "text": ""}).status_code == 422
    r = client.post(f"/addons/b15/convs/{G}/gratitude", headers=riya, json={"toId": "u1", "text": "Always brings snacks"}).json()
    assert not r["revealed"] and r["mine"]["text"] == "Always brings snacks" and len(r["waitingOn"]) == 3
    assert client.get(f"/addons/b15/convs/{G}/gratitude", headers=hs["u1"]).json()["entries"] == []  # sealed until everyone's in
    client.post(f"/addons/b15/convs/{G}/gratitude", headers=hs["u1"], json={"toId": "usr_riya", "text": "Plans every trip"})
    client.post(f"/addons/b15/convs/{G}/gratitude", headers=hs["u4"], json={"toId": "u6", "text": "Best playlists"})
    r = client.post(f"/addons/b15/convs/{G}/gratitude", headers=hs["u6"], json={"toId": "u4", "text": "Draws us birthday cards"}).json()
    assert r["revealed"] and len(r["entries"]) == 4 and any(e["aboutMe"] for e in r["entries"])
    assert client.post(f"/addons/b15/convs/{G}/gratitude", headers=riya, json={"toId": "u4", "text": "Changed my mind"}).status_code == 409
    assert client.get(f"/addons/b15/convs/{G}/gratitude?week=2999-W01", headers=riya).status_code == 400
    assert client.get(f"/addons/b15/convs/{G}/gratitude?week=bad", headers=riya).status_code == 422
    db = SessionLocal()
    try: db.add(B15Appreciation(conv_id=G, week="2025-W10", from_id="u1", to_id="u4", text="Old round")); db.commit()
    finally: db.close()
    old = client.get(f"/addons/b15/convs/{G}/gratitude?week=2025-W10", headers=riya).json(); assert old["revealed"] and old["entries"][0]["text"] == "Old round"
    assert "2025-W10" in client.get(f"/addons/b15/convs/{G}/gratitude", headers=riya).json()["pastWeeks"] and week_of().startswith("20")
    assert client.get(f"/addons/b15/convs/{G}/gratitude", headers=u(client, "u2")).status_code == 404
    off(client, admin, "gratitudeRound"); assert client.get(f"/addons/b15/convs/{G}/gratitude", headers=riya).status_code == 403

def test_admin_overview_b15(client, admin, riya):
    r = client.get("/admin/addons/b15", headers=admin).json()
    assert r["module"] == "hush" and len(r["items"]) == 6 and all(i["on"] for i in r["items"]) and {"name", "flag", "on", "week"} <= set(r["items"][0])
    assert client.get("/admin/addons/b15", headers=riya).status_code == 403
    assert client.delete("/admin/addons/b15/countdowns/nope", headers=riya).status_code == 403

def test_switches_block_deletes_b15(client, riya, admin):
    c = client.post("/addons/b15/cards", headers=riya, json={"name": "Del", "upi": "del@okaxis"}).json()
    n = client.post(f"/addons/b15/convs/{DM}/place-notes", headers=riya, json={"place": "Gym", "minutes": 30}).json()
    d = client.post(f"/addons/b15/convs/{G}/countdowns", headers=riya, json={"title": "X", "targetAt": now() + 86_400_000}).json()
    assert client.post(f"/addons/b15/convs/{DM}/cards", headers=riya, json={"cardId": c["id"]}).status_code == 200
    cfg(client, admin, {"addons": {"hush": {"expenseCards": False, "placeNoteDrop": False, "countdownTogether": False}}})  # one PUT: base config is replaced
    assert client.delete(f"/addons/b15/cards/{c['id']}", headers=riya).status_code == 403
    assert client.delete(f"/addons/b15/convs/{DM}/cards/{c['id']}", headers=riya).status_code == 403
    assert client.delete(f"/addons/b15/place-notes/{n['id']}", headers=riya).status_code == 403
    assert client.delete(f"/addons/b15/countdowns/{d['id']}", headers=riya).status_code == 403
    assert client.delete(f"/admin/addons/b15/countdowns/{d['id']}", headers=admin).status_code == 200
    assert client.delete(f"/admin/addons/b15/place-notes/{n['id']}", headers=admin).status_code == 200
    db = SessionLocal()
    try: assert db.get(B15Countdown, d["id"]) is None
    finally: db.close()
