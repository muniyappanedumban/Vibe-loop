"""Green screen (owner 5 Dec): OFF = nothing can be set; ON = the author's own picture only, a render is queued, and it
can always be taken off. The ffmpeg command keys the chosen colour and keeps the sound."""
from app import models as M, render
from app.config_resolver import BASE
from app.green_screen import GreenIn


def test_cmd_keys_colour_and_keeps_sound():
    c = render.build_greenscreen_cmd("in.mp4", "bg.jpg", "out.mp4", "blue", 10, True)
    fc = c[c.index("-filter_complex") + 1]
    assert "chromakey=0x0000FF:0.35" in fc and "overlay" in fc and "0:a" in c and c[-1] == "out.mp4"
    c = render.build_greenscreen_cmd("in.mp4", "bg.jpg", "out.mp4", "pink", 0, False)
    assert "chromakey=0x00FF00:0.08" in c[c.index("-filter_complex") + 1] and "-an" in c


def test_switch_registered_off():
    assert BASE["features"]["greenScreen"] is False
    from app.feature_registry import META
    assert META["greenScreen"][3] == ["videoRender"]


def test_input_limits():
    import pytest
    from pydantic import ValidationError
    for bad in ({"background": "http://x/y.jpg"}, {"background": "/media/a.jpg", "key": "red"}, {"background": "/media/a.jpg", "strength": 11}):
        with pytest.raises(ValidationError): GreenIn(**bad)


def test_off_then_on_own_picture_only(client, riya, monkeypatch):
    from app.db import SessionLocal
    from app.cache import cache
    db = SessionLocal()
    p = db.query(M.Post).filter(M.Post.author_id == "usr_riya").first(); p.media_kind, p.media_url = "video", "/media/gsvid.mp4"
    img = M.MediaFile(id="gsimg", owner_id="usr_riya", kind="image", mime="image/jpeg", size=10, scan_status="pending"); other = M.MediaFile(id="gsother", owner_id="u1", kind="image", mime="image/jpeg", size=10)
    db.add_all([img, other]); db.commit(); pid = p.id; db.close()
    body = {"background": "/media/gsimg.jpg", "key": "green", "strength": 4}
    assert client.put(f"/posts/{pid}/green-screen", headers=riya, json=body).status_code == 404       # OFF
    monkeypatch.setitem(BASE["features"], "greenScreen", True); monkeypatch.setitem(BASE["features"], "videoRender", True); cache.clear()
    assert client.put(f"/posts/{pid}/green-screen", headers=riya, json={**body, "background": "/media/gsother.jpg"}).status_code == 400
    assert client.put(f"/posts/{pid}/green-screen", headers=riya, json=body).status_code == 409      # not scanned yet
    db = SessionLocal(); db.get(M.MediaFile, "gsimg").scan_status = "clean"; db.commit(); db.close()
    r = client.put(f"/posts/{pid}/green-screen", headers=riya, json=body); assert r.status_code == 200, r.text
    assert r.json()["render"] == "queued"
    monkeypatch.setitem(BASE["features"], "greenScreen", False); cache.clear()
    assert client.delete(f"/posts/{pid}/green-screen", headers=riya).json()["removed"] is True       # taking it off works with the switch OFF
