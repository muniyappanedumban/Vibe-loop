"""R164 avatar maker (tab vibeloop6): strict OFF, every part checked, the same spec gives the same picture, the file is the person's own."""
import pytest
from app import models as M
from app.avatar_maker import Spec, draw
from app.config_resolver import BASE
from app.db import SessionLocal


def test_off_by_default(client, riya):
    assert BASE["features"]["avatarMaker"] is False
    assert client.post("/me/avatar-maker", headers=riya, json={}).status_code == 404


def test_same_spec_same_png_and_a_real_png():
    a, b = draw(Spec(skin=3, hair="bun", eyes="wide", extra="bindi", bg=2)), draw(Spec(skin=3, hair="bun", eyes="wide", extra="bindi", bg=2))
    assert a == b and a[:8] == b"\x89PNG\r\n\x1a\n" and a != draw(Spec())


@pytest.mark.parametrize("bad", [{"skin": 99}, {"hairColour": -1}, {"bg": 6}, {"hair": "mohawk"}, {"words": "hi"}])
def test_unknown_parts_are_refused(client, riya, monkeypatch, bad):
    monkeypatch.setitem(BASE["features"], "avatarMaker", True)
    assert client.post("/me/avatar-maker", headers=riya, json=bad).status_code in (400, 422)


def test_on_it_makes_my_own_picture(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "avatarMaker", True)
    r = client.post("/me/avatar-maker", headers=riya, json={"skin": 1, "hair": "curly", "mouth": "grin"})
    assert r.status_code == 200, r.text
    mid = r.json()["url"].split("/")[-1].split(".")[0]
    with SessionLocal() as db: f = db.get(M.MediaFile, mid); assert f.owner_id == "usr_riya" and f.mime == "image/png" and f.kind == "image"
    assert client.get(r.json()["url"], headers=riya).status_code == 200


def test_preview_saves_nothing(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "avatarMaker", True)
    with SessionLocal() as db: n = db.query(M.MediaFile).count()
    r = client.post("/me/avatar-maker/preview", headers=riya, json={"hair": "long"})
    assert r.status_code == 200 and r.json()["image"].startswith("data:image/png;base64,")
    with SessionLocal() as db: assert db.query(M.MediaFile).count() == n


def test_unused_ones_are_tidied_and_the_file_is_private(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "avatarMaker", True)
    urls = [client.post("/me/avatar-maker", headers=riya, json={"bg": i % 6}).json()["url"] for i in range(6)]
    with SessionLocal() as db:
        mine = db.query(M.MediaFile).filter(M.MediaFile.owner_id == "usr_riya", M.MediaFile.name == "avatar.png").all()
        assert len(mine) == 3 and not any(f.public for f in mine) and urls[-1].split("/")[-1].split(".")[0] in {f.id for f in mine}


# ---------- 3D people (features.avatarPeople) ----------
from app.avatar_maker import MARK, PICTURES, PersonIn, draw_person   # noqa: E402
from app.user_app import AVATAR_PEOPLE   # noqa: E402


def _both(monkeypatch):
    from app import rights
    for k in ("avatarMaker", "avatarPeople"): monkeypatch.setitem(BASE["features"], k, True)
    monkeypatch.setattr(rights, "settings", lambda db: {"enforce": False})


def test_with_rights_records_only_approved_people_are_offered(client, riya, monkeypatch):
    from app import live_page, rights
    _both(monkeypatch); see = lambda: [p["id"] for p in client.get("/me/avatar-maker/people", headers=riya).json()["people"]]
    monkeypatch.setattr(rights, "usable_ids", lambda db, kind: {"turban", "bangs"} if kind == "avatar" else set())
    monkeypatch.setattr(rights, "TYPES", ("sound", "avatar")); assert len(see()) == 24                     # the reviewers' rule is switched off
    monkeypatch.setattr(rights, "settings", lambda db: {"enforce": True}); assert see() == ["turban", "bangs"]
    pic = lambda i: client.get(f"/avatar-people/{MARK}/{i}.webp"); assert pic("turban").status_code == 200 and pic("stole").status_code == 404 and client.get(f"/live-engine/{live_page.MARK}/p/stole.bin").status_code == 404 and client.get(f"/live-engine/{live_page.MARK}/p/turban.bin").status_code == 200      # not by address either
    assert client.post("/me/avatar-maker/person", headers=riya, json={"person": "stole"}).status_code == 400
    monkeypatch.setattr(rights, "TYPES", ("sound",)); assert len(see()) == 24                              # no records for people yet: nothing is held back



