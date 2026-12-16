"""Studio tools, 16 Dec: video colour with an own look, split for Moods, change or shrink a file. OFF; own media only; real files where the engine is here."""
import base64, io, os, subprocess
import pytest
from app import models as M, studio_ffmpeg as SF, studio_jobs as SJ
from app.config_resolver import BASE
from app.db import SessionLocal
from app.studio_more import cube_text, read_cube
from tests.test_studio_jobs import fresh, media, on  # noqa: F401
from tests.test_studio_ffmpeg import FF, clip

CUBE = lambda n=2, f=lambda r, g, b: (r, g, b): f"TITLE \"x\"\nLUT_3D_SIZE {n}\n" + "\n".join("%f %f %f" % f(r / (n - 1), g / (n - 1), b / (n - 1)) for b in range(n) for g in range(n) for r in range(n))

def test_off(client, riya, monkeypatch):
    on(monkeypatch); v = media(); post = lambda **b: client.post("/studio/jobs", headers=riya, json=b).status_code
    for k in ("videoColour", "moodSplit", "fileChange"): assert BASE["features"][k] is False
    assert post(type="colour", src=v, temp=10, quality="720p", format="mp4") == 404 and post(type="gif", src=v, start=0, end=3) == 404 and post(type="cut_video", src=v, cut="split", every=30) == 404
    assert client.get("/studio/looks", headers=riya).status_code == 404 and not {"colour", "gif", "shrink", "photo_change", "photos_pdf"} & set(client.get("/studio/tools", headers=riya).json()["tools"])

def test_look_file():
    n, a = read_cube(CUBE(3)); assert n == 3 and a[6:9].tolist() == [1, 0, 0]      # red runs fastest
    n, a = read_cube(CUBE(33)); assert n == 25 and len(a) == 3 * 25 ** 3 and all(abs(a[3 * i] - i / 24) < 1e-4 and abs(a[3 * i * 625 + 2] - i / 24) < 1e-4 for i in range(25))      # made smaller, the same colours
    for bad in ("hello", "LUT_3D_SIZE 2\n0 0 0", "LUT_1D_SIZE 2\n0 0 0\n1 1 1", "LUT_3D_SIZE 99\n", CUBE(2) + "\n0 0 0", CUBE(2).replace("1.000000", "nan"), "DOMAIN_MAX 2 2 2\n" + CUBE(2)):
        with pytest.raises(ValueError): read_cube(bad)

def test_looks_are_the_persons_own(client, riya, admin, monkeypatch):
    on(monkeypatch, "videoColour"); L = "/studio/looks"; r = client.post(L, headers=riya, json={"name": "Warm film.cube", "text": CUBE(4)}).json(); assert r["name"] == "Warm film"
    assert client.get(L, headers=admin).json()["items"] == [] and client.post(L, headers=riya, json={"name": "x", "text": "not a look file at all"}).status_code == 422
    v = media(); assert client.post("/studio/jobs", headers=riya, json={"type": "colour", "src": v, "quality": "720p", "format": "mp4"}).status_code == 400      # nothing changed
    assert client.post("/studio/jobs", headers=admin, json={"type": "colour", "src": media("usr_admin"), "quality": "720p", "format": "mp4", "look": r["id"]}).status_code == 404
    gone = client.delete(f"{L}/{r['id']}", headers=riya); assert gone.status_code == 200 and client.get(L, headers=riya).json()["items"] == []

def test_split_for_moods(client, riya, monkeypatch):
    on(monkeypatch, "moodSplit"); go = lambda v, e: client.post("/studio/jobs", headers=riya, json={"type": "cut_video", "src": v, "cut": "split", "every": e}); v = media(sec=75.4)
    assert client.get("/studio/tools", headers=riya).json()["tools"]["cut_video"]["every"] == [15, 30, 60, 90]
    assert go(v, 30).status_code == 200; rows = sorted((r for r in client.get("/studio/jobs", headers=riya).json()["items"] if r["parts"] == 3), key=lambda r: r["part"]); assert [r["part"] for r in rows] == [1, 2, 3]
    with SessionLocal() as db: p = [db.get(M.KV, ("studiojob", r["id"])).value["params"] for r in rows]
    assert [(x["start"], x["end"]) for x in p] == [(0, 30), (30, 60), (60, 75.4)]
    assert go(v, 90).status_code == 400 and go(media(sec=1000), 15).status_code == 400 and go(v, 20).status_code == 422
    assert go(media(sec=30.5), 15).status_code == 200      # 30.5 s: two parts, the half second goes with the last

