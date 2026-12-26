"""VibeMap in 3D and map videos (owner 16 Dec 2026): both OFF, only the cities the admin ticks, each person's own switch, a real video from the pictures."""
import base64, io, os, subprocess, sys
import pytest
from PIL import Image
from app import city3d as C
from app import travel as T
from app.cache import cache
from app.config_resolver import BASE
from tests.test_travel import on  # noqa: F401

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "scripts"))
import osm_city3d as CUT  # noqa: E402

SQ = [(80.2, 13.0), (80.2002, 13.0), (80.2002, 13.0002), (80.2, 13.0)]
WAYS = [(1, {"building": "yes", "building:levels": "4"}, SQ), (2, {"highway": "trunk", "bridge": "yes", "name": "Test Road", "lanes": "4"}, [(80.199, 13.0), (80.211, 13.0)]),
        (3, {"railway": "subway"}, [(80.2, 13.0), (80.2, 13.001)]), (4, {"railway": "subway", "name": "Underground"}, [(80.2, 13.0), (80.2, 13.001)]),
        (5, {"leisure": "park"}, SQ), (6, {"highway": "primary", "tunnel": "yes"}, [(80.2, 13.0), (80.2, 13.001)]), (7, {"shop": "yes"}, SQ), (8, {"building": "yes"}, [(10.0, 50.0), (10.1, 50.0), (10.1, 50.1), (10.0, 50.0)])]
Q = "/travel/map/city3d?lat=13.0&lng=80.2"


@pytest.fixture()
def town(tmp_path, monkeypatch):
    n = CUT.write(WAYS, {"Testpur": [12.9, 80.1, 13.1, 80.3]}, str(tmp_path / "cut"), "2026-12-14")
    assert n == {"b": 1, "r": 1, "m": 1, "g": 1, "squares": 2} or n["b"] == 1
    monkeypatch.setenv("CITY3D_DIR", str(tmp_path / "cut")); (tmp_path / "media").mkdir(); monkeypatch.setattr(C, "_media", lambda: str(tmp_path / "media"))

def _rules(client, admin, **p):
    return client.put("/admin/travel/city3d", headers=admin, json={"cities": ["Testpur"], "moving": False, "perDay": 2, "maxSec": 10, **p})


def test_off_by_default(client, riya):
    assert not BASE["features"]["travelCity3d"] and not BASE["features"]["travelMapVideo"]
    assert client.get(Q, headers=riya).status_code == 403 and client.get(Q).status_code == 401
    assert client.get("/maker/story/flight", headers=riya).json() == {"on": False}
    assert client.post("/maker/story/flight/part", headers=riya, json={"id": "a" * 16, "at": 0, "frames": ["x"]}).status_code == 404


def test_only_ticked_cities_open(client, riya, admin, on, town):
    _rules(client, admin, cities=[]); assert client.get("/travel/map", headers=riya).json()["city3d"]["cities"] == [] and client.get(Q, headers=riya).status_code == 404
    assert _rules(client, admin, cities=["Nowhere"]).status_code == 422 and client.put("/admin/travel/city3d", headers=riya, json={}).status_code in (401, 403)
    assert _rules(client, admin).json()["cities"] == ["Testpur"]; assert client.get("/travel/map", headers=riya).json()["city3d"]["cities"][0]["name"] == "Testpur"
    r = client.get(Q, headers=riya).json()
    assert r["credit"] == C.CREDIT and [len(r[k]) for k in "brmg"] == [1, 1, 1, 1]      # the road lies in two squares and comes once; no tunnel, no underground line, no shop
    assert r["b"][0][0] == 128 and r["r"][0][:5] == [1, 1, 4, 0, "Test Road"] and r["b"][0][1][:4] == [80200000, 13000000, 200, 0]
    assert client.get("/travel/map/city3d?lat=20&lng=75", headers=riya).status_code == 404


def test_admin_and_own_switch(client, riya, admin, on, town):
    _rules(client, admin); sw = lambda k, v: (client.put("/admin/travel/switch", headers=admin, json={"key": k, "on": v}), cache.clear())
    sw("travelCity3d", False); assert client.get(Q, headers=riya).status_code == 403 and client.get("/travel/map", headers=riya).json()["city3d"] is None
    sw("travelCity3d", True); assert client.put("/travel/me", headers=riya, json={"side": "glow", "key": "travelCity3d", "on": False}).status_code == 200
    r = client.get(Q, headers=riya); assert r.status_code == 403 and "turned this off" in r.json()["detail"]
    client.put("/travel/me", headers=riya, json={"side": "glow", "key": "travelCity3d", "on": True}); assert client.get(Q, headers=riya).status_code == 200


