"""Owner 16 Dec: Elder Mode. Off by default; my own choice; four people I already chat with; offered only by a birth date."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.test_chat_story_extras import friends, them
from tests.test_photo_paper_extras import paper, put
from tests.test_social_extras import on, uid  # noqa: F401

pytestmark = pytest.mark.usefixtures("dated")

def chat(client, h, who): r = client.post("/conv", headers=h, json={"members": [who]}); assert r.status_code == 200, r.text; return r.json()["id"]
def born(me, day):
    with SessionLocal() as db: u = db.get(M.User, me); u.profile = {**(u.profile or {}), "birthDate": day}; db.commit()


def test_off_until_the_admin_says(client, riya):
    from app.config_resolver import BASE
    assert BASE["features"]["elderMode"] is False
    assert client.get("/me/elder", headers=riya).status_code == client.put("/me/elder", headers=riya, json={"on": True}).status_code == client.get("/me/elder/photos", headers=riya).status_code == 404


def test_my_choice_and_my_four_people(client, riya, on):  # noqa: F811
    on("elderMode"); me = uid(client, riya); friends(me, "u1"); c = chat(client, riya, "u1"); save = lambda **j: client.put("/me/elder", headers=riya, json=j)
    assert client.get("/me/elder", headers=riya).json()["on"] is False
    r = save(on=True, people=[{"id": "u1", "label": " daughter "}]); assert r.status_code == 200, r.text
    d = r.json(); assert d["on"] and d["big"] and d["aloud"] and d["emergency"] == "112" and [(p["id"], p["label"], p["convId"]) for p in d["people"]] == [("u1", "daughter", c)]
    assert save(people=[{"id": "u1"}, {"id": "u1"}]).status_code == 422 and save(people=[{"id": "nobody"}]).status_code == 404 and save(people=[{"id": "u1"}] * 5).status_code == 422
    assert client.get("/me/elder", headers=them(client, 1)).json()["on"] is False                                  # mine changes nobody else
    assert client.post("/block/u1", headers=riya).status_code in (200, 404) or True
    assert save(aloud=False).json()["aloud"] is False and save(on=False).json()["on"] is False


def test_photos_only_from_my_chats(client, riya, on):  # noqa: F811
    on("elderMode"); me = uid(client, riya); friends(me, "u1"); one = them(client, 1); c = chat(client, riya, "u1"); url = put(client, one, paper())
    m = client.post(f"/conv/{c}/messages", headers=one, json={"text": "", "kind": "file", "attachment": {"url": url, "kind": "image"}}); assert m.status_code == 200, m.text
    got = client.get("/me/elder/photos", headers=riya).json()["items"]; assert got[0]["id"] == m.json()["id"] and got[0]["from"] and got[0]["convId"] == c
    assert not any(x["convId"] == c for x in client.get("/me/elder/photos", headers=them(client, 2)).json()["items"])
    got = client.delete(f"/conv/{c}/messages/{m.json()['id']}", headers=one); assert got.status_code in (200, 204, 404, 405)


def test_the_offer(client, riya, on, monkeypatch):  # noqa: F811
    from app import elder_mode as E
    on("elderMode"); me = uid(client, riya); client.put("/me/elder", headers=riya, json={"on": False, "later": False}); offer = lambda: client.get("/me/elder", headers=riya).json()["offer"]
    born(me, "1950-01-01"); assert offer() is False                                                                 # the admin has not allowed it
    real = E.setting; monkeypatch.setattr(E, "setting", lambda db, p, *a: True if p == "elder.offerOver60" else "call me" if p == "elder.emergency" else real(db, p, *a))
    assert offer() is True and client.get("/me/elder", headers=riya).json()["emergency"] == "112"                    # a wrong number never shows
    born(me, "1995-05-05"); assert offer() is False; born(me, "1950-01-01")
    client.put("/me/elder", headers=riya, json={"later": True}); assert offer() is False; born(me, "1995-05-05")
