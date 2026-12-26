"""What is made with an avatar (avatarUse, OFF): who may be used where, the four kept pictures of one's own avatar, and that deleting reaches all of them. Only drawn shapes here, no photo and no real face."""
import io, json, os
import pytest
from sqlalchemy import select
from app import avatar_keys as MK, avatar_use as U, avatar_use_keys as K, models as M, my_avatar as A
from app.db import SessionLocal
from tests.test_friend_engines import born
from tests.test_my_avatar import ME, PHOTO, RECIPE, agree, put, row, values
from tests.test_v5 import set_features


@pytest.fixture
def on(client, admin, monkeypatch):
    from app import rights as R
    real = R.settings; monkeypatch.setattr(R, "settings", lambda db: {**real(db), "enforce": False})      # who a reviewer approved has a test of its own
    set_features(client, admin, avatarMoods=True, myAvatar=True, avatarUse=True, aiLabels=True, studioJobs=True, studioProjects=True, drafts=True, consentHistory=True); born(ME, 1995)


def png(size=(600, 600), clear=True, hue=0):
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", size, (0, 0, 0, 0) if clear else (9, 9, 9, 255)); ImageDraw.Draw(im).ellipse((size[0] * .2, size[1] * .1, size[0] * .8, size[1] * .9), fill=(200, 120 + hue, 80, 255)); b = io.BytesIO(); im.save(b, "PNG"); return b.getvalue()


def file(owner=ME, scan="clean", data=None, name="my-avatar.png", public=False, **kw):
    from app.render import media_dir
    data = data or png(**kw); mid = M.nid("m")[:20].replace("_", "")
    with open(os.path.join(media_dir(), f"{mid}.png"), "wb") as f: f.write(data)
    with SessionLocal() as db: db.add(M.MediaFile(id=mid, owner_id=owner, mime="image/png", size=len(data), kind="image", scan_status=scan, name=name, public=public)); db.commit()
    return mid


def body(wear="", ok=True, **kw):
    ids = [file(**kw) for _ in U.POSES]; return {"wear": wear, "files": {p: f"/media/{i}.png" for p, i in zip(U.POSES, ids)}, "was": (row() or {}).get("at") or 0, "ok": ok}, ids


def there(ids):
    from app.render import media_dir
    with SessionLocal() as db: return [i for i in ids if db.get(M.MediaFile, i) and os.path.exists(os.path.join(media_dir(), f"{i}.png"))]


def kept(uid=ME):
    with SessionLocal() as db: return U.kept(db, uid)


def made(client, riya):
    assert put(client, riya, {"recipe": RECIPE, "made": "hand"}).status_code == 200; b, ids = body(); r = client.put("/me/avatar/pictures", headers=riya, json=b); assert r.status_code == 200, r.text; return ids


def test_off_means_not_there(client, admin, riya):
    set_features(client, admin, avatarMoods=True, myAvatar=True); born(ME, 1995); put(client, riya, {"recipe": RECIPE}); b, _ = body()
    assert client.get("/me/avatar/people", headers=riya).status_code == 404 and client.put("/me/avatar/pictures", headers=riya, json=b).status_code == 404
    from app.config_resolver import BASE
    from app.feature_registry import META
    assert BASE["features"]["avatarUse"] is False and BASE["features"]["studioVoice"] is False and META["avatarUse"][3] == ["aiLabels"] and META["studioVoice"][3] == ["studioJobs", "aiLabels"]


def test_before_taking_away_one_hears_what_stops(client, riya, admin, on):
    made(client, riya); from app import rji_studio as S
    with SessionLocal() as db: db.add(M.KV(ns=S.NS, key=f"studio:{ME}:rs_q", value={"id": "rs_q", "owner": ME, "who": "mine", "script": "Hello from me", "status": "queued", "at": 1})); db.commit()
    assert client.get("/me/avatar/pictures", headers=riya).json() == {"making": [{"kind": "clip", "title": "Hello from me"}]} and client.get("/me/avatar/pictures", headers=admin).json() == {"making": []}
    assert client.delete("/me/avatar/pictures", headers=riya).json() == {"deleted": 1} and row()
    with SessionLocal() as db: v = db.get(M.KV, (S.NS, f"studio:{ME}:rs_q")).value; assert v["status"] == "failed" and "pictures" in v["error"] and "deleted" not in v["error"]


