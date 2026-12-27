"""My own avatar (myAvatar, OFF): only a recipe is kept, only for its person, only with their agreement; gone with one tap, with the agreement and with the account. No photo and no real face is used here."""
import json, pathlib, re, threading
import pytest
from app import avatar_keys as K, models as M, my_avatar as A
from app.db import SessionLocal
from app.rji_chat import take_me
from tests.test_friend_engines import born
from tests.test_v5 import set_features
from tests.turns import blocked

ME, HERE = "usr_riya", pathlib.Path(__file__).resolve().parents[1]
RECIPE = {"shape": {"wide": 2, "noseL": -3}, "skin": "#C98A5E", "hair": "Curls", "hairColour": "#17120F", "lips": "#A8505A", "eyes": "#4A2F1D", "beard": "None", "glasses": "Round", "brows": 1, "extra": "None", "style": "Soft"}
GOOD = {"word": "good", "light": "good", "angle": "good", "photos": 3}
PHOTO = {"recipe": RECIPE, "made": "photo", "own": True, "quality": GOOD}


@pytest.fixture
def on(client, admin): set_features(client, admin, avatarMoods=True, myAvatar=True); born(ME, 1995)


def row(uid=ME):
    with SessionLocal() as db: r = db.get(M.KV, (K.NS, uid)); return r and r.value


def agree(c, h, yes=True, version=None): return c.post("/me/consents", headers=h, json={"document": "face", "version": version or c.get("/legal/versions").json()["face"], "accepted": yes})


def put(c, h, body, **m):
    """Keeps it as the page does: with the row it began from."""
    return c.put("/me/avatar", headers=h, json={"was": (row() or {}).get("at"), **body, **m})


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
    assert put(client, riya, {"recipe": {**RECIPE, "hair": "Turban"}, "made": "hand"}).status_code == 200; v = row(); assert v["made"] == "photo" and v["recipe"]["hair"] == "Turban" and v["quality"]["photos"] == 3, "it keeps saying that it came from photos"


@pytest.mark.parametrize("bad", [{"photo": "data:image/png;base64,AAAA"}, {"landmarks": [[0.1, 0.2]]}, {"recipe": {**RECIPE, "points": [1, 2]}}, {"recipe": {**RECIPE, "shape": {"wide": 2.34}}}, {"recipe": {**RECIPE, "shape": {"wide": 9}}}, {"recipe": {**RECIPE, "shape": {"wide": True}}},
                                 {"recipe": {**RECIPE, "shape": {"p1": 1}}}, {"recipe": {**RECIPE, "skin": "red"}}, {"recipe": {**RECIPE, "hair": "Wig"}}, {"level": 3}, {"level": 4}, {"quality": {**GOOD, "photos": 6}}, {"quality": {**GOOD, "word": "exact"}}])
def test_only_a_recipe_comes_in(client, riya, on, bad):
    agree(client, riya); assert client.put("/me/avatar", headers=riya, json={**PHOTO, **bad}).status_code == 422 and row() is None


def test_old_names_of_clothes_still_open(client, admin, riya, on):
    from app import my_avatar as A, avatar_use as U
    ids = {x["id"] for k in ("clothes", "grounds") for x in A.WEAR[k]}; assert set(A.WAS.values()) <= ids and not set(A.WAS) & ids
    r = put(client, riya, {"recipe": RECIPE, "wear": {"clothes": "saffronWhiteGreen", "ground": "threecolours"}}); assert r.status_code == 200, r.text; assert row()["wear"] == {"clothes": "blueGold", "ground": "goldnight"}
    with SessionLocal() as db: k = db.get(M.KV, (K.NS, ME)); k.value = {**k.value, "wear": {"clothes": "saffronWhiteGreen", "ground": "threecolours"}}; db.commit()      # as it was saved before
    assert client.get("/me/avatar", headers=riya).json()["mine"]["wear"] == {"clothes": "blueGold", "ground": "goldnight"}
    with SessionLocal() as db: db.merge(M.KV(ns=U.K.NS, key="x-old", value={"yes": 1, "sets": {"saffronWhiteGreen": {"plain": "p"}, "": {"plain": "q"}}})); db.flush(); assert U.kept(db, "x-old") == {"yes": 1, "sets": {"": {"plain": "q"}, "blueGold": {"plain": "p"}}}; db.rollback()


