"""R187 photo export through the API (features.exportLayers, OFF): the author's own photo comes back as a new private file with its
layers on it, at the place placement.place() gives; another person's picture is never drawn as a layer; off = 404, and anchors, sizes
and image layers are refused when saving."""
import os
import pytest
from fastapi import HTTPException
from PIL import Image
from app import config, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.placement import place

ME, OTHER = "usr_riya", "u1"


@pytest.fixture()
def on(monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "exportLayers", True)


def media(mid: str, owner: str, img: Image.Image):
    from app.routes_media import MEDIA_DIR
    os.makedirs(MEDIA_DIR, exist_ok=True); img.convert("RGB").save(os.path.join(MEDIA_DIR, f"{mid}.png"), "PNG")
    with SessionLocal() as db:
        db.merge(M.MediaFile(id=mid, owner_id=owner, mime="image/png", size=1, kind="image")); db.commit()
    return f"/media/{mid}.png"


def drop(pid: str, url: str, stickers: list):
    with SessionLocal() as db:
        db.merge(M.Post(id=pid, author_id=ME, kind="photo", text="x", media_url=url, media_kind="image", canvas={"stickers": stickers})); db.commit()


def test_off_by_default_and_only_for_the_author(client, riya):
    assert BASE["features"]["exportLayers"] is False
    url = media("lx_off", ME, Image.new("RGB", (200, 200), "white")); drop("lx_p0", url, [])
    assert client.post("/posts/lx_p0/export-photo", headers=riya).status_code == 404


def test_the_exported_photo_carries_its_layer_where_the_preview_shows_it(client, riya, on):
    url = media("lx_base", ME, Image.new("RGB", (1080, 1920), "white"))
    logo = media("lx_logo", ME, Image.new("RGB", (100, 100), (255, 0, 0)))
    layer = {"kind": "image", "value": "logo", "src": logo, "anchor": "tr", "size": 0.25, "x": 0.5, "y": 0.5, "photo": 0}
    drop("lx_p1", url, [layer])
    r = client.post("/posts/lx_p1/export-photo", headers=riya); assert r.status_code == 200, r.text
    assert r.json()["skipped"] == []
    from app.routes_media import MEDIA_DIR
    out = Image.open(os.path.join(MEDIA_DIR, r.json()["url"].split("/")[-1])).convert("RGB")
    p = place(layer, 1080, 1920, 1.0)
    px = out.load(); xs = [x for x in range(1080) for y in range(0, 600, 3) if px[x, y][0] > 180 and px[x, y][1] < 90]
    ys = [y for y in range(0, 600) for x in range(700, 1080, 3) if px[x, y][0] > 180 and px[x, y][1] < 90]
    assert abs((min(xs) + max(xs)) / 2 - p["cx"]) <= 3 and abs((min(ys) + max(ys)) / 2 - p["cy"]) <= 3, (min(xs), max(xs), min(ys), max(ys), p)
    with SessionLocal() as db:
        new = db.get(M.MediaFile, r.json()["url"].split("/")[-1].split(".")[0]); assert new.owner_id == ME and new.public is False


def test_another_persons_picture_is_never_drawn(client, riya, on):
    url = media("lx_base2", ME, Image.new("RGB", (300, 300), "white"))
    theirs = media("lx_theirs", OTHER, Image.new("RGB", (50, 50), (255, 0, 0)))
    with SessionLocal() as db:
        db.get(M.MediaFile, "lx_theirs").public = True; db.commit()         # public, and still not drawn
    drop("lx_p2", url, [{"kind": "image", "value": "theirs", "src": theirs, "x": 0.5, "y": 0.5, "size": 0.5, "photo": 0}])
    r = client.post("/posts/lx_p2/export-photo", headers=riya); assert r.status_code == 200 and r.json()["skipped"] == [0]