def test_sent_but_not_kept_goes_again(client, riya, admin, on):
    ids = made(client, riya); b, new = body(); url = lambda l: {"files": [f"/media/{i}.png" for i in l]}; other = file(name="holiday.png")
    assert client.post("/me/avatar/pictures/loose", headers=admin, json=url(new)).json() == {"deleted": 0} and len(there(new)) == 4
    assert client.post("/me/avatar/pictures/loose", headers=riya, json=url([*new[:2], other, ids[0]])).json() == {"deleted": 2} and there([*new, other]) == [*new[2:], other] and len(there(ids)) == 4 and client.post("/me/avatar/pictures/loose", headers=riya, json={"files": []}).status_code == 422


def test_our_people_have_all_four_faces(client, riya, on):
    d = client.get("/me/avatar/people", headers=riya).json(); assert d["items"] and d["mine"] == {**d["mine"], "have": False, "allowed": False, "sets": {}} and d["most"] == 2
    for x in d["items"]:
        assert set(x["pics"]) == set(U.POSES) and 0.4 < x["ratio"] < 1.6 and x["alt"]
        for url in x["pics"].values(): r = client.get(url); assert r.status_code == 200 and r.headers["content-type"] == "image/webp" and "max-age=86400" in r.headers["cache-control"]
    assert client.get("/avatar-film/zz/" + d["items"][0]["pics"]["plain"].split("/")[-1]).status_code == 404 and client.get(d["items"][0]["pics"]["plain"].rsplit("/", 1)[0] + "/..%2f..%2fmain.py").status_code == 404
    assert client.get("/me/avatar/people?place=moon", headers=riya).status_code == 422


def test_everybody_of_the_avatar_maker_is_here_and_only_whom_a_reviewer_approved(client, riya, on, monkeypatch):
    from app import rights as R
    from app.user_app import AVATAR_PEOPLE
    lib = U.library(); assert {x["asset"] for x in lib.values()} == set(AVATAR_PEOPLE) and len({x["name"] for x in lib.values()}) == 24 and lib["meera"]["asset"] == "longHair"
    ids = lambda: [x["id"] for x in client.get("/me/avatar/people", headers=riya).json()["items"]]; assert len(ids()) == 24      # noqa: E731
    monkeypatch.setattr(R, "settings", lambda db: {"enforce": True}); monkeypatch.setattr(R, "usable_ids", lambda db, k: {"turban"} if k == "avatar" else set()); assert ids() == ["gurbaaz"]
    at = lambda n: client.get(f"/avatar-film/{U._served()[0]}/{n}.webp").status_code; assert (at("gurbaaz-talk"), at("meera"), at("meera-wear-silkRed")) == (200, 404, 404)      # noqa: E731
    with SessionLocal() as db:
        assert set(U.pictures(db, ME, "gurbaaz")) == {*U.POSES, "over"}
        from app.studio_jobs import CantMake
        with pytest.raises(CantMake): U.pictures(db, ME, "meera")


def test_the_admin_decides_where_and_whom(client, admin, riya, on):
    values(client, admin, places=["Stickers"], who=["Our people"])
    assert client.get("/me/avatar/people?place=films", headers=riya).status_code == 403; d = client.get("/me/avatar/people?place=stickers", headers=riya).json(); assert d["mine"] is None and d["items"]
    values(client, admin, places=["Films"], who=["My avatar"]); d = client.get("/me/avatar/people", headers=riya).json(); assert d["items"] == [] and d["mine"] is not None
    born(ME, 2012); assert client.get("/me/avatar/people", headers=riya).json()["mine"] is None, "an own avatar is for adults"