def test_what_the_admin_offers(client, admin, riya, on):
    agree(client, riya); values(client, admin, photos=2, styles=["Clay"], levels=["light"], wear=False); got = client.get("/me/avatar", headers=riya).json()
    assert got["photos"] == 2 and got["styles"] == ["Clay"] and got["levels"] == ["light"] and got["clothes"] and not any(x["festival"] for x in got["clothes"] + got["grounds"])
    keep = lambda **m: put(client, riya, {"recipe": {**RECIPE, "style": "Clay"}, **m}).status_code
    assert keep(recipe=RECIPE) == 400 and keep(level=2) == 400 and keep(wear={"clothes": "silkRed"}) == 400 and keep(wear={"clothes": "nothing"}) == 400 and keep(made="photo", own=True, quality=GOOD) == 400
    assert keep(wear={"clothes": "tee", "ground": "day"}) == 200
    layers = client.get("/admin/config/layers", headers=admin).json()["layers"]["base"]; layers["defaults"]["avatar"]["levels"] = ["studio"]
    assert client.put("/admin/config/base", headers=admin, json=layers).status_code >= 400, "a finer head needs a graphics server: it can't be switched on"


def test_the_split_is_shown_only_when_no_number_is_about_one_or_two(client, admin):
    from app.avatar_keys import NS
    def with_(good, fair, weak):
        with SessionLocal() as db:
            db.query(M.KV).filter(M.KV.ns == NS).delete(); db.add_all([M.KV(ns=NS, key=f"u{w}{i}", value={"made": "photo", "quality": {"word": w}}) for w, n in (("good", good), ("fair", fair), ("weak", weak)) for i in range(n)]); db.commit()
        return client.get("/admin/my-avatar", headers=admin).json()["words"]
    assert with_(9, 0, 0) is None and with_(9, 3, 1) is None and with_(9, 2, 0) is None and with_(9, 3, 0) == {"good": 9, "fair": 3, "weak": 0}


def test_nobody_else_and_gone_at_once(client, admin, riya, on):
    agree(client, riya); client.put("/me/avatar", headers=riya, json=PHOTO)
    got = client.get("/me/avatar/export", headers=riya); assert got.json()["recipe"]["hair"] == "Curls" and "attachment" in got.headers["content-disposition"] and "no-store" in got.headers["cache-control"]
    a = client.get("/admin/my-avatar", headers=admin).json(); assert a == {"total": 1, "fromPhotos": 1, "byHand": 0, "words": None, "files": False} and client.get("/admin/my-avatar", headers=riya).status_code == 403
    assert client.get("/me/avatar", headers=admin).json().get("mine") is None and client.get("/me/avatar").status_code == 401
    set_features(client, admin, myAvatar=False); assert client.get("/me/avatar/export", headers=riya).status_code == 200
    assert client.delete("/me/avatar", headers=riya).json() == {"deleted": True} and row() is None and client.delete("/me/avatar", headers=riya).json() == {"deleted": False}


def test_taking_the_agreement_back(client, admin, riya, on):
    agree(client, riya); client.put("/me/avatar", headers=riya, json=PHOTO); set_features(client, admin, myAvatar=False)
    assert client.get("/me/consents", headers=riya).json()["documents"]["face"]["accepted"], "still listed while it is given, or it could not be taken back"
    assert agree(client, riya, False, "older").status_code == 200 and row() is None
    set_features(client, admin, myAvatar=True); client.put("/me/avatar", headers=riya, json={"recipe": RECIPE}); agree(client, riya); agree(client, riya, False); assert row()["made"] == "hand", "nothing of it came from a photo"


