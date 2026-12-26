"""Ad pictures and ad videos (owner's yes 16 Dec): OFF, only the person's own words, own photo, limits for the day and month, one video at a time."""
import base64, io, json, os, subprocess
import pytest
from PIL import Image, ImageDraw
from app import ad_pictures as A, render
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M

def png(w=360, h=640, box=None, colour=(250, 180, 40, 255)):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0) if box else colour)
    if box: ImageDraw.Draw(im).rectangle(box, fill=(60, 30, 140, 255))
    f = io.BytesIO(); im.save(f, "PNG"); return base64.b64encode(f.getvalue()).decode()

@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("adPictures", "adPictureVideo"): monkeypatch.setitem(BASE["features"], k, True)

LAYERS = {"base": png(), "photo": png(box=(90, 200, 270, 420)), "words": png(box=(40, 40, 320, 110)), "price": png(box=(120, 500, 240, 560))}


def test_off_until_switched_on(client, riya):
    for m, p, b in (("post", "/ads/pictures/read", {"text": "Ghee dosa ₹60"}), ("post", "/ads/pictures/cut", {"url": "/media/x.png"}), ("get", "/ads/pictures/find", None), ("post", "/ads/pictures/video", {"layers": LAYERS})):
        assert (client.get(p, headers=riya) if m == "get" else client.post(p, json=b, headers=riya)).status_code == 404, p


def test_the_sentence_gives_only_its_own_words():
    r = A.read("Make an ad for my millet cookies. 150 g for ₹60. Ragi, jaggery and peanut.")
    assert r["title"] == "Millet cookies" and r["price"] == "₹60" and r["facts"] == ["150 g", "Ragi", "Jaggery and peanut"] and r["shop"] == ""
    r = A.read("Idli batter, fresh at 6 am, ₹45 a litre, Selvi Foods"); assert (r["title"], r["facts"], r["price"], r["unit"], r["shop"]) == ("Idli batter", ["Fresh at 6 am"], "₹45", "a litre", "Selvi Foods")
    r = A.read("Blouse stitched in 2 days, bring the cloth, Meena Tailors"); assert (r["title"], r["price"], r["shop"]) == ("Blouse stitched in 2 days", "", "Meena Tailors")      # no price said, none shown
    assert A.read("Tea 1,200 rupees")["price"] == "₹1,200"


def test_words_that_are_not_allowed_are_refused(client, riya, on):
    assert client.post("/ads/pictures/read", json={"text": "Honey, guaranteed cure, ₹90"}, headers=riya).status_code == 422
    assert client.post("/ads/pictures/read", json={"text": "Honey ₹90"}, headers=riya).json()["price"] == "₹90"


def test_touch_up_marks_bring_back_and_take_away():
    import numpy as np
    img = np.full((100, 200, 3), 120, np.uint8); a = np.zeros((100, 200), np.uint8); a[40:60, 80:120] = 255
    assert A.touched(img, a, [], []).shape == (20, 40, 4)
    assert A.touched(img, a, [A.Mark(x=0.1, y=0.5, r=0.05)], []).shape[1] > 100 and A.touched(img, a, [], [A.Mark(x=0.5, y=0.5, r=0.3)]) is None


def test_cut_is_for_the_owners_photo_and_is_private(client, riya, admin, on):
    im = Image.new("RGB", (900, 700), (245, 240, 230)); ImageDraw.Draw(im).ellipse((300, 180, 620, 540), fill=(150, 30, 40)); f = io.BytesIO(); im.save(f, "JPEG")
    up = client.post("/media", files={"file": ("a.jpg", f.getvalue(), "image/jpeg")}, headers=riya); assert up.status_code == 200, up.text
    url = up.json()["url"].split("?")[0]; r = client.post("/ads/pictures/cut", json={"url": url}, headers=riya); assert r.status_code == 200, r.text
    assert 290 < r.json()["width"] < 360 and 330 < r.json()["height"] < 400
    with SessionLocal() as db: assert db.get(M.MediaFile, r.json()["url"].split("/")[-1].split(".")[0]).public is False
    assert client.post("/ads/pictures/cut", json={"url": url}, headers=admin).status_code in (403, 404)


@pytest.mark.parametrize("end", ["slow", "broken", "nothing"])
def test_a_cutter_that_fails_does_not_blame_the_photo(client, riya, on, monkeypatch, end):
    import types
    from app import social_more as SM
    f = io.BytesIO(); Image.new("RGB", (300, 300), (200, 40, 40)).save(f, "JPEG"); url = client.post("/media", files={"file": ("a.jpg", f.getvalue(), "image/jpeg")}, headers=riya).json()["url"].split("?")[0]
    def run(*a, **k):
        if end == "slow": raise subprocess.TimeoutExpired("x", 1)
        return subprocess.CompletedProcess(a, 3 if end == "nothing" else 1, b"", b"No module named cv2")
    monkeypatch.setattr(SM, "subprocess", types.SimpleNamespace(run=run, TimeoutExpired=subprocess.TimeoutExpired))
    r = client.post("/ads/pictures/cut", json={"url": url}, headers=riya); assert r.status_code == (422 if end == "nothing" else 503), r.text


