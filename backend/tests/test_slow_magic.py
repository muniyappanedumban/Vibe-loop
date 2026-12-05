"""Slow Magic: OFF = nothing can be set; ON = own video only, at most 10 s slowed, a render is queued; taking it off always works.
It shares fxBase with green screen, so removing one keeps the other and both render from the video before the first effect."""
import pytest
from pydantic import ValidationError
from app import models as M, render
from app.config_resolver import BASE
from app.slow_magic import SlowIn


def test_cmd_slows_only_the_part():
    c = render.build_slowmo_cmd("in.mp4", "o.mp4", 1, 2.5, 0.25, True); fc = c[c.index("-filter_complex") + 1]
    assert "trim=start=1.000:end=2.500,setpts=4*(PTS-STARTPTS)" in fc and "atempo=0.5,atempo=0.5" in fc and "concat=n=3:v=1:a=1" in fc


def test_speed_ramp_eases_in_and_out():
    parts = render.ramp_parts(2, 6, 2.0, True)
    assert parts[0][0] == 2 and parts[-1][1] == 6 and all(a[1] == b[0] for a, b in zip(parts, parts[1:]))
    speeds = [k for *_, k in parts]; mid = speeds.index(2.0)
    assert speeds[:mid] == sorted(speeds[:mid]) and speeds[mid + 1:] == sorted(speeds[mid + 1:], reverse=True) and 1 < speeds[0] < 2
    assert render.ramp_parts(2, 2.5, 2.0, True) == [(2, 2.5, 2.0)]      # too short to ease
    assert "-an" in render.build_slowmo_cmd("in.mp4", "o.mp4", 0, 1, 0.5, False)


def test_limits():
    for bad in ({"start": 2, "end": 2.1}, {"start": 0, "end": 11}, {"start": 0, "end": 2, "factor": 3}):
        with pytest.raises(ValidationError): SlowIn(**bad)
    assert BASE["features"]["slowMagic"] is False


def test_off_on_and_shared_base(client, riya, monkeypatch):
    from app.db import SessionLocal
    from app.cache import cache
    db = SessionLocal(); p = db.query(M.Post).filter(M.Post.author_id == "usr_riya").first(); p.media_kind, p.media_url = "video", "/media/smvid.mp4"
    db.add(M.MediaFile(id="smimg", owner_id="usr_riya", kind="image", mime="image/jpeg", size=10)); db.commit(); pid = p.id; db.close()
    body = {"start": 0.5, "end": 2, "factor": 0.5}
    assert client.put(f"/posts/{pid}/slow-magic", headers=riya, json=body).status_code == 404       # OFF
    for k in ("slowMagic", "greenScreen", "videoRender"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()
    assert client.put(f"/posts/{pid}/slow-magic", headers=riya, json=body).status_code == 200
    assert client.put(f"/posts/{pid}/green-screen", headers=riya, json={"background": "/media/smimg.jpg"}).status_code == 200
    db = SessionLocal(); e = db.get(M.Post, pid).edit; db.close()
    assert e["fxBase"] == "/media/smvid.mp4" and "slowMagic" in e and "greenScreen" in e
    assert client.delete(f"/posts/{pid}/green-screen", headers=riya).json()["removed"] is True
    db = SessionLocal(); e = db.get(M.Post, pid).edit; job = db.get(M.KV, (render.NS, pid)).value; db.close()
    assert "greenScreen" not in e and e["fxBase"] == "/media/smvid.mp4" and job["src"] == "/media/smvid.mp4"   # slow stays, re-made from the base
    monkeypatch.setitem(BASE["features"], "slowMagic", False); cache.clear()
    assert client.delete(f"/posts/{pid}/slow-magic", headers=riya).json()["removed"] is True
    db = SessionLocal(); e = db.get(M.Post, pid).edit; db.close()
    assert "fxBase" not in e and "slowMagic" not in e