def test_the_four_pictures(client, riya, on):
    b, _ = body(); assert client.put("/me/avatar/pictures", headers=riya, json=b).status_code == 404, "no avatar yet"
    put(client, riya, {"recipe": RECIPE}); b, ids = body(); assert client.put("/me/avatar/pictures", headers=riya, json={**b, "ok": False}).status_code == 400 and not kept()
    r = client.put("/me/avatar/pictures", headers=riya, json=b); assert r.status_code == 200, r.text; m = r.json()["mine"]
    assert m["allowed"] and not m["stale"] and not m["waiting"] and client.get(m["sets"][""]["plain"], headers=riya).status_code == 200
    v = kept(); assert v["yes"] and v["words"] == U.WORDS and [v["sets"][""][p] for p in U.POSES] == ids
    with SessionLocal() as db: assert {db.get(M.MediaFile, i).name for i in ids} == {U.KEPT} and U.marks(db, ids) == {"Avatar"}
    # the same clothes again: the old four go, the new ones stay; another face: everything old goes and it says so before
    b2, ids2 = body(); assert client.put("/me/avatar/pictures", headers=riya, json=b2).status_code == 200 and there(ids) == [] and len(there(ids2)) == 4 and kept()["yes"] == v["yes"]
    put(client, riya, {"recipe": {**RECIPE, "hair": "Bun"}}); assert client.get("/me/avatar/people", headers=riya).json()["mine"]["stale"]


@pytest.mark.parametrize("what", ["foreign", "blocked", "small", "sizes", "ground", "public", "twice", "was", "wear"])
def test_what_is_refused(client, riya, on, what):
    put(client, riya, {"recipe": RECIPE}); b, ids = body(); f = b["files"]
    if what == "foreign": f["talk"] = f"/media/{file(owner='usr_admin')}.png"
    if what == "blocked": f["talk"] = f"/media/{file(scan='blocked')}.png"
    if what == "small": b, ids = body(size=(400, 400))
    if what == "sizes": f["talk"] = f"/media/{file(size=(640, 640))}.png"
    if what == "ground": f["talk"] = f"/media/{file(clear=False)}.png"
    if what == "public": f["talk"] = f"/media/{file(public=True)}.png"
    if what == "twice": f["talk"] = f["plain"]
    if what == "was": b["was"] += 1
    if what == "wear": b["wear"] = "crown"
    r = client.put("/me/avatar/pictures", headers=riya, json=b); assert r.status_code in (400, 404, 409), r.text; assert not kept()


def test_still_being_checked(client, riya, on):
    from app.studio_jobs import CantMake
    put(client, riya, {"recipe": RECIPE}); b, ids = body(scan="pending"); r = client.put("/me/avatar/pictures", headers=riya, json=b); assert r.status_code == 200 and r.json()["mine"]["waiting"] and "plain" not in r.json()["mine"]["sets"][""]
    with SessionLocal() as db:
        with pytest.raises(CantMake, match="still being checked"): U.pictures(db, ME, "mine")
        for i in ids: db.get(M.MediaFile, i).scan_status = "clean"
        db.commit(); got = U.pictures(db, ME, "mine"); assert set(got) == {*U.POSES, "over"} and got["plain"].size == (600, 600)
        db.get(M.MediaFile, ids[1]).scan_status = "blocked"; db.commit()
        with pytest.raises(CantMake): U.pictures(db, ME, "mine")
        with pytest.raises(CantMake): U.pictures(db, "usr_admin", "mine")      # "mine" is always the person who asks
    assert client.get("/me/avatar/people", headers=riya).json()["mine"]["sets"] == {}


