"""Magic Edit, fonts and prices: off by default, own media only, day's count, people the admin made free, pay for more, words put into pictures."""
import io
import pytest
from PIL import Image, ImageDraw
from app import layers as L, magic_edit as ME, models as M, text_styles as TS
from app.config_resolver import BASE
from app.db import SessionLocal
from app.layer_export import burn, natural

KEYS = ("magicEdit", "magicErase", "magicTextRemove", "magicTextFix", "magicSizes", "magicOwnMark", "magicFonts", "magicIcons", "magicOwnFonts")

@pytest.fixture()
def on(monkeypatch):
    from app import config; monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in KEYS: monkeypatch.setitem(BASE["features"], k, True)

def picture(w=400, h=300, box=None) -> bytes:
    im = Image.new("RGB", (w, h), (20, 60, 90))
    if box: ImageDraw.Draw(im).rectangle(box, fill=(255, 255, 255))
    b = io.BytesIO(); im.save(b, "PNG"); return b.getvalue()

def upload(client, who, **k): return client.post("/media", headers=who, files={"file": ("p.png", picture(**k), "image/png")}).json()["url"]

def pixels(client, who, url):
    r = client.get(url, headers=who); assert r.status_code == 200, r.text
    return Image.open(io.BytesIO(r.content)).convert("RGB")

T = {"kind": "text", "value": "Hello", "x": 0.5, "y": 0.5}

def test_off_by_default(client, riya):
    for m, p in (("GET", "/media/magic-edit/tools"), ("GET", "/text-styles")): assert client.request(m, p, headers=riya).status_code == 404
    assert client.post("/media/magic-edit/sizes", headers=riya, json={"url": "/media/a.jpg", "sizes": ["1:1"]}).status_code == 404

def test_erase_own_only_and_original_kept(client, riya, admin, on):
    url = upload(client, riya, box=(180, 130, 220, 170)); ask = {"url": url, "tool": "erase", "boxes": [{"x": 0.42, "y": 0.4, "w": 0.16, "h": 0.2}]}
    r = client.post("/media/magic-edit/clean", headers=riya, json=ask); assert r.status_code == 200, r.text
    assert max(pixels(client, riya, r.json()["url"]).getpixel((200, 150))) < 140      # the white square is gone
    assert pixels(client, riya, url).getpixel((200, 150)) == (255, 255, 255)      # the original is as it was
    assert client.post("/media/magic-edit/clean", headers=admin, json=ask).status_code == 404
    assert client.post("/media/magic-edit/clean", headers=riya, json={**ask, "tool": "ownMark"}).status_code == 400      # not said that it is theirs
    assert client.post("/media/magic-edit/clean", headers=riya, json={**ask, "boxes": [{"x": 0, "y": 0, "w": 1, "h": 1}]}).status_code == 400

def test_sizes(client, riya, on):
    r = client.post("/media/magic-edit/sizes", headers=riya, json={"url": upload(client, riya), "sizes": ["1:1", "9:16"]}); assert r.status_code == 200, r.text
    assert [pixels(client, riya, x["url"]).size for x in r.json()["items"]] == [(1080, 1080), (1080, 1920)]
    assert all(client.get(r.json()["view"][x["url"]]).status_code == 200 for x in r.json()["items"])      # the owner's short link shows it without a sign-in

