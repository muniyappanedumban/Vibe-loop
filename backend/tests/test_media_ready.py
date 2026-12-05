"""Gap L1544: with the switch on, a video the server can't process is refused at once; pictures always go; staff see the state."""
from app import media_ready as MR
from app.config_resolver import BASE
from tests.test_ad_creatives import PNG

MP4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 64


def test_gate(client, admin, riya, monkeypatch):
    from app.cache import cache
    monkeypatch.setattr(MR, "tools", lambda: {"ffmpeg": False, "ffprobe": True})
    vid = lambda: client.post("/media", files={"file": ("a.mp4", MP4, "video/mp4")}, headers=riya).status_code
    assert vid() != 503                                                  # OFF: as before
    monkeypatch.setitem(BASE["features"], "uploadHealthGate", True); cache.clear()
    assert vid() == 503
    assert client.post("/media", files={"file": ("a.png", PNG, "image/png")}, headers=riya).status_code == 200      # pictures always go
    r = client.get("/admin/media/ready", headers=admin).json(); assert r == {"tools": {"ffmpeg": False, "ffprobe": True}, "videosOk": False, "gateOn": True}
    assert client.get("/admin/media/ready", headers=riya).status_code == 403
    monkeypatch.setattr(MR, "tools", lambda: {"ffmpeg": True, "ffprobe": True}); assert vid() != 503
