"""Audit A/P4 profile song: OFF by default, only a sound people may use, and no longer played once staff hide it."""
from app import models as M
from app.db import SessionLocal
from app.models_sounds import Sound
from tests.conftest import login


def test_profile_song(client, admin, riya):
    other = login(client, "u4@demo.vibeloop.app")
    with SessionLocal() as db:
        for i, st in (("snd_ok", "active"), ("snd_hid", "hidden")): db.add(Sound(id=i, title=i, artist="A", url="/media/x.mp3", created_by="usr_riya", status=st, at=M.now_ms()))
        db.add(Sound(id="snd_lib", title="x", url="/media/x.mp3", source="library", created_by="usr_admin", at=M.now_ms())); db.add(Sound(id="snd_theirs", title="x", url="/media/x.mp3", created_by="u4", at=M.now_ms()))
        db.commit()
    put = lambda s: client.put("/me/profile-song", headers=riya, json={"sound": s})  # noqa: E731
    seen = lambda: (client.get("/users/usr_riya/posts", headers=other).json()["user"].get("song") or {}).get("id")  # noqa: E731
    assert put("snd_ok").status_code == 404
    assert client.put("/admin/config/base", headers=admin, json={"features": {"profileSong": True, "sounds": True}}).status_code == 200
    assert put("snd_hid").status_code == 400 and put("nope").status_code == 400 and put("snd_theirs").status_code == 400 and seen() is None
    assert put("snd_ok").json()["song"]["title"] == "snd_ok" and seen() == "snd_ok"
    with SessionLocal() as db: db.get(Sound, "snd_ok").status = "hidden"; db.commit()
    assert seen() is None
    with SessionLocal() as db: db.get(Sound, "snd_ok").status = "active"; db.commit()
    assert seen() == "snd_ok" and put(None).json()["song"] is None and seen() is None
    client.put("/admin/config/base", headers=admin, json={"features": {"profileSong": False}})
