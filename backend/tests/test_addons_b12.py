"""Add-ons batch 12 (Glow): Fit Check, Study Notes Exchange, Pet Corner, Local Deals Board, Daily Doodle Prompt, Creator Milestones — plus switches."""
import time
from sqlalchemy import delete
from tests.conftest import login
from app.db import SessionLocal
from app import models as M
from app.addons.routes_addons_b12 import B12Doodle, B12Milestone

def u(c, id): return login(c, f"{id}@demo.vibeloop.app")
def cfg(client, admin, body): r = client.put("/admin/config/base", json=body, headers=admin); assert r.status_code == 200, r.text
def off(client, admin, key): cfg(client, admin, {"addons": {"glow": {key: False}}})
def now(): return int(time.time() * 1000)
def media(owner: str, mid: str, kind: str = "image") -> str:
    db = SessionLocal()
    try: db.add(M.MediaFile(id=mid, owner_id=owner, mime="image/png" if kind == "image" else "video/mp4", size=100, kind=kind)); db.commit()
    finally: db.close()
    return f"/media/{mid}.png"
def block(a: str, b: str):
    db = SessionLocal()
    try: db.add(M.Edge(user_id=a, kind="block", target=b)); db.commit()
    finally: db.close()

def test_fit_check(client, riya, admin):
    img = media("usr_riya", "mb12fit1"); other = media("u1", "mb12fit2"); vid = media("usr_riya", "mb12fit3", "video")
    assert client.post("/addons/b12/fits", headers=riya, json={"mediaUrl": other, "items": ["Jacket"]}).status_code == 400  # not my upload
    assert client.post("/addons/b12/fits", headers=riya, json={"mediaUrl": vid, "items": ["Jacket"]}).status_code == 400
    assert client.post("/addons/b12/fits", headers=riya, json={"mediaUrl": img, "items": []}).status_code == 422
    assert client.post("/addons/b12/fits", headers=riya, json={"mediaUrl": "https://evil.example/x.png", "items": ["a"]}).status_code == 422
    f = client.post("/addons/b12/fits", headers=riya, json={"mediaUrl": img, "caption": "Monsoon fit", "items": ["Denim jacket", "denim jacket ", "White sneakers"]})
    assert f.status_code == 200, f.text; f = f.json(); assert f["items"] == ["Denim jacket", "White sneakers"]
    assert client.put(f"/addons/b12/fits/{f['id']}/rating", headers=riya, json={"style": 5, "colour": 5, "vibe": 5}).status_code == 400  # own
    o, p = u(client, "u1"), u(client, "u2")
    assert client.put(f"/addons/b12/fits/{f['id']}/rating", headers=o, json={"style": 6, "colour": 1, "vibe": 1}).status_code == 422
    client.put(f"/addons/b12/fits/{f['id']}/rating", headers=o, json={"style": 4, "colour": 2, "vibe": 5})
    r = client.put(f"/addons/b12/fits/{f['id']}/rating", headers=p, json={"style": 2, "colour": 4, "vibe": 3}).json()
    assert r["ratings"] == 2 and r["averages"] == {"style": 3.0, "colour": 3.0, "vibe": 4.0} and r["myRating"]["style"] == 2
    r = client.put(f"/addons/b12/fits/{f['id']}/rating", headers=p, json={"style": 4, "colour": 4, "vibe": 3}).json(); assert r["ratings"] == 2  # changeable
    assert client.delete(f"/addons/b12/fits/{f['id']}", headers=o).status_code == 403
    cfg(client, admin, {"addons": {"glow": {"fitCheckMaxItems": 1}}})
    assert client.post("/addons/b12/fits", headers=riya, json={"mediaUrl": img, "items": ["a", "b"]}).status_code == 400
    block("u2", "usr_riya"); assert client.get(f"/addons/b12/fits/{f['id']}", headers=p).status_code == 404
    assert all(x["id"] != f["id"] for x in client.get("/addons/b12/fits", headers=p).json()["items"])
    off(client, admin, "fitCheck"); assert client.get("/addons/b12/fits", headers=riya).status_code == 403
    assert client.delete(f"/addons/b12/fits/{f['id']}", headers=riya).status_code == 403  # switch enforced on delete too
    assert client.put(f"/addons/b12/fits/{f['id']}/rating", headers=o, json={"style": 1, "colour": 1, "vibe": 1}).status_code == 403

