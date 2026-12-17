"""The 3D story (owner's yes 16 Dec 2026): OFF, no model, only one's own files, the admin decides every part, and an invitation that can be ended."""
import base64, io, re
import pytest
from PIL import Image
from app import models as M
from app import story3d as X
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal

S = {"design": "temple", "hour": "day", "pattern": "Kolam", "letters": "classic", "shape": "story", "title": "Arjun & Meera", "line": "invite you", "day": "2027-02-12", "time": "19:30", "place": "Madurai", "photos": []}
A = "/maker/story/3d"

@pytest.fixture()
def on(monkeypatch):
    for k in ("storyMaker", "story3d", "story3dInvite"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()

def _file(fid: str, uid: str = "usr_riya", kind: str = "image", public: bool = False):
    with SessionLocal() as db:
        db.add(M.MediaFile(id=fid, owner_id=uid, kind=kind, mime="image/png" if kind == "image" else "video/mp4", size=10, public=public, scan_status="clean")); db.commit()
    return f"/media/{fid}.{'png' if kind == 'image' else 'mp4'}"

def _rules(client, admin, **p):
    r = client.get("/admin/story3d", headers=admin).json()["rules"]; d = {k: {"on": v["on"], "who": v["for"]} for k, v in r["designs"].items()}
    for k, v in p.pop("designs", {}).items(): d[k] = v
    return client.put("/admin/story3d", headers=admin, json={**r, "designs": d, **p})

def _keep(client, h, **p): return client.post(A + "/items", headers=h, json={"story": {**S, **p.pop("story", {})}, **p})


def test_off_by_default(client, riya, admin):
    assert not BASE["features"]["story3d"] and not BASE["features"]["story3dInvite"]
    assert client.get(A, headers=riya).json() == {"on": False} and client.get(A).status_code == 401
    assert _keep(client, riya).status_code == 404 and client.put("/me/story3d", headers=riya, json={"show": True, "move": True, "sound": False}).status_code == 404
    assert client.post("/maker/story/flight/part", headers=riya, json={"scene": {"design": "temple", "shape": "story"}, "id": "a" * 16, "at": 0, "frames": ["x"]}).status_code == 404
    assert client.get("/admin/story3d", headers=riya).status_code in (401, 403)


def test_the_admin_decides_every_part(client, riya, admin, on):
    s = client.get(A, headers=riya).json(); assert s["on"] and len(s["designs"]) == 12 and s["needs"] == [] and s["places"]["admin"] is False
    r = _rules(client, admin, designs={"temple": {"on": False, "who": "free"}, "palace": {"on": True, "who": "plan"}}, needs=["photo"], parts={**dict.fromkeys(X.PARTS, True), "video": False}); assert r.status_code == 200, r.text
    s = client.get(A, headers=riya).json(); d = {x["id"]: x for x in s["designs"]}; assert "temple" not in d and d["palace"]["may"] is False and s["parts"]["video"] is False and s["needs"] == ["photo"]
    assert _keep(client, riya).status_code == 422 and _keep(client, riya, story={"design": "palace"}).status_code == 403
    assert _keep(client, riya, story={"design": "beach"}).status_code == 200      # only the words: what is missing may wait
    assert _keep(client, riya, story={"design": "beach"}, url=_file("s3dpic01"), kind="image").status_code == 422
    assert client.post("/maker/story/flight/part", headers=riya, json={"scene": {"design": "beach", "shape": "story"}, "id": "a" * 16, "at": 0, "frames": ["x"]}).status_code == 404
    assert client.put("/admin/story3d", headers=admin, json={**client.get("/admin/story3d", headers=admin).json()["rules"], "designs": {}}).status_code == 422
    me = {"show": True, "move": False, "sound": False}; assert client.put("/me/story3d", headers=riya, json=me).json() == me and client.get(A, headers=riya).json()["me"] == me


def test_only_ones_own_files_and_stories(client, riya, admin, on):
    theirs = _file("s3dpic02", "usr_admin")
    assert _keep(client, riya, url=theirs, kind="image").status_code == 404 and _keep(client, riya, story={"photos": [{"url": theirs, "w": 10, "h": 10}]}).status_code == 404
    assert _keep(client, riya, url=_file("s3dpic03"), kind="video").status_code == 422 and _keep(client, riya, story={"day": "2027-02-30"}).status_code == 422 and _keep(client, riya, story={"title": "  "}).status_code == 422
    i = _keep(client, riya, url="/media/s3dpic03.png", kind="image").json(); assert i["show"].startswith("/media/s3dpic03")
    for m, p in (("delete", ""), ("get", "/answers"), ("delete", "/invite")): assert getattr(client, m)(f"{A}/items/{i['id']}{p}", headers=admin).status_code == 404
    assert _keep(client, admin, id=i["id"]).status_code == 404 and client.get(A, headers=admin).json()["items"] == []


def test_an_invitation_lives_and_ends(client, riya, admin, on):
    i = _keep(client, riya, url=_file("s3dpic04"), kind="image", story={"title": "Arjun <b> & Meera"}).json(); p = f"{A}/items/{i['id']}"
    r = client.post(p + "/invite", headers=riya, json={"days": 365, "reply": True}); assert r.status_code == 200, r.text
    way = "/_site" + r.json()["invite"]["path"]; assert r.json()["invite"]["until"] <= M.now_ms() + 60 * X.DAY      # the admin's longest life
    g = client.get(way); assert g.status_code == 200 and "Arjun &lt;b&gt;" in g.text and "<b> &" not in g.text and g.headers["cache-control"] == "no-store" and "noindex" in g.headers["x-robots-tag"]
    assert re.search(r'src="/media/s3dpic04\.png\?exp=\d+&amp;sig=', g.text)
    with SessionLocal() as db: assert db.get(M.MediaFile, "s3dpic04").public is False      # the file itself stays private
    assert client.get("/_site/invitation/" + "x" * 24).status_code == 404
    for n, y in ((3, "1"), (2, "1")): assert client.post(way + "/reply", data={"name": "Asha", "n": n, "yes": y}).status_code == 200
    assert client.post(way + "/reply", data={"name": " ", "n": 1, "yes": "1"}).status_code == 422 and client.post(way + "/reply", data={"name": "Ravi", "n": 1, "yes": "0"}).status_code == 200
    a = client.get(p + "/answers", headers=riya).json(); assert (a["yes"], a["no"], a["people"]) == (1, 1, 2)      # the same name again changes the answer
    assert client.post(way + "/report").status_code == 200 and client.get(way).status_code == 200
    assert _rules(client, admin, reports=1).status_code == 200; v = client.get("/admin/story3d", headers=admin).json()["reports"]; assert len(v) == 1 and v[0]["hidden"] and client.get(way).status_code == 404
    assert client.post(f"/admin/story3d/reports/{v[0]['id']}", headers=admin, json={"fine": True}).json()["reports"] == [] and client.get(way).status_code == 200
    assert _keep(client, riya, id=i["id"], story={"title": "Something else"}).status_code == 200 and client.get(way).status_code == 404      # changed after it was found fine: hidden again until a person looks
    h = client.get("/admin/story3d", headers=admin).json()["reports"][0]["id"]
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); was = u.role; u.role = "super_admin"; db.commit()
    assert client.post(f"/admin/story3d/reports/{h}", headers=riya, json={"fine": True}).status_code == 403      # nobody decides about their own invitation
    with SessionLocal() as db: db.get(M.User, "usr_riya").role = was; db.commit()
    client.post(f"/admin/story3d/reports/{h}", headers=admin, json={"fine": False})
    assert client.get(way).status_code == 404 and client.get(A, headers=riya).json()["items"][0]["invite"]["stopped"] is True
    way2 = "/_site" + client.post(p + "/invite", headers=riya, json={"days": 5, "reply": False}).json()["invite"]["path"]; assert client.get(way2).status_code == 200 and client.post(way2 + "/reply", data={"name": "A", "n": 1, "yes": "1"}).status_code == 404
    with SessionLocal() as db: assert X.sweep(db, M.now_ms() + 6 * X.DAY) == 1
    assert client.get(way2).status_code == 404 and client.get(A, headers=riya).json()["items"][0]["invite"] is None


