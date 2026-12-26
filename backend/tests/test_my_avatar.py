"""My own avatar (myAvatar, OFF): only a recipe is kept, only for its person, only with their agreement; gone with one tap, with the agreement and with the account. No photo and no real face is used here."""
import json, pathlib, re
import pytest
from app import avatar_keys as K, models as M, my_avatar as A
from app.db import SessionLocal
from app.rji_chat import take_me
from tests.test_friend_engines import born
from tests.test_v5 import set_features

ME, HERE = "usr_riya", pathlib.Path(__file__).resolve().parents[1]
RECIPE = {"shape": {"wide": 2, "noseL": -3}, "skin": "#C98A5E", "hair": "Curls", "hairColour": "#17120F", "lips": "#A8505A", "eyes": "#4A2F1D", "beard": "None", "glasses": "Round", "brows": 1, "extra": "None", "style": "Soft"}
GOOD = {"word": "good", "light": "good", "angle": "good", "photos": 3}
PHOTO = {"recipe": RECIPE, "made": "photo", "own": True, "quality": GOOD}


@pytest.fixture
def on(client, admin): set_features(client, admin, avatarMoods=True, myAvatar=True); born(ME, 1995)


def row(uid=ME):
    with SessionLocal() as db: r = db.get(M.KV, (K.NS, uid)); return r and r.value


def agree(c, h, yes=True, version=None): return c.post("/me/consents", headers=h, json={"document": "face", "version": version or c.get("/legal/versions").json()["face"], "accepted": yes})


def values(c, admin, **v):
    base = c.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}; d = dict(base.get("defaults") or {}); d["avatar"] = {**(d.get("avatar") or {}), **v}
    r = c.put("/admin/config/base", headers=admin, json={**base, "defaults": d}); assert r.status_code == 200, r.text


def test_off_and_grown_ups_only(client, admin, riya):
    born(ME, 1995); assert client.get("/me/avatar", headers=riya).status_code == 404 and client.put("/me/avatar", headers=riya, json=PHOTO).status_code == 404 and agree(client, riya).status_code == 404
    assert "face" not in client.get("/me/consents", headers=riya).json()["documents"]
    set_features(client, admin, myAvatar=True); assert client.get("/me/avatar", headers=riya).status_code == 404, "it needs the drawn avatar too"
    set_features(client, admin, avatarMoods=True, myAvatar=True); born(ME, 2012)
    for r in (client.get("/me/avatar", headers=riya), client.put("/me/avatar", headers=riya, json={"recipe": RECIPE})): assert r.status_code == 403
    assert agree(client, riya).status_code == 404 and row() is None


def test_made_from_photos_needs_agreement_and_own_face(client, riya, on):
    got = client.get("/me/avatar", headers=riya).json(); assert got["mine"] is None and got["agreed"] is False and got["photos"] == 5 and got["levels"] == ["light", "standard"]
    assert client.put("/me/avatar", headers=riya, json=PHOTO).status_code == 403
    docs = agree(client, riya).json()["documents"]; assert docs["face"]["accepted"] and docs["face"]["acceptedVersion"] == docs["face"]["current"] and docs["face"]["at"]
    assert client.put("/me/avatar", headers=riya, json={**PHOTO, "own": False}).status_code == 400 and client.put("/me/avatar", headers=riya, json={**PHOTO, "quality": None}).status_code == 400
    r = client.put("/me/avatar", headers=riya, json=PHOTO); assert r.status_code == 200, r.text
    v = row(); assert v["made"] == "photo" and v["recipe"]["shape"]["wide"] == 2 and v["recipe"]["skin"] == "#C88860" and v["quality"]["photos"] == 3 and set(v) == {"recipe", "wear", "level", "made", "quality", "at", "used"}
    client.put("/me/avatar", headers=riya, json={"recipe": {**RECIPE, "hair": "Turban"}, "made": "hand"}); v = row(); assert v["made"] == "photo" and v["recipe"]["hair"] == "Turban" and v["quality"]["photos"] == 3, "it keeps saying that it came from photos"