def test_anchors_sizes_and_image_layers_are_refused_while_off():
    from app.layers import check, Sticker
    with pytest.raises(HTTPException): check([Sticker(kind="text", value="hi", x=0.5, y=0.5, anchor="tl")], True)
    with pytest.raises(HTTPException): check([Sticker(kind="image", value="logo", src="/media/a.png", x=0.5, y=0.5)], True)
    got = check([Sticker(kind="text", value="hi", x=0.5, y=0.5, anchor="bc", size=0.4)], True, placed=True)
    assert got[0]["anchor"] == "bc" and got[0]["size"] == 0.4
    with pytest.raises(HTTPException): check([Sticker(kind="image", value="logo", src="https://x/y.png", x=0.5, y=0.5)], True, placed=True)
    with pytest.raises(Exception): Sticker(kind="text", value="x" * 41, x=0.5, y=0.5)                     # text stays 40 characters (the model refuses it)


@pytest.mark.skipif(not __import__("shutil").which("ffmpeg"), reason="ffmpeg not installed")
def test_a_published_video_carries_its_overlay_track_where_the_preview_puts_it(client, riya, monkeypatch):
    """apply() (the render worker's second pass): the timeline's overlay track is burned in at placement.place(), own pictures only."""
    import shutil, subprocess, tempfile, types
    from app import timeline_render as tr
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "videoTimeline", True)
    ff = shutil.which("ffmpeg"); d = tempfile.mkdtemp(); vid = os.path.join(d, "v.mp4")
    subprocess.run([ff, "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=white:s=540x960:d=2:r=25", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", vid], check=True)
    logo = media("lx_vlogo", ME, Image.new("RGB", (80, 80), (255, 0, 0)))
    theirs = media("lx_vtheirs", OTHER, Image.new("RGB", (80, 80), (255, 0, 0)))
    with SessionLocal() as db:
        db.get(M.MediaFile, "lx_vtheirs").public = True; db.commit()        # PUBLIC and still not theirs to use (bg vibeloop8's read)
    from app.routes_media import MEDIA_DIR
    path_of = lambda u: os.path.join(MEDIA_DIR, u.split("/")[-1])      # noqa: E731
    layer = {"kind": "image", "value": "logo", "src": logo, "anchor": "bl", "size": 0.3}
    doc = {"tracks": [{"id": "o", "kind": "overlay", "items": [{"id": "a", "at": 0, "until": 2, "layer": layer},
                                                                {"id": "b", "at": 0, "until": 2, "layer": {"kind": "image", "value": "theirs", "src": theirs, "x": 0.5, "y": 0.2, "size": 0.3}}]}]}
    p = types.SimpleNamespace(id="lx_vp", author_id=ME, edit={})
    run = lambda c: subprocess.run(c, check=True, capture_output=True)   # noqa: E731
    with SessionLocal() as db:
        assert tr.apply(db, p, vid, False, run, path_of, ff, d, doc=doc) is False            # exportLayers off: nothing is added
        monkeypatch.setitem(BASE["features"], "exportLayers", True); db.info.clear()
        rep: dict = {}
        assert tr.apply(db, p, vid, False, run, path_of, ff, d, doc=doc, report=rep) is True
    assert rep.get("layersNotBurned") == 1                                                  # someone else's public picture: left out, and said so
    png = os.path.join(d, "f.png"); subprocess.run([ff, "-y", "-v", "error", "-ss", "1", "-i", vid, "-frames:v", "1", png], check=True)
    img = Image.open(png).convert("RGB"); px = img.load()
    pts = [(x, y) for y in range(0, 960, 2) for x in range(0, 540, 2) if px[x, y][0] > 170 and px[x, y][1] < 100]
    xs, ys = [a for a, _ in pts], [b for _, b in pts]
    want = place(layer, 540, 960, 1.0)
    assert abs((min(xs) + max(xs)) / 2 - want["cx"]) <= 4 and abs((min(ys) + max(ys)) / 2 - want["cy"]) <= 4, (min(xs), max(xs), min(ys), max(ys), want)
    assert max(ys) > 960 * 0.6                                                              # only the bottom-left one: theirs (top) is not there


def _downloads(monkeypatch, **more):
    for k, v in {"mediaDownloads": True, "postsDownloads": True, **more}.items(): monkeypatch.setitem(BASE["features"], k, v)


def test_the_author_saves_the_photo_with_its_layers_and_one_copy_is_kept(client, riya, on, monkeypatch):
    from app import layer_export as LE
    _downloads(monkeypatch)
    url = media("lx_dl", ME, Image.new("RGB", (400, 400), "white")); logo = media("lx_dlogo", ME, Image.new("RGB", (50, 50), (255, 0, 0)))
    layer = {"kind": "image", "value": "logo", "src": logo, "size": 0.5, "x": 0.5, "y": 0.5, "photo": 0}; drop("lx_d1", url, [layer])
    assert BASE["features"]["downloadOwnEdited"] is False
    assert client.get("/posts/lx_d1/download?edited=1", headers=riya).status_code == 404
    it = client.get("/posts/lx_d1/download-settings", headers=riya).json()["items"][0]; assert it["original"] is True and it["edited"] is False
    _downloads(monkeypatch, downloadOwnEdited=True)
    assert client.get("/posts/lx_d1/download-settings", headers=riya).json()["items"][0]["edited"] is True
    r = client.get("/posts/lx_d1/download?edited=1", headers=riya); assert r.status_code == 200, r.text
    got = client.get(r.json()["url"]); assert got.status_code == 200      # the signed link opens the private copy
    import io
    px = Image.open(io.BytesIO(got.content)).convert("RGB").getpixel((200, 200)); assert px[0] > 180 and px[1] < 90
    name = lambda x: x.json()["url"].split("?")[0]
    assert name(client.get("/posts/lx_d1/download?edited=1", headers=riya)) == name(r)      # asked again: the same file
    drop("lx_d1", url, [{**layer, "x": 0.2}]); r2 = client.get("/posts/lx_d1/download?edited=1", headers=riya)
    assert name(r2) != name(r)
    with SessionLocal() as db:
        assert db.get(M.MediaFile, name(r).split("/")[-1].split(".")[0]) is None      # the old copy went
        k = db.get(M.KV, ("editcopy", "lx_d1:0")); k.value = {**k.value, "at": M.now_ms() - 2 * LE.KEEP}; db.commit()
    assert LE.sweep() >= 1
    with SessionLocal() as db: assert db.get(M.KV, ("editcopy", "lx_d1:0")) is None and db.get(M.MediaFile, name(r2).split("/")[-1].split(".")[0]) is None


def test_original_edited_and_others_are_separate_permissions(client, riya, on, monkeypatch):
    url = media("lx_sep", ME, Image.new("RGB", (100, 100), "white")); drop("lx_s1", url, [{"kind": "text", "value": "hi", "x": 0.5, "y": 0.5, "photo": 0}])
    _downloads(monkeypatch, downloadOwnEdited=True, downloadOwnOriginal=False)
    assert client.get("/posts/lx_s1/download", headers=riya).status_code == 403 and client.get("/posts/lx_s1/download?edited=1", headers=riya).status_code == 200
    it = client.get("/posts/lx_s1/download-settings", headers=riya).json()["items"]; assert it[0]["original"] is False and it[0]["edited"] is True
    theirs = media("lx_sep2", OTHER, Image.new("RGB", (100, 100), "white"))
    with SessionLocal() as db:
        db.merge(M.Post(id="lx_s2", author_id=OTHER, kind="photo", text="x", media_url=theirs, media_kind="image")); db.merge(M.KV(ns="mediadl", key="lx_s2", value={"downloads": True})); db.commit()
    assert client.get("/posts/lx_s2/download?edited=1", headers=riya).status_code == 404      # only the author's own
    _downloads(monkeypatch, downloadOthers=False)
    assert client.get("/posts/lx_s2/download", headers=riya).status_code == 403 and client.get("/posts/lx_s2/download-settings", headers=riya).json()["items"] == []
    _downloads(monkeypatch, downloadOthers=True); assert client.get("/posts/lx_s2/download", headers=riya).status_code == 200


def test_a_phone_photo_stored_sideways_comes_out_upright(client, riya, on):
    from app.routes_media import MEDIA_DIR
    media("lx_exif", ME, Image.new("RGB", (10, 10))); img = Image.new("RGB", (300, 100), "white"); ex = img.getexif(); ex[0x0112] = 6
    img.save(os.path.join(MEDIA_DIR, "lx_exif.jpg"), "JPEG", exif=ex); drop("lx_e1", "/media/lx_exif.jpg", [])
    r = client.post("/posts/lx_e1/export-photo", headers=riya); assert r.status_code == 200, r.text
    made = Image.open(os.path.join(MEDIA_DIR, r.json()["url"].split("/")[-1])); assert made.size == (100, 300)