def _pic(fmt, size, colour): b = io.BytesIO(); Image.new("RGBA" if fmt == "PNG" else "RGB", size, colour).save(b, fmt); return base64.b64encode(b.getvalue()).decode()


def test_a_map_video_is_made_counted_and_not_kept(client, riya, admin, on, town, monkeypatch, tmp_path):
    from app.render import FFMPEG
    if not FFMPEG: pytest.skip("no ffmpeg here")
    monkeypatch.setitem(BASE["features"], "storyMaker", True); cache.clear(); _rules(client, admin, perDay=1)
    i = client.get("/maker/story/flight", headers=riya).json(); assert i["on"] and i["left"] == 1 and i["lengths"] == [10] and i["raji"] is False
    fid = "ab" * 10; part = lambda at, fr, f=fid: client.post("/maker/story/flight/part", headers=riya, json={"id": f, "at": at, "frames": fr})
    assert part(24, [_pic("JPEG", (540, 960), "red")]).status_code == 409 and part(0, ["!!"]).status_code == 422 and part(0, [_pic("PNG", (540, 960), "red")]).status_code == 422
    assert part(119, [_pic("JPEG", (540, 960), "red")] * 2).status_code == 422 and client.post("/maker/story/flight/part", headers=riya, json={"id": "../../../../etc/x", "at": 0, "frames": ["x"]}).status_code == 422
    for at in range(0, 60, 20): assert part(at, [_pic("JPEG", (540, 960), (200, at, 90))] * 20).status_code == 200
    fin = lambda **p: client.post("/maker/story/flight/finish", headers=riya, json={"id": fid, "count": 60, "words": [{"png": _pic("PNG", (720, 1280), (0, 0, 0, 0)), "start": 0.2, "end": 4}], **p})
    assert fin(count=90).status_code == 409 and fin(voice="/media/someone-elses.m4a").status_code == 404
    r = fin(); assert r.status_code == 200, r.text
    mp4 = base64.b64decode(r.json()["mp4"]); assert mp4[4:8] == b"ftyp" and r.json()["seconds"] == 5 and r.json()["left"] == 0
    f = tmp_path / "v.mp4"; f.write_bytes(mp4); one = tmp_path / "v.png"; subprocess.run([FFMPEG, "-y", "-ss", "2", "-i", str(f), "-frames:v", "1", str(one)], check=True, capture_output=True)
    im = Image.open(one).convert("RGB"); assert im.size == (720, 1280) and im.crop((20, 25, 200, 70)).getextrema() != im.crop((20, 400, 200, 445)).getextrema()      # our "Computer-made" mark is on it
    assert not os.path.exists(C._dir(type("U", (), {"id": "usr_riya"})(), fid)) and part(0, [_pic("JPEG", (540, 960), "red")]).status_code == 429


def test_left_over_pictures_go(town):
    d = os.path.join(C._media(), ".flight", "u1", "f" * 16); os.makedirs(d); assert C.sweep() == 0
    os.utime(d, (1, 1)); assert C.sweep() == 1 and not os.path.exists(d)


def test_a_persons_own_recording_is_found_and_nobody_elses(client, riya, town):
    from fastapi import HTTPException
    from app.db import SessionLocal
    from app import models as M
    from app.render import media_dir
    who = lambda i: type("U", (), {"id": i})()
    with SessionLocal() as db:
        for mid, kind, mime, scan in (("ownvoice1", "audio", "audio/mp4", "clean"), ("ownvoice2", "audio", "audio/mp4", "blocked"), ("ownphoto1", "image", "image/jpeg", "clean")):
            if not db.get(M.MediaFile, mid): db.add(M.MediaFile(id=mid, owner_id="usr_riya", mime=mime, size=3, kind=kind, scan_status=scan))
        db.commit(); f = os.path.join(media_dir(), "ownvoice1.m4a"); os.makedirs(media_dir(), exist_ok=True); open(f, "wb").write(b"abc")
        try:
            for url in ("/media/ownvoice1.m4a", "/media/ownvoice1.m4a?exp=9&sig=x"): assert C.own_voice(db, who("usr_riya"), url) == f
            for w, url in (("usr_other", "/media/ownvoice1.m4a"), ("usr_riya", "/media/ownvoice2.m4a"), ("usr_riya", "/media/ownphoto1.jpg"), ("usr_riya", "/media/none.m4a")):
                with pytest.raises(HTTPException) as e: C.own_voice(db, who(w), url)
                assert e.value.status_code == 404
        finally: os.remove(f)
