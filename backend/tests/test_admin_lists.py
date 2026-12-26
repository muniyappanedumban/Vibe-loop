"""Lists that only staff can fill or read, whose server part had no page until 26 Dec (vibeloop4): the pictures a person added to a report, the messages of a match room,
the calm topics of the website, how much a pet eats, RAJI's cards with the hidden ones. Each needs its own right; a person never reaches them."""
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_match_vibes import _add, kit, on  # noqa: F401
from tests.test_media_unpublished import place  # noqa: F401
from tests.town_kit import MEM


def test_staff_open_only_the_pictures_the_reporter_added(client, riya, admin, place, monkeypatch):  # noqa: F811
    monkeypatch.setitem(BASE["features"], "proofKeeper", True)
    mine, outside = (place.upload(client, riya)["url"].split("/")[-1] for _ in range(2))
    rid = client.post("/reports", headers=riya, json={"target": "usr_admin", "reason": "Spam"}).json()["id"]
    assert client.get(f"/admin/reports/{rid}/shots", headers=admin).json() == {"media": [], "files": []}
    assert client.post(f"/reports/{rid}/shots", headers=riya, json={"media": [f"/media/{mine}"]}).status_code == 200
    files = client.get(f"/admin/reports/{rid}/shots", headers=admin).json()["files"]; assert len(files) == 1 and files[0].split(".")[0] == mine.split(".")[0]
    r = client.get(f"/admin/case-files/report/{rid}/{files[0]}", headers=admin); assert r.status_code in (200, 307), r.text
    assert client.get(f"/admin/case-files/report/{rid}/{outside}", headers=admin).status_code == 404      # the same person's other picture isn't part of the report
    assert client.get(f"/admin/reports/{rid}/shots", headers=riya).status_code == 403 and client.get(f"/admin/case-files/report/{rid}/{files[0]}", headers=riya).status_code in (403, 404)


def test_staff_read_a_match_room_and_take_a_line_out(client, kit, admin, on):  # noqa: F811
    ids, h = kit; mid = _add(client, admin, 30 * 60_000); path = f"/admin/match-vibes/{mid}/messages"
    assert client.get(path, headers=admin).json() == {"items": []}
    assert client.post(f"/matches/{mid}/messages", headers=h[MEM], json={"text": "Whistle podu!"}).status_code == 200
    (x,) = client.get(path, headers=admin).json()["items"]
    assert x["text"] == "Whistle podu!" and x["by"] == ids[MEM] and x["handle"] and x["keptOut"] is False and x["at"] > 0
    assert client.get(path, headers=h[MEM]).status_code == 403 and client.get("/admin/match-vibes/mt_nope/messages", headers=admin).status_code == 404
    assert client.post(f"/admin/match-vibes/{mid}/ban", headers=admin, json={"userId": x["by"]}).status_code == 200
    assert client.get(path, headers=admin).json()["items"][0]["keptOut"] is True
    assert client.delete(f"{path}/{x['id']}", headers=admin).status_code == 200 and client.get(path, headers=admin).json() == {"items": []}


def test_the_calm_topics_and_what_a_pet_eats_can_be_read_before_they_are_changed(client, riya, admin):
    was = client.get("/admin/site/calm", headers=admin).json(); assert was["topics"] and set(was["topics"]) <= set(was["choices"])
    two = was["choices"][:2]; assert client.put("/admin/site/calm", headers=admin, json=two).json() == {"topics": two} and client.get("/admin/site/calm", headers=admin).json()["topics"] == two
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "site.calm").count() == 1
    row = {"species": "dog", "fromKg": 5, "toKg": 10, "grams": 160, "meals": 2}
    assert client.get("/admin/pets/diet", headers=admin).json() == {"diet": []} and client.put("/admin/pets/diet", headers=admin, json={"rows": [row]}).status_code == 200
    assert client.get("/admin/pets/diet", headers=admin).json() == {"diet": [row]}
    assert all(client.get(p, headers=riya).status_code == 403 for p in ("/admin/site/calm", "/admin/pets/diet"))


def test_a_hidden_card_of_raji_keeps_its_words_and_can_come_back(client, admin):
    first = client.get("/admin/raji", headers=admin).json()["all"]; one = {**first[0], "name": "Our food app", "hidden": True}
    d = client.put("/admin/raji", headers=admin, json={"cards": {one["id"]: {k: one[k] for k in ("name", "line", "play", "appStore", "hidden")}}}).json()
    got = next(c for c in d["all"] if c["id"] == one["id"]); assert (got["name"], got["hidden"]) == ("Our food app", True) and len(d["all"]) == len(first)
    assert one["id"] not in {c["id"] for c in d["shown"]["cards"]}      # what people see leaves it out