def test_photos_are_the_persons_own(client, riya, monkeypatch):
    on(monkeypatch, "fileChange"); mine, other, video = media(kind="image", ext="jpg"), media("u1", kind="image", ext="jpg"), media(); post = lambda **b: client.post("/studio/jobs", headers=riya, json=b).status_code
    assert post(type="photo_change", src=other, format="png", size="big") == 404 and post(type="photo_change", src=video, format="png", size="big") == 404 and post(type="photo_change", src=mine, format="bmp", size="big") == 400 and post(type="photo_change", src=mine, format="jpg") == 400
    assert post(type="photos_pdf", srcs=[mine, other]) == 404 and post(type="photos_pdf", srcs=[]) == 400 and post(type="photos_pdf", srcs=[mine] * 21) == 422 and post(type="photos_pdf", srcs=["/media/../x.jpg"]) == 400
    assert post(type="gif", src=video, start=0, end=40) == 400 and post(type="photos_pdf", srcs=[mine, mine]) == 200

def photo(w=3000, h=1500, colour=(200, 40, 40)):
    from PIL import Image
    from app.render import media_dir
    mid = M.nid("m")[:20].replace("_", ""); path = os.path.join(media_dir(), f"{mid}.jpg"); Image.new("RGB", (w, h), colour).save(path)
    with SessionLocal() as db: db.add(M.MediaFile(id=mid, owner_id="usr_riya", mime="image/jpeg", size=os.path.getsize(path), kind="image", public=False, scan_status="clean")); db.commit()
    return f"/media/{mid}.jpg"

@pytest.mark.skipif(not os.path.isfile(FF), reason="no FFmpeg binary here")
def test_the_real_files(client, riya, monkeypatch):
    from PIL import Image
    from app.render import media_dir
    on(monkeypatch, "videoColour", "fileChange"); monkeypatch.setenv("STUDIO_FFMPEG", FF); SF.encoders.cache_clear(); monkeypatch.setitem(BASE, "exports", {"hdPaid": False, "uhdPaid": False})
    job = lambda t, src=None, **p: {"id": "x", "owner": "usr_riya", "type": t, "src": src, "params": p, "at": M.now_ms(), "watermark": {"mark": "none"}}; path = lambda r: os.path.join(media_dir(), r["out"][7:])
    v = clip(4); lid = client.post("/studio/looks", headers=riya, json={"name": "Red", "text": CUBE(2, lambda r, g, b: (1, 0, 0))}).json()["id"]
    seen = lambda **b: Image.open(io.BytesIO(base64.b64decode(client.post("/studio/colour/preview", headers=riya, json={"src": v, "at": 1, **b}).json()["jpg"]))).convert("RGB").resize((1, 1)).getpixel((0, 0))
    plain, warm, cold, pink, red, half = seen(), seen(temp=80), seen(temp=-80), seen(tint=90), seen(look=lid), seen(look=lid, strength=50)
    assert warm[2] < plain[2] and cold[0] < plain[0] and pink[1] < plain[1] and red[0] > 230 and red[1] < 30 and plain[0] < half[0] < red[0]
    r = SF.run(job("colour", v, format="mp4", quality="720p", look=lid, strength=100)); out = subprocess.run([FF, "-y", "-v", "error", "-ss", "1", "-i", path(r), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout; assert out[0] > 220 and out[1] < 40
    g = SF.run(job("gif", v, start=0.0, end=2.0)); assert g["out"].endswith(".gif")
    with Image.open(path(g)) as i: assert i.is_animated and i.size[0] <= 480 and 15 <= i.n_frames <= 21
    was = os.path.getsize(os.path.join(media_dir(), v[7:])); small = SF.run(job("shrink", v, format="mp4", quality="480p")); assert small["size"] < was
    p = photo(); s = SF.run(job("photo_change", p, format="webp", size="small"))
    with Image.open(path(s)) as i: assert i.format == "WEBP" and i.size == (1280, 640)
    d = SF.run(job("photos_pdf", None, srcs=[p, photo(800, 1600)])); raw = open(path(d), "rb").read(); assert raw.startswith(b"%PDF") and raw.count(b"/Type /Page\n") == 2
    with SessionLocal() as db: mf = db.get(M.MediaFile, d["out"][7:].split(".")[0]); assert (mf.kind, mf.mime, mf.owner_id) == ("file", "application/pdf", "usr_riya")