def test_study_notes(client, riya, admin):
    o = u(client, "u1")  # seed: riya follows u1
    db = SessionLocal(); db.execute(delete(M.Edge).where(M.Edge.user_id == "u2", M.Edge.kind == "follow", M.Edge.target == "u1")); db.commit(); db.close()
    assert client.post("/addons/b12/notes", headers=o, json={"title": "", "subject": "Maths", "text": "x"}).status_code == 422
    n = client.post("/addons/b12/notes", headers=o, json={"title": "Integration tricks", "subject": "  calculus ", "text": "u-substitution first"}).json()
    assert n["subject"] == "Calculus"
    client.post("/addons/b12/notes", headers=o, json={"title": "Cell parts", "subject": "Biology", "text": "Mitochondria"})
    feed = client.get("/addons/b12/notes", headers=riya).json(); assert {x["id"] for x in feed["items"]} >= {n["id"]} and "Biology" in feed["subjects"]
    assert [x["title"] for x in client.get("/addons/b12/notes?subject=calculus", headers=riya).json()["items"]] == ["Integration tricks"]
    p = u(client, "u2")  # not a follower → can't see it
    assert client.get(f"/addons/b12/notes/{n['id']}", headers=p).status_code == 404
    assert client.post(f"/addons/b12/notes/{n['id']}/upvote", headers=p).status_code == 404
    assert client.post(f"/addons/b12/notes/{n['id']}/upvote", headers=o).status_code == 400  # own
    assert client.post(f"/addons/b12/notes/{n['id']}/upvote", headers=riya).json()["upvotes"] == 1
    assert client.post(f"/addons/b12/notes/{n['id']}/save", headers=riya).json()["saved"]
    assert [x["id"] for x in client.get("/addons/b12/notes?saved=true", headers=riya).json()["items"]] == [n["id"]]
    assert client.delete(f"/addons/b12/notes/{n['id']}", headers=riya).status_code == 403
    cfg(client, admin, {"addons": {"glow": {"studyNotesPerDay": 2}}})
    assert client.post("/addons/b12/notes", headers=o, json={"title": "More", "subject": "Biology", "text": "x"}).status_code == 429
    off(client, admin, "studyNotes"); assert client.get("/addons/b12/notes", headers=riya).status_code == 403

def test_pet_corner(client, riya, admin):
    img = media("usr_riya", "mb12pet1")
    assert client.post("/addons/b12/pets", headers=riya, json={"name": "Momo", "species": "dragon"}).status_code == 422
    assert client.post("/addons/b12/pets", headers=riya, json={"name": "Momo", "species": "cat", "mediaUrl": media("u1", "mb12pet2")}).status_code == 400
    pet = client.post("/addons/b12/pets", headers=riya, json={"name": "Momo", "species": "cat", "bio": "Naps professionally", "mediaUrl": img}).json()
    o, p = u(client, "u1"), u(client, "u2")
    assert client.post(f"/addons/b12/pets/{pet['id']}/like", headers=riya).status_code == 400
    assert client.post(f"/addons/b12/pets/{pet['id']}/follow", headers=o).json()["following"]
    client.post(f"/addons/b12/pets/{pet['id']}/like", headers=o); r = client.post(f"/addons/b12/pets/{pet['id']}/like", headers=p).json()
    assert r["likes"] == 2 and r["liked"]
    other = client.post("/addons/b12/pets", headers=o, json={"name": "Bruno", "species": "dog"}).json()
    client.post(f"/addons/b12/pets/{other['id']}/like", headers=riya)
    d = client.get("/addons/b12/pets", headers=p).json(); assert d["petOfWeek"]["id"] == pet["id"] and d["petOfWeek"]["weekLikes"] == 2
    assert [x["id"] for x in client.get("/addons/b12/pets?following=true", headers=o).json()["pets"]] == [pet["id"]]
    assert client.put(f"/addons/b12/pets/{pet['id']}", headers=o, json={"name": "Hacked", "species": "cat"}).status_code == 403
    assert client.put(f"/addons/b12/pets/{pet['id']}", headers=riya, json={"name": "Momo II", "species": "cat", "mediaUrl": img}).json()["name"] == "Momo II"
    cfg(client, admin, {"addons": {"glow": {"petCornerMaxPets": 1}}})
    assert client.post("/addons/b12/pets", headers=riya, json={"name": "Second", "species": "fish"}).status_code == 429
    assert client.get("/addons/b12/pets?species=dragon", headers=riya).status_code == 422
    off(client, admin, "petCorner"); assert client.get("/addons/b12/pets", headers=riya).status_code == 403
    assert client.delete(f"/addons/b12/pets/{pet['id']}", headers=riya).status_code == 403