def test_nothing_is_shown_while_its_owner_is_leaving(client, riya, on):
    i = _keep(client, riya, url=_file("s3dpic06"), kind="image").json(); way = "/_site" + client.post(f"{A}/items/{i['id']}/invite", headers=riya, json={"days": 5}).json()["invite"]["path"]; assert client.get(way).status_code == 200
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); old = dict(u.settings or {}); u.settings = {**old, "deletedAt": M.now_ms()}; db.commit()
    assert client.get(way).status_code == 404
    with SessionLocal() as db: db.get(M.User, "usr_riya").settings = old; db.commit()
    assert client.get(way).status_code == 200


def test_a_person_leaves_and_nothing_stays(client, riya, on):
    i = _keep(client, riya, url=_file("s3dpic05"), kind="image").json(); way = "/_site" + client.post(f"{A}/items/{i['id']}/invite", headers=riya, json={"days": 5}).json()["invite"]["path"]
    client.post(way + "/reply", data={"name": "Asha", "n": 1, "yes": "1"}); client.post(way + "/report"); client.put("/me/story3d", headers=riya, json={"show": True, "move": True, "sound": True})
    with SessionLocal() as db:
        X.erase(db, "usr_riya"); db.commit()
        from sqlalchemy import select
        assert list(db.scalars(select(M.KV).where(M.KV.ns.in_((X.NS, X.CARD, X.REPLY, X.REPORT, X.ME))))) == []
    assert client.get(way).status_code == 404