def test_days_count_failed_edit_not_counted_and_free_person(client, riya, admin, on):
    assert client.put("/admin/magic-edit", headers=admin, json={"tools": {"sizes": {"perDay": 2}}}).status_code == 200
    left = lambda: client.get("/media/magic-edit/tools", headers=riya).json()["tools"]["sizes"]["left"]  # noqa: E731
    was = {"url": upload(client, riya), "sizes": ["1:1"]}; before = left()
    while left(): assert client.post("/media/magic-edit/sizes", headers=riya, json=was).status_code == 200
    r = client.post("/media/magic-edit/sizes", headers=riya, json=was); assert r.status_code == 429 and "tomorrow" in r.text and before <= 2
    me = client.get("/me", headers=riya).json()["handle"].lstrip("@")
    assert client.put(f"/admin/magic-edit/people/{me}", headers=admin, json={"free": True, "reason": "testing"}).json()["free"] is True
    assert left() is None and client.post("/media/magic-edit/sizes", headers=riya, json=was).status_code == 200
    assert client.put(f"/admin/magic-edit/people/{me}", headers=admin, json={"free": False, "perDay": 500, "reason": "testing"}).status_code == 200
    n = left(); ask = {"url": was["url"], "tool": "erase", "boxes": [{"x": 0, "y": 0, "w": 1, "h": 1}]}; e = client.get("/media/magic-edit/tools", headers=riya).json()["tools"]["erase"]["left"]
    assert client.post("/media/magic-edit/clean", headers=riya, json=ask).status_code == 400 and n == left()
    assert client.get("/media/magic-edit/tools", headers=riya).json()["tools"]["erase"]["left"] == e
    assert client.put("/admin/magic-edit", headers=riya, json={}).status_code == 403

def test_paying_for_more_is_off_then_slab_priced(client, riya, admin, on):
    from app import price_book as PB, service_credits as SC
    with SessionLocal() as db:
        PB.ensure(db); db.commit(); lines = [db.get(PB.PriceItem, f"magic.extra_edit_{k}") for k in ("a", "b", "c", "ads")]
        assert all(i and i.price == 0 and not i.active for i in lines)      # nobody can be charged until a price is published
        u = db.get(M.User, client.get("/me", headers=riya).json()["id"]); assert ME.price_of(db, u, "post", 1) is None
        db.merge(M.KV(ns="magicedit", key="sell", value={"free": "a"})); lines[0].price, lines[0].active = 200, True
        PB._set_slab(db, "magic.extra_edit_a", {"type": "graduated", "tiers": [{"from": 1, "to": 2, "unit": 200}, {"from": 3, "to": None, "unit": 150}]})
        db.merge(M.KV(ns="magicedit_person", key=u.id, value={"perDay": 1})); db.merge(M.KV(ns="magicedit_day", key=u.id, value={})); db.commit()
        cfg = ME.settings(db); uid = u.id
        assert ME.take(db, u, "erase", cfg, "post")["ref"] is None; db.commit()
        with pytest.raises(Exception) as e: ME.take(db, u, "erase", cfg, "post", 1, 0)
        assert e.value.status_code == 402 and "₹2" in e.value.detail
        with pytest.raises(Exception) as e: ME.take(db, u, "erase", cfg, "post", 1, 200)      # no credits yet
        assert e.value.status_code == 402; db.rollback()
        SC.topup(db, uid, 1000, "ord_magic", 1); db.commit()
        got = ME.take(db, u, "erase", cfg, "post", 3, 550); db.commit(); assert SC.balance(db, uid) ["available"] == 1000 - (200 + 200 + 150)
        ME.give_back(db, uid, got); assert SC.balance(db, uid)["available"] == 1000 and ME._extra(db, uid) == 0      # failed: not charged, not counted
        got = ME.take(db, u, "erase", cfg, "post", 1, 200); db.commit(); ME.done(db, uid, got); db.commit(); b = SC.balance(db, uid)
        assert (b["available"], b["reserved"]) == (800, 0)
        lines[0].price, lines[0].active = 0, False; PB._set_slab(db, "magic.extra_edit_a", None)
        for ns, k in (("magicedit", "sell"), ("magicedit_person", uid), ("magicedit_day", uid)): db.delete(db.get(M.KV, (ns, k)))
        db.commit()