def test_local_deals(client, riya, admin):
    assert client.post("/addons/b12/deals", headers=riya, json={"shop": "Chai Point", "text": "2 for 1 chai", "area": "Indiranagar", "expiresAt": now() - 1}).status_code == 400
    assert client.post("/addons/b12/deals", headers=riya, json={"shop": "Chai Point", "text": "2 for 1 chai", "area": "Indiranagar", "expiresAt": now() + 400 * 86_400_000}).status_code == 400
    d = client.post("/addons/b12/deals", headers=riya, json={"shop": "Chai Point", "text": "2 for 1 chai", "area": "indiranagar", "expiresAt": now() + 86_400_000}).json()
    assert d["area"] == "Indiranagar"
    o, p, q = u(client, "u1"), u(client, "u2"), u(client, "u3")
    assert client.post(f"/addons/b12/deals/{d['id']}/upvote", headers=riya).status_code == 400
    assert client.post(f"/addons/b12/deals/{d['id']}/upvote", headers=o).json()["upvotes"] == 1
    assert [x["id"] for x in client.get("/addons/b12/deals?area=INDIRANAGAR", headers=o).json()["items"]] == [d["id"]]
    assert client.post(f"/addons/b12/deals/{d['id']}/report", headers=o, json={"reason": "bogus"}).status_code == 422
    cfg(client, admin, {"addons": {"glow": {"localDealsHideAt": 2}}})
    assert not client.post(f"/addons/b12/deals/{d['id']}/report", headers=o, json={"reason": "fake"}).json()["hidden"]
    assert client.post(f"/addons/b12/deals/{d['id']}/report", headers=o, json={"reason": "fake"}).status_code == 409
    assert client.post(f"/addons/b12/deals/{d['id']}/report", headers=p, json={"reason": "spam"}).json()["hidden"]
    assert client.get("/addons/b12/deals", headers=q).json()["items"] == []  # hidden for review
    rep = client.get("/admin/addons/b12/deals/reported", headers=admin).json(); assert rep[0]["reports"] == 2
    assert client.get("/admin/addons/b12/deals/reported", headers=riya).status_code == 403
    client.post(f"/admin/addons/b12/deals/{d['id']}", headers=admin, json={"action": "restore"})
    assert len(client.get("/addons/b12/deals", headers=q).json()["items"]) == 1
    from app.addons.routes_addons_b12 import B12Deal
    db = SessionLocal(); db.get(B12Deal, d["id"]).expires_at = now() - 1; db.commit(); db.close()
    assert client.get("/addons/b12/deals", headers=q).json()["items"] == []  # expired automatically
    assert client.post(f"/addons/b12/deals/{d['id']}/upvote", headers=q).status_code == 409
    assert client.delete(f"/addons/b12/deals/{d['id']}", headers=o).status_code == 403
    off(client, admin, "localDeals"); assert client.get("/addons/b12/deals", headers=riya).status_code == 403
    assert client.delete(f"/addons/b12/deals/{d['id']}", headers=riya).status_code == 403