def test_limits_for_the_day_and_the_month(client, riya, admin, on):
    rule = {"freePerDay": 5, "paid": False, "slab": None, "ads": False, "plans": []}; put = lambda **k: client.put("/admin/maker", headers=admin, json={"design": rule, "story": rule, "adpic": {**rule, **k}})      # noqa: E731
    r = put(perMonth=2); assert r.status_code == 200 and r.json()["rules"]["adpic"]["perMonth"] == 2 and r.json()["rules"]["advid"]["perMonth"] == 0 and "perMonth" not in r.json()["rules"]["design"]
    use = lambda: client.post("/maker/use", json={"tool": "adpic"}, headers=riya)      # noqa: E731
    assert use().json()["monthLeft"] == 1 and use().status_code == 200; r = use(); assert r.status_code == 429 and "month" in r.json()["detail"]
    assert put(perMonth=0).status_code == 200 and use().status_code == 200


@pytest.mark.skipif(not render.FFMPEG, reason="no ffmpeg here")
@pytest.mark.parametrize("effect", A.EFFECTS)
def test_each_effect_makes_a_real_video(client, riya, on, effect, tmp_path):
    r = client.post("/ads/pictures/video", json={"layers": LAYERS, "effect": effect, "size": "square", "sec": 5}, headers=riya); assert r.status_code == 200, r.text
    p = tmp_path / "v.mp4"; p.write_bytes(base64.b64decode(r.json()["mp4"])); frame = lambda t: Image.open(io.BytesIO(subprocess.run([render.FFMPEG, "-ss", str(t), "-i", str(p), "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True, check=True).stdout)).convert("RGB")      # noqa: E731
    end = frame(4.6); assert end.size == (720, 720) and end.getpixel((360, 350))[2] > 100 and end.getpixel((360, 596))[2] > 100      # the photo and the price are there at the end
    assert frame(0.1).getpixel((360, 596))[2] < 100      # the price comes last


@pytest.mark.skipif(not render.FFMPEG, reason="no ffmpeg here")
def test_pages_and_what_is_refused(client, riya, on):
    go = lambda **b: client.post("/ads/pictures/video", json={"size": "square", "sec": 5, **b}, headers=riya).status_code      # noqa: E731
    assert go(pages=[png(), png(colour=(20, 20, 90, 255))], effect="page") == 200 and go() == 422 and go(layers=LAYERS, pages=[png()]) == 422 and go(pages=["x" * 200]) == 422
    assert go(layers=LAYERS, sec=31) == 422 and go(layers=LAYERS, effect="walk") == 422 and go(layers=LAYERS, voice="/media/none.m4a") in (403, 404)


def test_six_looks_keep_the_see_through_part():
    import numpy as np
    img = np.random.default_rng(1).integers(0, 255, (120, 90, 4), np.uint8); made = {k: A.looked(img, k) for k in ("plain", "warm", "bright", "evening", "mono", "dots")}
    assert all(v.shape == img.shape and (v[:, :, 3] == img[:, :, 3]).all() for v in made.values()) and (made["mono"][:, :, 0] == made["mono"][:, :, 2]).all()
    assert (made["plain"] == img).all() and not any((made[k] == img).all() for k in ("warm", "bright", "evening", "dots"))


def test_a_draft_is_the_owners_and_keeps_only_their_photos(client, riya, admin, on):
    f = io.BytesIO(); Image.new("RGB", (300, 200), (200, 30, 40)).save(f, "JPEG"); url = client.post("/media", files={"file": ("a.jpg", f.getvalue(), "image/jpeg")}, headers=riya).json()["url"].split("?")[0]
    d = {"text": "Tea ₹10", "title": "Tea", "price": "₹10", "sizes": ["story"], "photos": [url]}; p = "/ads/pictures/drafts/draft-0001"
    assert client.put(p, json=d, headers=riya).status_code == 200 and client.put(p, json={**d, "title": "Hot tea"}, headers=riya).status_code == 200
    i = client.get("/ads/pictures/drafts", headers=riya).json()["items"]; assert len(i) == 1 and i[0]["title"] == "Hot tea" and i[0]["photos"][0]["url"] == url; assert "avatar" not in i[0]["photos"][0]
    from app.avatar_use import AVATAR, mark, mid_of
    from app.db import SessionLocal
    with SessionLocal() as db: mark(db, "usr_riya", mid_of(url), AVATAR); db.commit()
    assert client.get("/ads/pictures/drafts", headers=riya).json()["items"][0]["photos"][0]["avatar"] is True      # opened again, the finished ad still gets its word
    assert client.put(p, json=d, headers=admin).status_code in (403, 404) and client.get("/ads/pictures/drafts", headers=admin).json()["items"] == []
    r = client.post("/ads/pictures/cut", json={"url": url, "whole": True, "look": "mono"}, headers=riya); assert r.status_code == 200 and (r.json()["width"], r.json()["height"]) == (300, 200)
    gone = client.delete(p, headers=riya); assert gone.status_code == 200
    assert client.get("/ads/pictures/drafts", headers=riya).json()["items"] == []


def test_the_poster_is_one_a4_page(client, riya, on):
    r = client.post("/maker/design/pdf", json={"kind": "adpic", "png": png()}, headers=riya); assert r.status_code == 200 and base64.b64decode(r.json()["pdf"])[:4] == b"%PDF"


@pytest.mark.skipif(not render.FFMPEG, reason="no ffmpeg here")
def test_the_mark_is_on_until_it_is_taken_off(client, riya, admin, on, monkeypatch, tmp_path):
    u = "/ads/pictures/mark"; assert client.get(u, headers=riya).json()["mark"] is None      # its own switch is OFF
    for k in ("adPictureMark", "cleanSaves", "mediaDownloads"): monkeypatch.setitem(BASE["features"], k, True)
    m = client.get(u, headers=riya).json(); assert m["mark"]["side"] == "right" and 0.2 < m["mark"]["share"] <= 0.6 and m["ownAllowed"] is False and m["clean"]["freeLeft"] == 0
    def corner(ad):      # the same plain ad, the bottom right of one frame
        r = client.post("/ads/pictures/video", json={"layers": {"base": png()}, "size": "square", "sec": 5, "ad": ad}, headers=riya); assert r.status_code == 200, r.text
        p = tmp_path / "m.mp4"; p.write_bytes(base64.b64decode(r.json()["mp4"])); f = subprocess.run([render.FFMPEG, "-ss", "2", "-i", str(p), "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True, check=True).stdout
        return len(set(Image.open(io.BytesIO(f)).convert("L").crop((500, 680, 704, 704)).point(lambda v: v // 40).getdata()))
    assert corner("ad-id-0001") > 1
    assert client.post("/ads/pictures/unmark", json={"idem": "ad-id-0001"}, headers=riya).status_code == 429 and corner("ad-id-0001") > 1      # not in the plan: still marked
    assert client.put("/admin/clean-saves/person/usr_riya", json={"rule": "free"}, headers=admin).status_code == 200
    assert client.post("/ads/pictures/unmark", json={"idem": "ad-id-0001"}, headers=riya).status_code == 200 and corner("ad-id-0001") == 1 and corner("ad-id-0002") > 1
    a = client.get(u + "?own=Selvi Foods", headers=riya).json()["mark"]["png"]; assert a == client.get(u, headers=riya).json()["mark"]["png"]      # own words only when the admin allows them


@pytest.mark.skipif(not render.FFMPEG, reason="no ffmpeg here")
def test_ad_video_keeps_a_library_sound(client, riya, on, monkeypatch, tmp_path):
    """Creative Studio (owner 19 Dec): the sound chosen for an ad video is in the file."""
    from app.models_sounds import Sound
    from app.config_resolver import BASE
    wav = tmp_path / "tone.wav"; subprocess.run([render.FFMPEG, "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=1", str(wav)], check=True, capture_output=True, timeout=60)
    monkeypatch.setattr("app.render.path_of", lambda url: str(wav) if url.endswith("tone.wav") else None)
    monkeypatch.setattr("app.rights.usable_ids", lambda db, kind: {"snd_lib_ad"}); monkeypatch.setitem(BASE["features"], "sounds", True)
    with SessionLocal() as db: db.merge(Sound(id="snd_lib_ad", title="Morning", artist="LoopVib", url="/media/tone.wav", duration_sec=1, source="library", status="active", created_by="usr_riya")); db.commit()
    r = client.post("/ads/pictures/video", json={"layers": LAYERS, "size": "square", "sec": 5, "sound": "snd_lib_ad"}, headers=riya); assert r.status_code == 200, r.text
    assert r.json()["sound"] is True
    p = tmp_path / "a.mp4"; p.write_bytes(base64.b64decode(r.json()["mp4"]))
    got = subprocess.run([os.path.join(os.path.dirname(render.FFMPEG), "ffprobe"), "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(p)], capture_output=True, text=True).stdout
    assert "audio" in got, "the ad video lost its sound"