def test_staff_find_their_own_in_make_and_send(client, admin, on):
    r = _keep(client, admin, url=_file("s3dpic06", "usr_admin"), kind="image"); assert r.status_code == 200, r.text
    assert client.get("/admin/make/library?kind=image", headers=admin).json()["items"][0]["title"] == S["title"] and client.get("/admin/make/library?kind=video", headers=admin).json()["items"] == []


def _pic(fmt, size, c): b = io.BytesIO(); Image.new("RGBA" if fmt == "PNG" else "RGB", size, c).save(b, fmt); return base64.b64encode(b.getvalue()).decode()

@pytest.mark.parametrize("shape,frame", [("store", (1080, 432)), ("story", (540, 960))])
def test_a_video_in_the_shape_chosen(client, riya, admin, on, monkeypatch, tmp_path, shape, frame):
    from app import city3d as C
    from app.render import FFMPEG
    if not FFMPEG: pytest.skip("no ffmpeg here")
    (tmp_path / "media").mkdir(); monkeypatch.setattr(C, "_media", lambda: str(tmp_path / "media")); _rules(client, admin, perDay=1); sc = {"scene": {"design": "temple", "shape": shape}, "id": "ab" * 10}; size = X.SHAPES[shape]
    for at in range(0, 60, 20): r = client.post("/maker/story/flight/part", headers=riya, json={**sc, "at": at, "frames": [_pic("JPEG", frame, (200, at, 90))] * 20}); assert r.status_code == 200, r.text
    r = client.post("/maker/story/flight/finish", headers=riya, json={**sc, "count": 60, "words": [{"png": _pic("PNG", size, (0, 0, 0, 0)), "start": 0.2, "end": 4}]}); assert r.status_code == 200, r.text
    mp4 = base64.b64decode(r.json()["mp4"]); assert mp4[4:8] == b"ftyp" and r.json()["left"] == 0 and client.get(A, headers=riya).json()["film"]["left"] == 0
    import subprocess
    (tmp_path / "v.mp4").write_bytes(mp4); out = subprocess.run([FFMPEG, "-i", str(tmp_path / "v.mp4")], capture_output=True, text=True).stderr; assert re.search(rf"\b{size[0]}x{size[1]}\b", out), out[-400:]
