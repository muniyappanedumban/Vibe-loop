"""Owner 16 Dec, yes to the features page: scan a paper, moving photos, share a Story that mentions you, "Add yours". All OFF by default."""
import io, shutil, subprocess
import numpy as np, pytest
from app import models as M, photo_paper_extras as X
from app.db import SessionLocal
from tests.conftest import login
from tests.test_chat_story_extras import friends, them
from tests.test_social_extras import on, uid  # noqa: F401

pytestmark = pytest.mark.usefixtures("dated")
KEYS = ("paperScan", "movingPhotos", "storyMentionShare", "storyAddYours")
ff = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg is needed")


def paper(words=True):
    """A dark table with a tilted white sheet on it, in yellow light."""
    import cv2
    img = np.full((1200, 900, 3), (40, 45, 50), np.uint8); q = np.array([[150, 200], [700, 120], [800, 980], [220, 1060]], np.int32)
    cv2.fillPoly(img, [q], (190, 225, 235))
    if words: cv2.putText(img, "TOTAL 130", (270, 600), cv2.FONT_HERSHEY_SIMPLEX, 2, (30, 30, 30), 6)
    return img

def put(client, h, img=None, name="bill.jpg", data=None, mime="image/jpeg"):
    import cv2
    r = client.post("/media", headers=h, files={"file": (name, data or cv2.imencode(".jpg", img)[1].tobytes(), mime)}); assert r.status_code == 200, r.text; return r.json()["url"]


def test_everything_is_off(client, riya):
    from app.config_resolver import BASE
    assert not any(BASE["features"][k] for k in KEYS)
    for p, j in (("/paper/page", {"url": "/media/a.jpg"}), ("/paper/pdf", {"pages": ["/media/a.jpg"]}), ("/media/moving", {"photo": "/media/a.jpg", "film": "/media/b.mp4"})): assert client.post(p, headers=riya, json=j).status_code == 404, p
    assert client.get("/media/moving/a.jpg", headers=riya).status_code == 404


def test_the_paper_is_found_and_made_flat():
    q = X.corners(paper()); want = np.array([[150, 200], [700, 120], [800, 980], [220, 1060]])
    assert q is not None and np.abs(q - want).max() < 25
    out, found = X.flat(paper(), "bw"); assert found and out[5:40, 5:40].mean() > 235 and out.min() < 60      # white paper, dark words, no table left
    out, found = X.flat(np.full((500, 500, 3), 120, np.uint8), "photo"); assert not found and out.shape[:2] == (500, 500)      # nothing to find: the whole photo


def test_pages_become_one_pdf_and_nothing_else_stays(client, riya, on):  # noqa: F811
    on("paperScan"); shots = [put(client, riya, paper()), put(client, riya, paper(False))]; one = them(client, 1)
    assert client.post("/paper/page", headers=one, json={"url": shots[0]}).status_code == 404                  # somebody else's photo
    got = [client.post("/paper/page", headers=riya, json={"url": s, "look": k}).json() for s, k in zip(shots, ("bw", "colour"))]
    assert all(g["found"] for g in got) and client.get(got[0]["view"]).status_code == 200
    assert client.post("/paper/pdf", headers=riya, json={"pages": [shots[0]]}).status_code == 400               # a photo that was never scanned
    assert client.post("/paper/pdf", headers=riya, json={"pages": [got[0]["url"]] * 21}).status_code == 400      # the admin's most pages
    r = client.post("/paper/pdf", headers=riya, json={"pages": [g["url"] for g in got], "name": "Bill / May", "photos": shots}); assert r.status_code == 200, r.text
    d = r.json(); assert d["name"] == "Bill  May.pdf" and d["pages"] == 2
    body = client.get(d["url"], headers=riya).content; assert body[:5] == b"%PDF-" and body.count(b"/Type /Page\n") == 2 or body.count(b"/MediaBox") == 2
    with SessionLocal() as db: assert not any(db.get(M.MediaFile, x.split("/")[-1].split(".")[0]) for x in (*shots, *(g["url"] for g in got)))
    me = uid(client, riya); friends(me, "u1"); c = client.post("/conv", headers=riya, json={"members": ["u1"]}).json()["id"]
    m = client.post(f"/conv/{c}/messages", headers=riya, json={"text": "", "kind": "file", "attachment": {"url": d["url"]}}); assert m.status_code == 200, m.text
    assert client.get(d["url"], headers=one).status_code == 200 and client.get(d["url"], headers=them(client, 2)).status_code == 404


def film(tmp_path, sec=4):
    p = tmp_path / "f.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc=s=320x240:d={sec}", "-f", "lavfi", "-i", f"sine=d={sec}", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(p)], check=True); return p.read_bytes()