def test_daily_doodle(client, riya, admin):
    from app.addons.routes_addons_b12 import today
    assert client.put("/admin/addons/b12/doodle-words", headers=riya, json={"day": today(), "word": "Kite"}).status_code == 403
    assert client.put("/admin/addons/b12/doodle-words", headers=admin, json={"day": "2020-01-01", "word": "Kite"}).status_code == 400
    assert client.put("/admin/addons/b12/doodle-words", headers=admin, json={"day": today(), "word": "Paper kite"}).status_code == 200
    g = client.get("/addons/b12/doodles", headers=riya).json(); assert g["word"] == "Paper kite" and g["mine"] is None
    assert client.post("/addons/b12/doodles", headers=riya, json={"mediaUrl": media("u1", "mb12doo0")}).status_code == 400
    x = client.post("/addons/b12/doodles", headers=riya, json={"mediaUrl": media("usr_riya", "mb12doo1"), "caption": "Windy"}).json()
    assert client.post("/addons/b12/doodles", headers=riya, json={"mediaUrl": media("usr_riya", "mb12doo2")}).status_code == 409  # one per day
    o = u(client, "u1")
    assert client.post(f"/addons/b12/doodles/{x['id']}/like", headers=riya).status_code == 400
    assert client.post(f"/addons/b12/doodles/{x['id']}/like", headers=o).json()["likes"] == 1
    assert client.get("/addons/b12/doodles", headers=o).json()["gallery"][0]["id"] == x["id"]
    assert client.delete(f"/addons/b12/doodles/{x['id']}", headers=o).status_code == 403
    assert client.get("/addons/b12/doodles?day=2999-01-01", headers=o).status_code == 400
    assert client.delete("/admin/addons/b12/doodle-words/bad-day", headers=admin).status_code == 422
    assert client.delete(f"/admin/addons/b12/doodle-words/{today()}", headers=admin).status_code == 200
    assert client.get("/addons/b12/doodles", headers=riya).json()["word"] != "Paper kite"
    assert client.delete(f"/admin/addons/b12/doodles/{x['id']}", headers=admin).status_code == 200
    db = SessionLocal(); assert db.get(B12Doodle, x["id"]) is None; db.close()
    off(client, admin, "dailyDoodle"); assert client.get("/addons/b12/doodles", headers=riya).status_code == 403

def test_creator_milestones(client, riya, admin):
    db = SessionLocal()
    try:
        have = db.query(M.Edge).filter(M.Edge.kind == "follow", M.Edge.target == "u1").count()
        for i in range(max(0, 100 - have)):
            db.add(M.User(id=f"b12f{i}", email=f"b12f{i}@test.local", handle=f"@b12fan{i}", name=f"Fan {i}", password_hash="x"))
        db.flush()
        db.add_all([M.Edge(user_id=f"b12f{i}", kind="follow", target="u1") for i in range(max(0, 100 - have))]); db.commit()
    finally: db.close()
    f = client.get("/addons/b12/milestones", headers=riya).json()  # riya follows u1 → detection runs for u1
    card = next(m for m in f["feed"] if m["user"]["id"] == "u1"); assert card["threshold"] == 100 and card["congrats"] == 0
    assert f["progress"]["next"] == 100
    o = u(client, "u1"); mine = client.get("/addons/b12/milestones", headers=o).json(); assert mine["mine"][0]["id"] == card["id"]
    assert client.post(f"/addons/b12/milestones/{card['id']}/congrats", headers=o, json={"note": "me!"}).status_code == 400
    assert client.post(f"/addons/b12/milestones/{card['id']}/congrats", headers=riya, json={"note": "x" * 141}).status_code == 422
    r = client.post(f"/addons/b12/milestones/{card['id']}/congrats", headers=riya, json={"note": "So deserved!"}).json()
    assert r["congrats"] == 1 and r["congratulated"] and r["notes"][0]["note"] == "So deserved!"
    assert client.post(f"/addons/b12/milestones/{card['id']}/congrats", headers=riya, json={"note": "Edited"}).json()["congrats"] == 1
    client.get("/addons/b12/milestones", headers=riya)
    db = SessionLocal(); assert db.query(B12Milestone).filter(B12Milestone.user_id == "u1").count() == 1; db.close()  # no duplicates
    assert client.post("/admin/addons/b12/milestones/scan", headers=riya).status_code == 403
    assert client.post("/admin/addons/b12/milestones/scan", headers=admin).json()["created"] == 0
    block("u2", "u1"); assert client.get(f"/addons/b12/milestones/{card['id']}", headers=u(client, "u2")).status_code == 404
    off(client, admin, "creatorMilestones"); assert client.get("/addons/b12/milestones", headers=riya).status_code == 403

def test_admin_overview_b12(client, admin, riya):
    r = client.get("/admin/addons/b12", headers=admin).json()
    assert r["module"] == "glow" and len(r["items"]) == 6 and all(i["on"] for i in r["items"]) and {"name", "flag", "on", "week"} <= set(r["items"][0])
    assert client.get("/admin/addons/b12", headers=riya).status_code == 403
    assert client.delete("/admin/addons/b12/nope/x", headers=admin).status_code == 404