def test_people_are_off_and_need_the_maker(client, riya, monkeypatch):
    assert BASE["features"]["avatarPeople"] is False
    for on in ((), ("avatarMaker",), ("avatarPeople",)):
        with monkeypatch.context() as m:
            for k in on: m.setitem(BASE["features"], k, True)
            assert client.get("/me/avatar-maker/people", headers=riya).status_code == 404 and client.post("/me/avatar-maker/person", headers=riya, json={"person": "longHair"}).status_code == 404


def test_every_ready_person_is_small_square_and_see_through():
    import io
    from PIL import Image
    assert len(AVATAR_PEOPLE) == len(set(AVATAR_PEOPLE)) == 24 and set(PICTURES) == set(AVATAR_PEOPLE)
    for i, raw in PICTURES.items():
        im = Image.open(io.BytesIO(raw)); assert im.format == "WEBP" and im.size == (512, 512) and im.mode == "RGBA" and len(raw) < 40 * 1024, i
        assert im.getpixel((2, 2))[3] == 0 and im.getpixel((256, 250))[3] == 255, i
    assert len({hash(v) for v in PICTURES.values()}) == 24


def test_a_person_becomes_my_own_picture_on_the_chosen_colour(client, riya, monkeypatch):
    import io
    from PIL import Image
    _both(monkeypatch); got = client.get("/me/avatar-maker/people", headers=riya).json()["people"]; assert [p["id"] for p in got] == AVATAR_PEOPLE
    pic = client.get(got[3]["image"]); assert pic.status_code == 200 and pic.content == PICTURES[got[3]["id"]] and "max-age=86400" in pic.headers["cache-control"]
    assert client.get(f"/avatar-people/{MARK}/nobody.webp").status_code == 404 and client.get("/avatar-people/old/longHair.webp").status_code == 404
    r = client.post("/me/avatar-maker/person", headers=riya, json={"person": "turban", "bg": 1}); assert r.status_code == 200, r.text
    im = Image.open(io.BytesIO(client.get(r.json()["url"], headers=riya).content)); assert im.mode == "RGB" and im.size == (512, 512) and im.getpixel((2, 2)) == (0x0E, 0x7C, 0x86)
    with SessionLocal() as db: f = db.get(M.MediaFile, r.json()["url"].split("/")[-1].split(".")[0]); assert f.owner_id == "usr_riya" and not f.public
    assert draw_person(PersonIn(person="bangs", bg=2)) == draw_person(PersonIn(person="bangs", bg=2))


@pytest.mark.parametrize("bad", [{"person": "../secret"}, {"person": "nobody"}, {"person": "bangs", "bg": 6}, {"person": "bangs", "bg": -1}, {"person": "bangs", "words": "hi"}, {}])
def test_unknown_people_are_refused(client, riya, monkeypatch, bad):
    _both(monkeypatch); assert client.post("/me/avatar-maker/person", headers=riya, json=bad).status_code in (400, 422)


def test_the_admin_chooses_who_is_offered_and_who_stands_first(client, riya, monkeypatch):
    from app import user_app
    _both(monkeypatch); real = user_app.setting; mine = {"defaults.avatar.people": ["bangs", "turban", "stole"], "defaults.avatar.peopleFirst": "stole"}
    monkeypatch.setattr(user_app, "setting", lambda db, path, u=None: mine[path] if path in mine else real(db, path, u))
    assert [p["id"] for p in client.get("/me/avatar-maker/people", headers=riya).json()["people"]] == ["stole", "turban", "bangs"]
    assert client.post("/me/avatar-maker/person", headers=riya, json={"person": "longHair"}).status_code == 400 and client.post("/me/avatar-maker/person", headers=riya, json={"person": "turban"}).status_code == 200


def test_the_admin_chooses_which_movements_are_offered(client, riya, monkeypatch):
    from app import user_app
    ask = lambda: client.get("/me/avatar-maker/moves", headers=riya); assert BASE["features"]["avatarMove"] is False
    _both(monkeypatch); assert ask().status_code == 404; monkeypatch.setitem(BASE["features"], "avatarMove", True); got = ask().json(); assert got["moves"] == user_app.AVATAR_MOVES and len(got["people"]) == 24
    real = user_app.setting; monkeypatch.setattr(user_app, "setting", lambda db, path, u=None: ["Walk", "Nod", "Fly"] if path == "defaults.avatar.moves" else real(db, path, u)); assert ask().json()["moves"] == ["Nod", "Walk"]
    monkeypatch.setitem(BASE["features"], "avatarPeople", False); assert ask().status_code == 404



