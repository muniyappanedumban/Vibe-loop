"""Loop Magic (L948): OFF = nothing; ON = own video only, fade 0.2–1 s; taking it off always works; the ffmpeg command cross-fades the head onto the tail."""
from app import models as M, render
from app.config_resolver import BASE


def test_cmd():
    c = render.build_loop_cmd("in.mp4", "o.mp4", 3.0, 0.5, True); fc = c[c.index("-filter_complex") + 1]
    assert "xfade=transition=fade:duration=0.500:offset=2.000" in fc and "acrossfade=d=0.500" in fc
    assert "-an" in render.build_loop_cmd("in.mp4", "o.mp4", 3.0, 5, False)       # the fade is capped


def test_off_on(client, riya, monkeypatch):
    from app.db import SessionLocal
    from app.cache import cache
    db = SessionLocal(); p = db.query(M.Post).filter(M.Post.author_id == "usr_riya").first(); p.media_kind, p.media_url = "video", "/media/lpvid.mp4"; db.commit(); pid = p.id; db.close()
    assert client.put(f"/posts/{pid}/loop-magic", headers=riya, json={"fade": 0.5}).status_code == 404
    for k in ("loopMagic", "videoRender"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()
    assert client.put(f"/posts/{pid}/loop-magic", headers=riya, json={"fade": 3}).status_code == 422
    assert client.put(f"/posts/{pid}/loop-magic", headers=riya, json={"fade": 0.5}).status_code == 200
    monkeypatch.setitem(BASE["features"], "loopMagic", False); cache.clear()
    assert client.delete(f"/posts/{pid}/loop-magic", headers=riya).json()["removed"] is True