def test_only_so_many_clothes(client, admin, riya, on):
    values(client, admin, sets=1); first = made(client, riya); b, ids = body("tee"); assert client.put("/me/avatar/pictures", headers=riya, json=b).status_code == 200
    assert list(kept()["sets"]) == ["tee"] and there(first) == [] and len(there(ids)) == 4


@pytest.mark.parametrize("way", ["delete", "back", "tidy", "pictures"])
def test_deleting_goes_by_id_never_by_name(client, riya, on, way):
    """The picture the person used elsewhere has the same name and stays; a kept one they posted stays too."""
    if way in ("back", "tidy"): agree(client, riya); assert put(client, riya, PHOTO).status_code == 200; b, ids = body(); assert client.put("/me/avatar/pictures", headers=riya, json=b).status_code == 200
    else: ids = made(client, riya)
    other, same = file(), file(name=U.KEPT)
    with SessionLocal() as db: db.add(M.MediaUse(media_id=ids[3], place="post", ref_id="p1", audience="everyone", owner_id=ME)); db.commit()
    if way == "delete": assert client.delete("/me/avatar", headers=riya).json()["deleted"]
    if way == "back": assert agree(client, riya, yes=False).status_code == 200
    if way == "pictures": assert client.delete("/me/avatar/pictures", headers=riya).json() == {"deleted": 1} and row()
    if way == "tidy":
        with SessionLocal() as db: r = db.get(M.KV, (MK.NS, ME)); r.value = {**r.value, "used": 1}; db.commit(); assert A.tidy(db) == 1
    assert there(ids) == [ids[3]] and there([other, same]) == [other, same] and not kept() and (row() is None) == (way != "pictures")


def test_taking_the_yes_back_leaves_a_hand_made_one(client, riya, on):
    ids = made(client, riya); agree(client, riya); assert agree(client, riya, yes=False).status_code == 200 and row() and len(there(ids)) == 4
    e = client.get("/me/avatar/export", headers=riya).json(); assert e["keptPictures"] == [{"clothes": "own", "pictures": 4, "at": e["keptPictures"][0]["at"]}] and e["keptPicturesYes"]


def test_a_post_with_a_marked_file_says_so(client, riya, on):
    from app import ai_label
    mid = file()
    with SessionLocal() as db:
        U.mark(db, ME, mid, U.VOICE); db.commit(); p = M.Post(id="p_mk", author_id=ME, kind="post", media_url=f"/media/{mid}.png"); assert ai_label.made_by_raji(db, p) and U.marks(db, [mid]) == {"Made voice"}
        p.media_url = "/media/nothing.png"; assert not ai_label.made_by_raji(db, p)


def test_gone_with_the_account():
    from app.erase_extra import BY_PERSON
    from app.export_kv import GIVEN
    assert K.NS in BY_PERSON and K.NS in GIVEN


def test_our_people_have_festival_and_work_clothes(client, riya, on):
    """The clothes of tools/people3d/wears.json lie over all four faces and leave the face free."""
    from pathlib import Path
    from PIL import Image
    w = json.loads((Path(__file__).resolve().parents[2] / "tools/people3d/wears.json").read_text()); lib = U.library(); sets = {s: x["for"] for s, x in w["sets"].items()}
    for i in w["who"]["festival"]:
        x = next(v for v in lib.values() if i in (v["id"], v["asset"])); assert {s for s, k in sets.items() if i in w["who"][k]} == set(x["wears"]), i
        for f in x["wears"].values():
            with Image.open(f) as im: a = im.convert("RGBA").getchannel("A"); assert im.size == (512, 512) and a.crop((200, 180, 312, 280)).getextrema()[1] < 26 and a.crop((100, 440, 412, 512)).getextrema()[1] > 240, f
    d = {x["id"]: x for x in client.get("/me/avatar/people", headers=riya).json()["items"]}; assert "silkRed" in d["meera"]["wears"] and client.get(d["meera"]["pics"]["plain"].replace("meera.webp", "meera-wear-silkRed.webp")).status_code == 200
