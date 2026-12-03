"""FSI-2: admin catalogue (categories, multilingual names, location, merge, settings) and separate Glow / Hush lists."""
from app import models as M
from app.db import SessionLocal


def test_catalog_seeded_and_localized(client, admin, riya):
    c = client.get("/interests/catalog").json()["items"]
    assert [x["name"] for x in c][:3] == ["Food", "Travel", "Comedy"] and all(x["default"] for x in c)
    assert client.post("/admin/interests", headers=riya, json={"names": {"en": "Cricket"}}).status_code == 403
    r = client.post("/admin/interests", headers=admin, json={"names": {"en": "Cricket", "ta": "கிரிக்கெட்"}, "parent": "sports", "icon": "cricket"})
    assert r.status_code == 200 and r.json()["id"] == "cricket"
    sports = next(x for x in client.get("/interests/catalog?lang=ta").json()["items"] if x["id"] == "sports")
    assert sports["children"] == [{"id": "cricket", "name": "கிரிக்கெட்", "icon": "cricket"}] and sports["name"] == "Sports"  # no Tamil name → English
    assert client.post("/admin/interests", headers=admin, json={"names": {"en": "Bad"}, "parent": "cricket"}).status_code == 400  # one level only
    assert client.post("/admin/interests", headers=admin, json={"names": {"xx": "Bad"}}).status_code == 400


def test_location_and_module_specific(client, admin, riya):
    client.post("/admin/interests", headers=admin, json={"names": {"en": "Kollywood"}, "states": ["tn"]})
    client.post("/admin/interests", headers=admin, json={"names": {"en": "Quiet reading"}, "module": "hush"})
    ids = lambda q: {x["id"] for x in client.get("/interests/catalog" + q).json()["items"]}  # noqa: E731
    assert "kollywood" in ids("?state=TN") and "kollywood" not in ids("?state=KA") and "kollywood" not in ids("")
    assert "quiet-reading" in ids("?module=hush") and "quiet-reading" not in ids("?module=glow")
    assert client.put("/me/interests", headers=riya, json={"module": "glow", "interests": ["quiet-reading"]}).status_code == 400


def test_glow_and_hush_lists_are_separate(client, riya):
    g = client.put("/me/interests", headers=riya, json={"interests": ["Food", {"id": "travel", "level": "secondary", "days": 7}]}).json()
    assert g["interests"] == ["Food", "Travel"] and g["items"][1]["level"] == "secondary" and g["items"][1]["until"]
    h = client.put("/me/interests", headers=riya, json={"module": "hush", "interests": ["Books"]}).json()
    assert h["interests"] == ["Books"]
    assert client.get("/me/interests?module=glow", headers=riya).json()["interests"] == ["Food", "Travel"]
    with SessionLocal() as db: assert db.get(M.User, "usr_riya").social["interests"] == ["Food", "Travel"]  # Glow mirrored for ranking/ads; Hush never
    assert client.delete("/me/interests?module=hush", headers=riya).json()["deleted"] == 1
    assert client.get("/me/interests?module=glow", headers=riya).json()["interests"] == ["Food", "Travel"]


def test_temporary_interest_expires(client, riya):
    client.put("/me/interests", headers=riya, json={"interests": [{"id": "music", "days": 1}]})
    with SessionLocal() as db:
        from app.interests import UserInterest
        db.get(UserInterest, ("usr_riya", "glow", "music")).until = 1; db.commit()
    assert client.get("/me/interests", headers=riya).json()["interests"] == []


def test_merge_moves_people_and_deactivate_hides(client, admin, riya):
    client.post("/admin/interests", headers=admin, json={"names": {"en": "Cinema"}})
    client.put("/me/interests", headers=riya, json={"interests": ["Cinema", "Movies"]})
    m = client.post("/admin/interests/cinema/merge", headers=admin, json={"into": "movies"}).json()
    assert m["mergedInto"] == "movies" and not m["active"]
    assert client.get("/me/interests", headers=riya).json()["interests"] == ["Movies"]
    lst = {x["id"]: x for x in client.get("/admin/interests", headers=admin).json()["items"]}
    assert lst["movies"]["users"] == 1 and "cinema" not in {x["id"] for x in client.get("/interests/catalog").json()["items"]}
    client.put("/admin/interests/movies", headers=admin, json={"names": {"en": "Movies"}, "active": False})
    assert client.get("/me/interests", headers=riya).json()["interests"] == []


def test_settings_and_older_picks_adopted(client, admin, riya):
    assert client.put("/admin/interests/settings", headers=admin, json={"maxPerUser": 2}).json()["maxPerUser"] == 2
    assert client.put("/me/interests", headers=riya, json={"interests": ["Food", "Art", "Tech"]}).status_code == 400
    assert client.put("/admin/interests/settings", headers=admin, json={"minOnboarding": 3}).status_code == 400
    with SessionLocal() as db:
        u = db.get(M.User, "u4"); u.social = {**(u.social or {}), "interests": ["Tech", "Gone"]}; db.commit()
    from tests.conftest import login
    assert client.get("/me/interests", headers=login(client, "u4@demo.vibeloop.app")).json()["interests"] == ["Tech"]
