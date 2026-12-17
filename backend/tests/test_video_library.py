"""Continue watching (M6), playlists (M7) and the staff list of videos posted twice (M8): all OFF, own switch, nothing removed by itself."""
import shutil, subprocess
import pytest
from app import models as M, near_copies as N
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login

@pytest.fixture()
def on(client, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("library", "continueWatching", "videoPlaylists", "sameVideo", "extensions"): monkeypatch.setitem(BASE["features"], k, True)

@pytest.fixture()
def other(client): return login(client, "u2@demo.vibeloop.app")

def video(pid, by="u5", **k):
    with SessionLocal() as db: db.merge(M.Post(**{**dict(id=pid, author_id=by, kind="motion", text=pid, audience="public", media_kind="video", media_url=f"/media/med_{pid}.mp4", at=M.now_ms()), **k})); db.commit()
def stop_at(c, who, pid, at=40, dur=300): return c.put(f"/me/library/resume/{pid}", headers=who, json={"at": at, "dur": dur})
def row(c, who): return [(x["post"]["id"], x["at"], x["dur"]) for x in c.get("/me/library/continue", headers=who).json()["items"]]


def test_off_by_default(client, riya):
    for k in ("continueWatching", "videoPlaylists", "sameVideo"): assert BASE["features"][k] is False
    assert client.get("/me/library/continue", headers=riya).status_code in (403, 404) and client.get("/collections/x/playlist", headers=riya).status_code == 404

def test_continue_row_clear_and_own_switch(client, riya, other, on):
    client.delete("/me/library/resume", headers=riya)
    for p in ("cw1", "cw2", "cw3"): video(p)
    stop_at(client, riya, "cw1"); stop_at(client, riya, "cw2", 60); stop_at(client, riya, "cw3", 295)      # cw3: at the end
    assert row(client, riya) == [("cw2", 60, 300), ("cw1", 40, 300)] and row(client, other) == []
    with SessionLocal() as db: db.get(M.Post, "cw2").hidden = True; db.commit()
    assert [x[0] for x in row(client, riya)] == ["cw1"]
    client.delete("/me/library/resume/cw1", headers=riya); assert row(client, riya) == []
    stop_at(client, riya, "cw1"); assert client.put("/me/extensions/continueWatching", headers=riya, json={"on": False}).status_code == 200
    assert client.get("/me/library/continue", headers=riya).status_code == 404 and stop_at(client, riya, "cw3").json() == {"at": None}      # nothing new is kept
    gone = client.delete("/me/library/resume", headers=riya); assert gone.status_code == 200      # clearing works while it is off
    client.put("/me/extensions/continueWatching", headers=riya, json={"on": True}); assert row(client, riya) == []

def test_playlist_order_and_who(client, riya, other, on):
    for p in ("pl1", "pl2", "pl3"): video(p)
    video("pl4", kind="thought", media_kind=None, media_url=None)
    c = client.post("/collections", headers=riya, json={"name": "Trips"}).json()["id"]
    for p in ("pl1", "pl2", "pl3", "pl4"): client.post(f"/collections/{c}/items", headers=riya, json={"postId": p})
    see = lambda who=riya: [x["id"] for x in client.get(f"/collections/{c}/playlist", headers=who).json()["items"]]      # noqa: E731
    assert see() == ["pl1", "pl2", "pl3"] and client.get(f"/collections/{c}/playlist", headers=riya).json()["others"] == 1
    put = lambda who, o: client.put(f"/collections/{c}/playlist", headers=who, json={"order": o}).status_code      # noqa: E731
    assert put(riya, ["pl3", "pl1", "pl2"]) == 200 and see() == ["pl3", "pl1", "pl2"]
    assert put(riya, ["pl3", "pl3"]) == 409 and put(riya, ["nope"]) == 409 and put(other, ["pl1"]) == 404 and client.get(f"/collections/{c}/playlist", headers=other).status_code == 404
    client.delete(f"/collections/{c}/items/pl3", headers=riya); video("pl5"); client.post(f"/collections/{c}/items", headers=riya, json={"postId": "pl5"}); assert see() == ["pl1", "pl2", "pl5"]
    with SessionLocal() as db:
        from app.erase_extra import _board_parts
        assert db.get(M.KV, ("playlist", c)); _board_parts(db, "usr_riya"); db.expire_all(); assert db.get(M.KV, ("playlist", c)) is None; db.rollback()

def test_pictures_alike():
    import random
    r = random.Random(7); a = [r.getrandbits(256) for _ in range(6)]; assert N.alike(a, a) and N.alike(a, a[1:]) and N.alike([x ^ 7 for x in a], a)
    assert not N.alike(a, [r.getrandbits(256) for _ in range(6)]) and not N.alike(a[:2], a[:2]) and not N.alike([], [])

@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="no ffmpeg")
def test_staff_list_of_the_same_video(client, admin, riya, on, tmp_path, monkeypatch):
    files = {}
    for n, src in (("a", "mandelbrot=size=640x480:rate=10"), ("b", "mandelbrot=size=320x240:rate=10"), ("c", "testsrc2=size=640x480:rate=10")):
        files[n] = tmp_path / f"{n}.mp4"; subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", src, "-t", "12", str(files[n])], check=True)
    real = {}
    def put(pid, n, by="u5", **k):
        real[f"med_{pid}"] = N.looks(str(files[n]), "video")
        with SessionLocal() as db: db.merge(M.MediaFile(id=f"med_{pid}", owner_id=by, mime="video/mp4", size=1, kind="video", public=True, scope="everyone", sha256=(n * 64))); db.commit()
        video(pid, by, at=M.now_ms(), **k)
    monkeypatch.setattr(N, "_of", lambda m: real[m.id])
    def go():
        with SessionLocal() as db: return N.same_pass(db)
    with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns.in_((N.LOOKS, N.SAMEV, N.RUN))).delete(); db.commit()
    assert go() == 0      # the starting point
    put("sv1", "a"); put("sv2", "b", "u3"); put("sv3", "c", "u3"); put("sv4", "a", "u4"); put("sv5", "a", "u4", audience="circle")
    assert go() == 2 and go() == 0
    d = client.get("/admin/same-videos", headers=admin).json(); by = {x["id"]: x for x in d["items"]}
    assert set(by) == {"sv2", "sv4"} and by["sv4"]["exact"] and by["sv4"]["old"]["id"] == "sv1" and not by["sv2"]["exact"] and "sv5" not in str(d)
    with SessionLocal() as db: assert not db.get(M.Post, "sv2").hidden and db.get(M.MediaFile, "med_sv2").scan_status == "clean"      # nothing happened to it
    assert client.get("/admin/same-videos", headers=riya).status_code == 403 and client.post("/admin/same-videos/sv2/seen", headers=admin).status_code == 200
    assert [x["id"] for x in client.get("/admin/same-videos", headers=admin).json()["items"]] == ["sv4"] and [x["id"] for x in client.get("/admin/same-videos?seen=true", headers=admin).json()["items"]] == ["sv2"]
    with SessionLocal() as db: db.get(M.Post, "sv1").hidden = True; db.commit()
    assert client.get("/admin/same-videos", headers=admin).json()["items"] == []