def test_two_people_the_own_avatar_and_the_voice_are_the_admins_choice(client, riya, monkeypatch):
    from app import user_app
    from tests.test_friend_engines import born
    _both(monkeypatch); monkeypatch.setitem(BASE["features"], "avatarMove", True); real = user_app.setting; mine = {}; ask = lambda: client.get("/me/avatar-maker/moves", headers=riya).json()
    monkeypatch.setattr(user_app, "setting", lambda db, path, u=None: mine[path] if path in mine else real(db, path, u)); born("usr_riya", 1995)
    got = ask(); assert got["two"] == user_app.AVATAR_DUO and got["own"] is False and got["sound"] is True, "the own avatar has a switch of its own"
    for k in ("avatarMoods", "myAvatar"): monkeypatch.setitem(BASE["features"], k, True)
    assert ask()["own"] is True; born("usr_riya", 2012); assert ask()["own"] is False, "grown-ups only"; born("usr_riya", 1995)
    mine.update({"defaults.avatar.moveTwo": ["Clap together", "Hug"], "defaults.avatar.moveOwn": False, "defaults.avatar.moveSound": False}); got = ask(); assert (got["two"], got["own"], got["sound"]) == (["Clap together"], False, False)
    mine["defaults.avatar.people"] = ["bangs"]; assert ask()["two"] == [], "two need two"
    monkeypatch.setitem(BASE["features"], "avatarMaker", False); assert client.get("/me/avatar-maker/moves", headers=riya).status_code == 404

def test_the_place_of_a_festival_is_offered_on_its_own_day_only(client, riya, monkeypatch):
    from app import festival_looks as F
    from app.avatar_maker import place_of
    from app.live27.move import OPTIONS
    by = F.book()["by"]; at = lambda i, **m: place_of({"id": i, "main": True, "scene": "", "art": "", **m})
    assert [at(i) for i in ("diwali", "onam", "eid-al-fitr", "christmas", "losar", "guru-nanak-jayanti")] == ["Lamps", "Flowers", "Lanterns", "Lanterns", "Snow", "Lamps"]
    assert at("diwali", main=False) is None and place_of(None) is None and not [i for i, x in by.items() if (x.get("calm") or x["scene"] in ("calm", "page:quiet", "none")) and at(i)], "no place on a quiet day, none on the days around"
    places = next(o for o in OPTIONS if o[1] == "movePlace")[7]["options"]; assert {p for i in by if (p := at(i))} == {"Lamps", "Flowers", "Lanterns", "Snow"} <= set(places)
    ask = lambda: client.get("/me/avatar-maker/moves", headers=riya).json()["place"]; _both(monkeypatch); monkeypatch.setitem(BASE["features"], "avatarMove", True); assert ask() is None, "the festival looks are off"
    monkeypatch.setattr(F, "current", lambda db, u: {"id": "onam", "name": "Onam", "main": True, "scene": "page:pookalam"}); assert ask() == {"name": "Flowers", "festival": "Onam"}


def test_every_offered_person_has_a_whole_dressed_body():
    import gzip, json, pathlib, struct
    d = pathlib.Path(__file__).parents[1] / "app/assets/live/p"; assert {f.stem for f in d.glob("*.bin")} == set(AVATAR_PEOPLE)
    for f in d.glob("*.bin"):
        raw = f.read_bytes(); b = gzip.decompress(raw); assert len(raw) < 340_000 and b[:4] == b"LVB1", f.stem
        i = json.loads(b[8:8 + struct.unpack("<I", b[4:8])[0]]); kinds = " ".join(p["n"] for p in i["parts"]); assert i["id"] == f.stem and "legs" in kinds and "shoe" in kinds and any(k in kinds for k in ("tee", "kurta", "shirt", "hoodie")), f.stem


def test_every_picture_has_its_source_and_licence():
    import json, pathlib
    app = pathlib.Path(__file__).parents[1] / "app/assets"
    for d in ("people", "live/a", "live/p"):
        rows = {r["id"]: r for r in json.loads((app / d / "assets.json").read_text())["assets"]}; assert (app / d / "CREDITS.md").exists()
        for r in rows.values(): assert set(r) == {"id", "source", "licence", "commercial", "credit", "version", "retired"} and r["source"] and r["licence"] and r["commercial"] is True and isinstance(r["retired"], bool), r
        here = {f.stem for f in (app / d).glob("*.bin" if d == "live/p" else "*.webp")}; here = here if d != "live/a" else {x for x in here if x[:2] in ("p_", "n_", "d_", "l_")}
        assert here and here <= set(rows), here - set(rows); assert not any(rows[i]["retired"] for i in here)