@ff
def test_a_photo_that_moves(client, riya, on, tmp_path):  # noqa: F811
    on("movingPhotos"); raw = film(tmp_path); me = uid(client, riya); friends(me, "u1"); one, two = them(client, 1), them(client, 2)
    go = lambda s: client.post("/media/moving", headers=riya, json={"photo": put(client, riya, paper()), "film": put(client, riya, data=raw, name="f.mp4", mime="video/mp4"), "sound": s})
    r = go(False); assert r.status_code == 200, r.text
    url = r.json()["url"]; name = url.split("/")[-1]; assert name.startswith("mv") and client.get(url, headers=riya).status_code == 200
    get = lambda h: client.get(f"/media/moving/{name}", headers=h)
    f = get(riya).json(); assert 2.5 < f["sec"] <= 3.2 and client.get(f["url"]).status_code == 200
    (tmp_path / "o.mp4").write_bytes(client.get(f["url"]).content); kinds = lambda p: subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(p)], capture_output=True, text=True).stdout.split()
    assert kinds(tmp_path / "o.mp4") == ["video"]
    assert get(one).status_code == 404                                                                          # she may not open the photo yet
    c = client.post("/conv", headers=riya, json={"members": ["u1"]}).json()["id"]
    assert client.post(f"/conv/{c}/messages", headers=riya, json={"text": "", "kind": "file", "attachment": {"url": url}}).status_code == 200
    assert get(one).status_code == 200 and get(two).status_code == 404
    assert client.get(f"/media/{f['url'].split('/')[-1].split('?')[0]}", headers=one).status_code == 404          # the film by its own name opens nothing
    g = go(True).json()["url"].split("/")[-1]; (tmp_path / "s.mp4").write_bytes(client.get(client.get(f"/media/moving/{g}", headers=riya).json()["url"]).content); assert set(kinds(tmp_path / "s.mp4")) == {"video", "audio"}
    with SessionLocal() as db:
        db.delete(db.get(M.MediaFile, g.split(".")[0])); db.commit(); assert X.purge(db) == 1
        assert db.get(M.MediaFile, g.split(".")[0] + "f") is None and db.get(M.MediaFile, name.split(".")[0] + "f")


def story(client, h, **kw):
    r = client.post("/sparks", headers=h, json={"text": "Your morning chai", "hours": 24, **kw}); assert r.status_code == 200, r.text; return r.json()["id"]

def test_a_story_that_mentions_me(client, riya, on):  # noqa: F811
    on("blinkReposts", "blinkStickers"); me = uid(client, riya); friends(me, "u1"); one, two = them(client, 1), them(client, 2); s = story(client, riya)
    r = client.post(f"/sparks/{s}/stickers", headers=riya, json={"kind": "mention", "handle": client.get("/me", headers=one).json()["handle"]}); assert r.status_code == 200, r.text
    info = lambda h: client.get(f"/sparks/{s}/repost-info", headers=h).json()
    assert info(one)["mentioned"] is False; on("blinkReposts", "blinkStickers", "storyMentionShare")
    assert info(one) == {"canRepost": True, "mentioned": True} and info(two)["mentioned"] is False and info(riya)["mentioned"] is False


def test_add_yours(client, riya, admin, on):  # noqa: F811
    on("blinkChains", "storyAddYours"); me = uid(client, riya)
    with SessionLocal() as db: u = db.get(M.User, me); was = dict(u.profile or {}); u.profile = {**was, "teen": True}; db.commit()
    assert client.post("/sparks", headers=riya, json={"text": "x", "hours": 24, "chainOpen": True}).status_code == 403 and story(client, riya)
    with SessionLocal() as db: u = db.get(M.User, me); u.profile = {**was, "dob": "1995-05-05"}; db.commit()
    s = story(client, riya, chainOpen=True); friends(me, "u1"); one = them(client, 1); story(client, one, chainOf=s); story(client, one, chainOf=s)
    c = client.get(f"/chains/{s}", headers=one).json(); assert c["people"] == 2 and len(c["frames"]) == 3 and c["open"]
    assert client.get("/admin/chains", headers=riya).status_code == 403
    row = next(x for x in client.get("/admin/chains", headers=admin).json()["items"] if x["id"] == s); assert row["answers"] == 2 and row["text"] == "Your morning chai"
    assert client.post(f"/admin/chains/{s}/end", headers=admin).status_code == 200
    assert client.get(f"/chains/{s}", headers=one).json()["open"] is False and client.post("/sparks", headers=one, json={"text": "late", "hours": 24, "chainOf": s}).status_code == 403