@pytest.mark.parametrize("bad", [{"photo": "data:image/png;base64,AAAA"}, {"landmarks": [[0.1, 0.2]]}, {"recipe": {**RECIPE, "points": [1, 2]}}, {"recipe": {**RECIPE, "shape": {"wide": 2.34}}}, {"recipe": {**RECIPE, "shape": {"wide": 9}}}, {"recipe": {**RECIPE, "shape": {"wide": True}}},
                                 {"recipe": {**RECIPE, "shape": {"p1": 1}}}, {"recipe": {**RECIPE, "skin": "red"}}, {"recipe": {**RECIPE, "hair": "Wig"}}, {"level": 3}, {"level": 4}, {"quality": {**GOOD, "photos": 6}}, {"quality": {**GOOD, "word": "exact"}}])
def test_only_a_recipe_comes_in(client, riya, on, bad):
    agree(client, riya); assert client.put("/me/avatar", headers=riya, json={**PHOTO, **bad}).status_code == 422 and row() is None


def test_what_the_admin_offers(client, admin, riya, on):
    agree(client, riya); values(client, admin, photos=2, styles=["Clay"], levels=["light"], wear=False); got = client.get("/me/avatar", headers=riya).json()
    assert got["photos"] == 2 and got["styles"] == ["Clay"] and got["levels"] == ["light"] and got["clothes"] and not any(x["festival"] for x in got["clothes"] + got["grounds"])
    put = lambda **m: client.put("/me/avatar", headers=riya, json={"recipe": {**RECIPE, "style": "Clay"}, **m}).status_code
    assert put(recipe=RECIPE) == 400 and put(level=2) == 400 and put(wear={"clothes": "silkRed"}) == 400 and put(wear={"clothes": "nothing"}) == 400 and put(made="photo", own=True, quality=GOOD) == 400
    assert put(wear={"clothes": "tee", "ground": "day"}) == 200
    layers = client.get("/admin/config/layers", headers=admin).json()["layers"]["base"]; layers["defaults"]["avatar"]["levels"] = ["studio"]
    assert client.put("/admin/config/base", headers=admin, json=layers).status_code >= 400, "a finer head needs a graphics server: it can't be switched on"


def test_nobody_else_and_gone_at_once(client, admin, riya, on):
    agree(client, riya); client.put("/me/avatar", headers=riya, json=PHOTO)
    got = client.get("/me/avatar/export", headers=riya); assert got.json()["recipe"]["hair"] == "Curls" and "attachment" in got.headers["content-disposition"] and "no-store" in got.headers["cache-control"]
    a = client.get("/admin/my-avatar", headers=admin).json(); assert a == {"total": 1, "fromPhotos": 1, "byHand": 0, "files": False} and client.get("/admin/my-avatar", headers=riya).status_code == 403
    assert client.get("/me/avatar", headers=admin).json().get("mine") is None and client.get("/me/avatar").status_code == 401
    set_features(client, admin, myAvatar=False); assert client.get("/me/avatar/export", headers=riya).status_code == 200
    assert client.delete("/me/avatar", headers=riya).json() == {"deleted": True} and row() is None and client.delete("/me/avatar", headers=riya).json() == {"deleted": False}


def test_taking_the_agreement_back(client, admin, riya, on):
    agree(client, riya); client.put("/me/avatar", headers=riya, json=PHOTO); set_features(client, admin, myAvatar=False)
    assert client.get("/me/consents", headers=riya).json()["documents"]["face"]["accepted"], "still listed while it is given, or it could not be taken back"
    assert agree(client, riya, False, "older").status_code == 200 and row() is None
    set_features(client, admin, myAvatar=True); client.put("/me/avatar", headers=riya, json={"recipe": RECIPE}); agree(client, riya); agree(client, riya, False); assert row()["made"] == "hand", "nothing of it came from a photo"