def test_an_edit_never_brings_back_what_is_gone(client, admin, riya, on):
    """1: the avatar came from photos, the yes was taken back (or it was deleted) somewhere else, and an open page still wants to keep its edit."""
    agree(client, riya); old = client.put("/me/avatar", headers=riya, json=PHOTO).json()["mine"]["at"]; edit = {"recipe": {**RECIPE, "hair": "Bob"}, "was": old}
    agree(client, riya, False); assert row() is None
    for made in ("hand", "photo"): assert client.put("/me/avatar", headers=riya, json={**edit, "made": made}).status_code == 409 and row() is None
    agree(client, riya); put(client, riya, PHOTO); assert client.delete("/me/avatar", headers=riya).json()["deleted"] and client.put("/me/avatar", headers=riya, json=edit).status_code == 409 and row() is None
    # made again, then an edit that calls it made by hand: it stays from photos, needs the yes, and goes with it
    put(client, riya, PHOTO); first = row(); assert put(client, riya, {**edit, "was": first["at"], "made": "hand"}).status_code == 200; v = row(); assert v["made"] == "photo" and v["at"] > first["at"] and v["quality"] == first["quality"]
    assert client.put("/me/avatar", headers=riya, json={**edit, "was": first["at"]}).status_code == 409, "an older page"
    assert client.put("/me/avatar", headers=riya, json={**edit, "was": None}).status_code == 409, "a page that knows of none"
    agree(client, riya, False); assert row() is None
    assert client.put("/me/avatar", headers=riya, json={"recipe": RECIPE, "made": "photo", "was": None}).status_code == 403
    agree(client, riya); assert client.put("/me/avatar", headers=riya, json={"recipe": RECIPE, "made": "photo", "was": None}).status_code == 400, "from photos, but no report and no word that it is their own face"


@pytest.mark.parametrize("how", ["taken back", "deleted", "used"])
def test_what_is_deleted_stays_deleted_in_a_race(client, riya, on, how):
    """6: while the avatar is being deleted, a request that keeps or uses it is already under way. It waits, and then finds nothing."""
    agree(client, riya); put(client, riya, PHOTO); at = row()["at"]; got = []
    late = lambda: got.append(client.post("/me/avatar/used", headers=riya) if how == "used" else client.put("/me/avatar", headers=riya, json={**PHOTO, "was": at}))
    with SessionLocal() as db:
        A.avatar_turn(db, ME); t = threading.Thread(target=late); t.start(); assert blocked(t) and not got, "it waits"
        if how == "taken back":
            from app.consents import ConsentRecord, versions
            db.add(ConsentRecord(user_id=ME, document="face", version=versions(db)["face"], accepted=False)); A.withdrawn(db, ME)
        else: db.delete(db.get(M.KV, (K.NS, ME)))
        db.commit()
    t.join(20); assert got and got[0].status_code == (404 if how == "used" else 409) and row() is None


def test_the_yes_can_always_be_taken_back(client, admin, riya, on):
    """8: also when the text has a newer version, and also when the switch is off."""
    agree(client, riya); put(client, riya, PHOTO); g = client.get("/me/avatar", headers=riya).json(); assert g["agreed"] and g["gave"]
    with SessionLocal() as db: r = db.get(M.KV, ("legal", "versions")); was = r and r.value
    try:
        with SessionLocal() as db: A.kv_put(db, "legal", "versions", {**(was or {}), "face": "2099-01-01"}); db.commit()
        g = client.get("/me/avatar", headers=riya).json(); d = client.get("/me/consents", headers=riya).json()["documents"]["face"]; assert not g["agreed"] and g["gave"] and not d["accepted"] and d["acceptedVersion"]
        assert put(client, riya, {"recipe": RECIPE}).status_code == 403 and row(), "a new text needs a new yes; what is there stays until then"
        set_features(client, admin, myAvatar=False); d = client.get("/me/consents", headers=riya).json()["documents"]["face"]; assert d["acceptedVersion"], "still listed"
        assert agree(client, riya, False, d["current"]).status_code == 200 and row() is None and "face" not in client.get("/me/consents", headers=riya).json()["documents"]
    finally:
        with SessionLocal() as db:
            if was is None: db.delete(db.get(M.KV, ("legal", "versions")))
            else: A.kv_put(db, "legal", "versions", was)
            db.commit()


def test_kept_only_while_used(client, riya, on):
    agree(client, riya); client.put("/me/avatar", headers=riya, json=PHOTO)
    def back(days):
        with SessionLocal() as db: r = db.get(M.KV, (K.NS, ME)); r.value = {**r.value, "used": M.now_ms() - days * A.DAY}; db.commit(); return A.tidy(db)
    assert back(364) == 0 and row(); client.post("/me/avatar/used", headers=riya); assert M.now_ms() - row()["used"] < 60_000
    assert back(366) == 1 and row() is None and client.post("/me/avatar/used", headers=riya).status_code == 404


