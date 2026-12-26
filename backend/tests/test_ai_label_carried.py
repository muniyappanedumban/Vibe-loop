"""Whatever is made from an AI-made file goes on saying so (avatar_use.pass_on), decided by the server; what is made from an ordinary file does not. Drawn test pictures only."""
import os, time
import pytest
from sqlalchemy import select
from app import avatar_use as U, models as M, studio_jobs as SJ
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_studio_project import engine, make, put, real, save, video  # noqa: F401

SOURCES = [("rji-avatar.mp4", "rji-picture.jpg", True), (None, "holiday.jpg", False)]


@pytest.fixture
def on(monkeypatch):
    from app.cache import cache
    for k in ("aiLabels", "magicFilters", "adPictures", "magicEdit", "magicErase", "magicSizes", "soundClips", "videoRender", "studioMore"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()


def named(url, name):
    with SessionLocal() as db: db.get(M.MediaFile, U.mid_of(url)).name = name; db.commit()
    return url
def photo(name): return named(put("image", "jpg", "image/jpeg", ["-f", "lavfi", "-i", "color=c=navy:s=400x300", "-vf", "drawbox=150:100:90:90:white:fill", "-frames:v", "1"]), name)
def says(url):
    with SessionLocal() as db: return U.marks(db, [U.mid_of(url)])
def posted(client, riya, url, kind="photo"):
    r = client.post("/posts", headers=riya, json={"kind": kind, "text": "hello", "mediaUrl": url, "aiMade": False}); assert r.status_code == 200, r.text; return r.json()["aiMade"]
def run_once():
    with SessionLocal() as db: return SJ.run_once(db)


@real
@pytest.mark.parametrize("film,pic,ai", SOURCES)
def test_pictures_edit_cut_out_filter_and_size(client, riya, on, film, pic, ai):
    src = photo(pic); want = {"AI-made"} if ai else set(); got = {}
    r = client.post("/media/magic", headers=riya, json={"url": src, "filter": "noir"}); assert r.status_code == 200, r.text; got["filter"] = r.json()["url"]
    r = client.post("/ads/pictures/cut", headers=riya, json={"url": src, "whole": True, "look": "mono"}); assert r.status_code == 200, r.text; got["cut-out"] = r.json()["url"]
    r = client.post("/media/magic-edit/clean", headers=riya, json={"url": src, "tool": "erase", "boxes": [{"x": 0.35, "y": 0.3, "w": 0.3, "h": 0.4}]}); assert r.status_code == 200, r.text; got["edit"] = r.json()["url"]
    r = client.post("/media/magic-edit/sizes", headers=riya, json={"url": src, "sizes": ["1:1"]}); assert r.status_code == 200, r.text; got["size"] = r.json()["items"][0]["url"]
    r = client.post("/media/magic", headers=riya, json={"url": got["edit"], "filter": "noir"}); got["edited twice"] = r.json()["url"]
    assert {k: says(v) for k, v in got.items()} == {k: want for k in got} and posted(client, riya, got["edited twice"]) is ai, "the server decides, whatever the author says"


@real
@pytest.mark.parametrize("film,pic,ai", SOURCES)
def test_films_trim_sound_and_magic_edit(client, riya, on, film, pic, ai, monkeypatch):
    from app import magic_video as V
    src = named(video(4), film); want = {"AI-made"} if ai else set()
    j = client.post("/studio/jobs", headers=riya, json={"type": "cut_video", "src": src, "start": 0, "end": 2}).json(); run_once(); j = client.get(f"/studio/jobs/{j['id']}", headers=riya).json(); assert j["status"] == "done", j
    r = client.post("/sounds/clip", headers=riya, json={"mediaUrl": src, "start": 0, "end": 2}); assert r.status_code == 200, r.text
    monkeypatch.setattr(V, "clean", lambda s, out, *a: open(out, "wb").write(b"film")); m = V.run({"type": "magic_clean", "src": src, "owner": "usr_riya", "params": {"boxes": []}})
    assert [says(x) for x in (j["out"], r.json()["mediaUrl"], m["out"])] == [want] * 3 and posted(client, riya, j["out"]) is ai
    c = client.post("/cutroom/jobs", headers=riya, json={"clips": [{"mediaUrl": named(video(2), None), "start": 0, "end": 1.5}, {"mediaUrl": src, "start": 0, "end": 1.5}]}); assert c.status_code == 200, c.text
    for _ in range(120):
        s = client.get(f"/cutroom/jobs/{c.json()['id']}", headers=riya).json()
        if s["status"] in ("done", "failed", "skipped"): break
        time.sleep(0.5)
    assert s["status"] == "done" and says(s["mediaUrl"]) == want, "one of two clips is enough"


@real
@pytest.mark.parametrize("film,pic,ai", SOURCES)
def test_a_studio_film_says_it_without_a_word_in_the_picture(client, riya, on, film, pic, ai):
    p = photo(pic); d = save(client, riya, {"clips": [{"url": p, "kind": "photo", "end": 4}]}); j = make(client, riya, d).json(); run_once(); j = client.get(f"/studio/jobs/{j['id']}", headers=riya).json(); assert j["status"] == "done", j
    assert says(j["out"]) == ({"AI-made"} if ai else set())
    with SessionLocal() as db:
        from app.studio_project import read
        assert U.labels(db, "usr_riya", read({"v": 2, "clips": [{"url": p, "kind": "photo", "end": 4}]})) == ([], ai), "no word is drawn"


def test_marks_come_together_and_nothing_comes_from_nothing(client, riya):
    a, b, c = (put("image", "jpg", "image/jpeg", None) for _ in range(3)); named(a, "rji-picture.jpg")
    with SessionLocal() as db:
        U.mark(db, "usr_riya", U.mid_of(b), U.AVATAR); U.pass_on(db, "usr_riya", U.mid_of(c), None, "", b); U.pass_on(db, "usr_riya", U.mid_of(c), a); db.commit(); assert U.marks(db, [U.mid_of(c)]) == {"Avatar", "AI-made"}
        U.pass_on(db, "usr_riya", "zz1", None, "/media/gone.jpg"); db.commit(); assert db.scalar(select(M.KV).where(M.KV.ns == "myavatarpic", M.KV.key == "zz1")) is None


# ---------------------------------------------------------------- put together on the phone
def sent(client, h, **more):
    """A picture the phone made and uploads; (the answers without what differs every time, its address)."""
    import io
    from PIL import Image
    f = io.BytesIO(); Image.new("RGB", (32, 32), "navy").save(f, "PNG"); b = f.getvalue()
    s = client.post("/uploads", headers=h, json={"filename": "design.png", "size": len(b), "mime": "image/png", **more}); assert s.status_code == 200, s.text; sid = s.json()["uploadId"]
    assert client.put(f"/uploads/{sid}/chunk?offset=0", headers=h, content=b).status_code == 200; r = client.post(f"/uploads/{sid}/complete", headers=h); assert r.status_code == 200, r.text; again = client.post(f"/uploads/{sid}/complete", headers=h).json(); assert again["url"] == r.json()["url"]
    return ({k: v for k, v in s.json().items() if k != "uploadId"}, {k: v for k, v in r.json().items() if k != "url"}), r.json()["url"]
def file_of(name=None, owner="usr_riya", **kw):
    url = named(put("image", "jpg", "image/jpeg", None, owner=owner), name)
    with SessionLocal() as db:
        for k, v in kw.items(): setattr(db.get(M.MediaFile, U.mid_of(url)), k, v)
        db.commit()
    return U.mid_of(url)


def test_a_picture_the_phone_made_says_what_is_in_it(client, riya, on):
    raji, plain = file_of("rji-picture.jpg"), file_of("holiday.jpg"); ans, out = sent(client, riya, usedIds=[plain, raji]); assert says(out) == {"AI-made"} and posted(client, riya, out) is True
    old, u0 = sent(client, riya); assert says(u0) == set() and posted(client, riya, u0) is False, "an app that sends no ids"
    for ids in ([plain], [], ["zzz", "../x", "", "a" * 500]): a, u1 = sent(client, riya, usedIds=ids, mode="glow"); assert a == old == ans and says(u1) == set(), ids
    _, second = sent(client, riya, usedIds=[U.mid_of(out)]); assert says(second) == {"AI-made"}, "through every step"
    with SessionLocal() as db: assert raji not in str([r.value for r in db.scalars(select(M.KV).where(M.KV.ns == "upload_mode"))]), "the ids are not kept"


def test_a_file_of_somebody_else_says_nothing(client, riya, on):
    shut = [file_of("rji-picture.jpg", "usr_admin"), file_of("rji-picture.jpg", "usr_admin", view_once=True, public=True), file_of("rji-picture.jpg", "usr_admin", public=True, scan_status="pending")]; old, _ = sent(client, riya)
    for mid in shut: a, out = sent(client, riya, usedIds=[mid]); assert a == old and says(out) == set() and posted(client, riya, out) is False
    seen = file_of("rji-picture.jpg", "usr_admin", public=True); a, out = sent(client, riya, usedIds=[seen]); assert a == old and says(out) == {"AI-made"}, "one that is open to everybody counts"
    with SessionLocal() as db: db.add(M.KV(ns="paidMedia", key=seen, value={"at": 1})); db.commit()
    a, out = sent(client, riya, usedIds=[seen]); assert a == old and says(out) == set(), "a sold file is private"


def test_the_mark_of_the_avatar_never_takes_the_other_one_away(client, riya, monkeypatch):
    from tests.test_my_avatar import ME, born
    for k in ("myAvatar", "avatarMoods"): monkeypatch.setitem(BASE["features"], k, True)
    from app.cache import cache; cache.clear(); born(ME, 1995); _, out = sent(client, riya, usedIds=[file_of("rji-picture.jpg")]); r = client.post("/me/avatar/picture", headers=riya, json={"url": out}); assert r.status_code == 200, r.text; assert says(out) == {"Avatar", "AI-made"}