def test_kept_only_while_used(client, riya, on):
    agree(client, riya); client.put("/me/avatar", headers=riya, json=PHOTO)
    def back(days):
        with SessionLocal() as db: r = db.get(M.KV, (K.NS, ME)); r.value = {**r.value, "used": M.now_ms() - days * A.DAY}; db.commit(); return A.tidy(db)
    assert back(364) == 0 and row(); client.post("/me/avatar/used", headers=riya); assert M.now_ms() - row()["used"] < 60_000
    assert back(366) == 1 and row() is None and client.post("/me/avatar/used", headers=riya).status_code == 404


def test_in_the_export_and_gone_with_the_account(client, riya, on):
    from app.erase_extra import BY_PERSON
    from app.routes_trust import build_export
    client.put("/me/avatar", headers=riya, json={"recipe": RECIPE}); assert K.NS in BY_PERSON
    with SessionLocal() as db: assert build_export(db, db.get(M.User, ME), None, by="riya")["records"][K.NS][0]["recipe"]["hair"] == "Curls"


def test_raji_opens_it():
    yes = lambda k: k == K.KEY
    for w in ("make my avatar", "open my avatar", "create an avatar from my photo", "Make me a 3D avatar.", "open avatar"): assert (take_me(w, yes) or {}).get("route") == "MyAvatar", w
    assert take_me("make my avatar", lambda k: False) is None and take_me("make my dinner", yes) is None


def test_clothes_and_backgrounds():
    d = A.WEAR; ids = [x["id"] for x in d["clothes"] + d["grounds"]]; assert len(ids) == len(set(ids)) and all(isinstance(x["festival"], list) and 3 < len(x["name"]) < 40 for x in d["clothes"] + d["grounds"])
    for c in d["clothes"]: assert set(c) <= {"id", "name", "festival", "main", "trim", "neck", "drape"} and c["neck"] in ("round", "vee", "collar", "open") and all(re.match(A.HEX, c[k]) for k in ("main", "trim", "drape") if k in c)
    for g in d["grounds"]: assert g["parts"] and all(set(p) <= {"d", "f", "s", "w", "o"} and re.fullmatch(r"[MmLlHhVvCcQqAaZz0-9 .e-]+", p["d"]) for p in g["parts"])
    assert not re.search(r"\b(om|cross|crescent|swastik|trishul|khanda|god|temple|mosque|church|tilak|bindi)\b", json.dumps(d["clothes"] + d["grounds"]), re.I)


def test_said_plainly():
    line = json.loads((HERE / "app/data/switch_lines.json").read_text())[K.KEY]; assert 3 <= len(line["name"]) <= 40 and 10 <= len(line["line"]) <= 140 and not re.search(r"\b(ai|engine|model|exact)\b", line["name"] + " " + line["line"], re.I)
    page = (HERE / "app/assets/eye/face.mjs").read_text() + (HERE / "app/assets/eye/face_fit.mjs").read_text(); assert not re.search(r"fetch\(|XMLHttpRequest|sendBeacon|localStorage|indexedDB|getUserMedia", page), "the page sends and keeps nothing"


def test_the_page(client):
    r = client.get("/eye?do=face"); csp = r.headers["content-security-policy"]; assert r.status_code == 200 and "face_fit" not in r.headers and "camera=()" in r.headers["permissions-policy"]; assert "form-action 'none'" in csp and "default-src 'none'" in csp


def test_a_post_with_it_is_marked(client, riya):
    from app.ai_label import made_by_raji
    with SessionLocal() as db:
        for i, n in (("mavone", "my-avatar.png"), ("mavtwo", "my-avatar-1766.jpg"), ("mavthree", "holiday.png")): db.add(M.MediaFile(id=i, owner_id=ME, mime="image/png", size=1, kind="image", name=n))
        db.flush(); assert [made_by_raji(db, M.Post(media_url=f"/media/{i}.png", media=[])) for i in ("mavone", "mavtwo", "mavthree")] == [True, True, False]; db.rollback()