def test_none_is_missed_when_there_are_many(client, on):
    """7: the clearing goes on through all of them; one that is not old enough does not hold it up, and one used just now stays."""
    now = M.now_ms(); ids = [f"zz_av{i:02d}" for i in range(12)]
    with SessionLocal() as db:
        for i, k in enumerate(ids): db.add(M.KV(ns=K.NS, key=k, value={"used": now - (100 if i < 8 else 400) * A.DAY}))
        db.commit(); assert A.tidy(db, 3) == 4; left = {k for k in ids if db.get(M.KV, (K.NS, k))}; assert left == set(ids[:8])
        for k in left: db.delete(db.get(M.KV, (K.NS, k)))
        db.commit()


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
    page = (HERE / "app/assets/eye/face.mjs").read_text() + (HERE / "app/assets/eye/face_fit.mjs").read_text() + (HERE / "app/assets/eye/head_fit.mjs").read_text(); assert not re.search(r"fetch\(|XMLHttpRequest|sendBeacon|localStorage|indexedDB|getUserMedia", page), "the page sends and keeps nothing"


def test_the_page(client):
    r = client.get("/eye?do=face"); csp = r.headers["content-security-policy"]; assert r.status_code == 200 and "face_fit" not in r.headers and "camera=()" in r.headers["permissions-policy"]; assert "form-action 'none'" in csp and "default-src 'none'" in csp


def test_a_post_with_it_is_marked(client, admin, riya, on):
    """12: by its file. A photo that happens to have the name is not, a file of somebody else can't be."""
    from app.ai_label import made_by_raji
    with SessionLocal() as db:
        for i, n, o in (("mavone", "x.png", ME), ("mavtwo", "my-avatar.png", ME), ("mavthree", "x.png", "usr_admin")): db.add(M.MediaFile(id=i, owner_id=o, mime="image/png", size=1, kind="image", name=n))
        db.commit()
    try:
        send = lambda u, h=riya: client.post("/me/avatar/picture", headers=h, json={"url": u}).status_code
        assert send("/media/mavone.png") == 200 and send("/media/mavthree.png") == 404 and send("/media/none.png") == 404 and send("https://a.example/media/mavone.png") == 422
        with SessionLocal() as db: assert [made_by_raji(db, M.Post(media_url=f"/media/{i}.png", media=[])) for i in ("mavone", "mavtwo", "mavthree")] == [True, False, False]; db.rollback()
    finally:
        with SessionLocal() as db:
            for x in (M.MediaFile, "mavone"), (M.MediaFile, "mavtwo"), (M.MediaFile, "mavthree"), (M.KV, (K.NS_PICTURE, "mavone")):
                if (y := db.get(*x)): db.delete(y)
            db.commit()


def test_the_page_asks_only_for_its_files(client):
    """14"""
    rule = lambda h: re.search(r"connect-src ([^;]*)", client.get("/eye?do=face", headers={"host": h}).headers["content-security-policy"])[1].split()
    assert "blob:" in rule("app.example:8443") and "app.example:8443/engine-packs/" in rule("app.example:8443") and all(x == "blob:" or x.endswith("/engine-packs/") for x in rule("app.example:8443"))
    assert not any("evil" in x for x in rule("a.example evil.example;")), "nothing odd from the address goes into the rules"


def test_the_joined_scripts_can_be_read():
    """The parts of a page are put together into one script: a name used twice would stop the whole page."""
    import shutil, subprocess
    from app import eye_page as Y
    if not (node := shutil.which("node")): pytest.skip("no node here")
    for n in ("eye.mjs", "face.mjs"): r = subprocess.run([node, "--input-type=module", "--check", "-"], input=Y.OWN[n][0], capture_output=True); assert r.returncode == 0, f"{n}: {r.stderr.decode()[:300]}"


def test_build_and_height_are_steps_and_old_rows_open_unchanged(client, riya, on):
    assert put(client, riya, {"recipe": RECIPE}).status_code == 200
    with SessionLocal() as db: r = db.get(M.KV, (K.NS, ME)); r.value = {**r.value, "recipe": {k: v for k, v in r.value["recipe"].items() if k not in ("build", "height")}}; db.commit()
    got = client.get("/me/avatar", headers=riya).json()["mine"]["recipe"]; assert got["hair"] == RECIPE["hair"] and not got.get("build") and not got.get("height")
    assert put(client, riya, {"recipe": {**RECIPE, "build": -2, "height": 1}}).status_code == 200; got = row()["recipe"]; assert (got["build"], got["height"]) == (-2, 1)
    for bad in ({"build": 3}, {"height": -3}, {"height": 1.5}, {"build": "2"}, {"weight": 1}): assert put(client, riya, {"recipe": {**RECIPE, **bad}}).status_code == 422, bad