def test_styles_refused_when_off_kept_when_on():
    S = lambda **k: L.Sticker(**{**T, **k})  # noqa: E731
    ok = {"fonts": {"poster"}, "styles": {"glow"}, "blend": True, "icons": True, "own": {"a" * 24}}
    for k in ({"font": "poster"}, {"style": "glow"}, {"color2": "#FF0000"}, {"kind": "icon", "value": "heart"}, {"font": "own:" + "a" * 24}):
        with pytest.raises(Exception): L.check([S(**k)], True)
        x = L.check([S(**k)], True, styled=ok)[0]; assert all(x[a] == b for a, b in k.items())
    for k in ({"font": "retro"}, {"style": "curve"}, {"kind": "icon", "value": "logo"}, {"font": "own:" + "b" * 24}, {"kind": "art", "value": "diya", "font": "poster"}):
        with pytest.raises(Exception): L.check([S(**k)], True, styled=ok)

@pytest.mark.parametrize("k", [{"font": f} for f in TS.FONTS] + [{"style": s} for s in TS.STYLES] + [{"color2": "#E83F9B"}, {"outline": True, "font": "poster"}, {"kind": "icon", "value": "heart"}, {"kind": "art", "value": "diya"}, {"kind": "emoji", "value": "❤️"}])
def test_every_font_style_and_sticker_draws(k):
    img, left = burn(Image.new("RGB", (360, 360), (20, 60, 90)), [natural({**T, "value": "नमस्ते" if k.get("font") == "baloo" else "Hello", **k})])
    assert left == [] and len(set(img.convert("RGB").getdata())) > 5

def test_bake_for_hush_and_ads(client, riya, on, monkeypatch):
    monkeypatch.setitem(BASE["features"], "studioJobs", True); monkeypatch.setitem(BASE["features"], "adworks.studioCreatives", True)
    url = upload(client, riya); layers = [{**T, "font": "poster", "color2": "#FF7A59"}, {"kind": "icon", "value": "star", "x": 0.2, "y": 0.2}]
    r = client.post("/media/magic-edit/bake", headers=riya, json={"url": url, "use": "chat", "layers": layers}); assert r.status_code == 200 and r.json()["skipped"] == [], r.text
    assert pixels(client, riya, r.json()["items"][0]["url"]).size == (400, 300)
    r = client.post("/media/magic-edit/bake", headers=riya, json={"url": url, "use": "ads", "layers": layers, "sizes": ["1:1", "16:9"], "title": "Chai"}); assert r.status_code == 200, r.text
    assert {"Chai 1:1", "Chai 16:9"} <= {x["title"] for x in client.get("/business/studio-creatives", headers=riya).json()["items"]}

def test_own_font(client, riya, admin, on):
    raw = open(TS.font_path("retro"), "rb").read(); send = lambda data=raw, rights="true": client.post("/text-styles/fonts", headers=riya, files={"file": ("f.ttf", data, "font/ttf")}, data={"name": "My font", "rights": rights})  # noqa: E731
    assert send(rights="false").status_code == 400 and send(b"MZ" + raw).status_code == 400 and send(raw[:2000]).status_code == 400
    r = send(); assert r.status_code == 200, r.text
    fid = r.json()["id"]; assert fid in {x["id"] for x in client.get("/text-styles", headers=riya).json()["own"]}
    from fontTools.ttLib import TTFont
    got = client.get(f"/text-styles/fonts/{fid}", headers=admin); f = TTFont(io.BytesIO(got.content)); assert not {"fpgm", "prep", "cvt "} & set(f.keys())
    b = client.post("/media/magic-edit/bake", headers=riya, json={"url": upload(client, riya), "use": "chat", "layers": [{**T, "font": f"own:{fid}"}]}); assert b.status_code == 200, b.text
    assert client.post("/media/magic-edit/bake", headers=admin, json={"url": upload(client, admin), "use": "chat", "layers": [{**T, "font": f"own:{fid}"}]}).status_code == 400      # somebody else's font
    gone = client.delete(f"/admin/text-styles/fonts/{fid}", headers=admin)
    assert gone.status_code == 200 and client.get(f"/text-styles/fonts/{fid}", headers=riya).status_code == 404

def test_admin_turns_a_font_off(client, riya, admin, on):
    assert client.put("/admin/text-styles", headers=admin, json={"off": ["retro", "curve"]}).status_code == 200
    d = client.get("/text-styles", headers=riya).json(); assert "retro" not in {x["id"] for x in d["fonts"]} and "curve" not in {x["id"] for x in d["styles"]}
    assert client.put("/admin/text-styles", headers=admin, json={"off": ["nope"]}).status_code == 400
    assert client.put("/admin/text-styles", headers=admin, json={"off": []}).status_code == 200


@pytest.mark.parametrize("shape", [(1, 4096), (4096, 1), (1, 40), (300, 400)])
@pytest.mark.parametrize("how", ["crop", "blur", "colour"])
def test_a_thin_strip_is_cut_before_it_is_enlarged(shape, how, monkeypatch):
    import cv2, numpy as np
    real = cv2.resize
    def small(img, size, *a, **k): assert size is None or size[0] * size[1] <= 1920 * 1920; return real(img, size, *a, **k)
    monkeypatch.setattr(cv2, "resize", small)
    for W, H in ME.SIZES.values(): assert ME.fit(np.full((*shape, 3), 90, np.uint8), (W, H), how).shape == (H, W, 3)


def _wide_font() -> bytes:
    from fontTools.ttLib import TTFont
    f = TTFont(TS.font_path("retro")); n = f.getBestCmap()[ord("H")]; f["hmtx"][n] = (f["head"].unitsPerEm * 30, 0); b = io.BytesIO(); f.save(b); return b.getvalue()


def test_very_wide_letters_are_refused_and_never_drawn(client, riya, on):
    from fastapi import HTTPException
    from app import layer_export as LE
    raw = _wide_font()
    with pytest.raises(HTTPException) as e: TS.clean(raw)
    assert "too large" in e.value.detail
    t = LE._styled_tile({"value": "H" * 40, "font": "own:x", "_font": raw}); assert t is None or t.width * t.height <= LE.TILE_MAX


def test_a_post_i_cannot_open_is_never_named(client, riya, admin, on):
    url = upload(client, admin, box=(37, 41, 190, 210)); ids = []
    with SessionLocal() as db:
        who = db.get(M.MediaFile, url.split("/")[-1].split(".")[0]).owner_id; me = db.get(M.User, "usr_riya"); f = ME._file(url)
        p = M.Post(author_id=who, kind="photo", text="x", media_url=url, media_kind="image"); db.add(p); db.commit(); ids.append(p.id)
        try:
            assert ME._theirs(db, me, f) == db.get(M.User, who).handle
            for k, v, back in (("hidden", True, False), ("publish_at", M.now_ms() + 10**7, None), ("audience", "quiet", "public"), ("audience", "circle", "public")):
                setattr(p, k, v); db.commit(); assert ME._theirs(db, me, f) is None, k; setattr(p, k, back); db.commit()
        finally: db.delete(p); db.commit()


@pytest.mark.parametrize("fill", ["crop", "blur", "colour"])
def test_a_thin_video_is_cut_before_it_is_enlarged(fill, tmp_path, monkeypatch):
    import subprocess
    from app import magic_video as MV, render
    if not render.FFMPEG: pytest.skip("no ffmpeg here")
    src, out = str(tmp_path / "in.mp4"), str(tmp_path / "out.mp4")
    subprocess.run([render.FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=640x16:d=0.2", "-pix_fmt", "yuv420p", src], check=True, timeout=60)
    ran = []; real = subprocess.run
    monkeypatch.setattr(MV.subprocess, "run", lambda c, *a, **k: (ran.append(" ".join(c)), real(c, *a, **k))[1])
    MV.size(src, out, {"size": "9:16", "fill": fill, "colour": "#102030"})
    assert "force_original_aspect_ratio=increase" not in ran[0] and MV.probe(out)[:2] == ME.SIZES["9:16"]
