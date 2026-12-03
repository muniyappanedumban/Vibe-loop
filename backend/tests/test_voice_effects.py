"""Voice changer: the pitch really changes, the length doesn't; nobody else hears the original, whatever happens to the render."""
import struct, subprocess
import pytest
from app import render as R, voice_effects as V

def sound(path):
    """(Hz of a plain tone, seconds)"""
    raw = subprocess.run([R.FFMPEG, "-v", "error", "-i", str(path), "-ac", "1", "-ar", "8000", "-f", "s16le", "-"], capture_output=True, check=True).stdout
    x = struct.unpack(f"<{len(raw) // 2}h", raw); mid = x[4000:-4000]; return sum(a < 0 <= b for a, b in zip(mid, mid[1:])) / (len(mid) / 8000), len(x) / 8000

@pytest.fixture(scope="module")
def clip(tmp_path_factory):
    if not R.FFMPEG: pytest.skip("no ffmpeg here")
    p = tmp_path_factory.mktemp("voice") / "v.mp4"
    subprocess.run([R.FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=220:duration=3", "-f", "lavfi", "-i", "testsrc=size=160x120:rate=10:duration=3", "-c:v", "libx264", "-c:a", "aac", str(p)], check=True); return p

@pytest.mark.parametrize("voice,hz", [("off", 220), (None, 220), ("deep", 176), ("high", 297), ("echo", 220), ("robot", None)])
def test_pitch_and_length(clip, tmp_path, voice, hz):
    out = tmp_path / "o.mp4"; R.run(R.build_cmd(str(clip), str(out), {"voice": voice}, True)); f, sec = sound(out)
    assert abs(sec - 3) < 0.15 and (hz is None or abs(f - hz) < 6), (f, sec)

def test_only_known_effects(): assert V.filters({"voice": "x,volume=9"}) == V.filters({"voice": ["deep"]}) == V.filters({}) == [] and V.BASE["features"]["voiceEffects"] is False


EDIT = {"trimStart": 0, "trimEnd": 3, "voice": "deep"}

@pytest.fixture
def ready(client, riya, clip, monkeypatch):
    """(post, address of the original): a new video with a voice effect, not rendered yet"""
    from app import config
    from app.cache import cache
    from tests.test_v4 import upload
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(V.BASE["features"], "voiceEffects", True); cache.clear()
    src = upload(client, riya, "clip.mp4", clip.read_bytes(), durationSec=3)["url"]
    r = client.post("/posts", headers=riya, json={"kind": "motion", "text": "guess who", "mediaUrl": src, "edit": EDIT}); assert r.status_code == 200, r.text
    return r.json()["id"], src

def seen(client, pid):
    from tests.conftest import login
    return client.get(f"/posts/{pid}", headers=login(client, "u1@demo.vibeloop.app")).status_code == 200

def closed(src):
    from app import models as M
    from app.db import SessionLocal
    with SessionLocal() as db: return db.get(M.MediaFile, src.split("/")[-1].split(".")[0]).public is False

def test_held_until_rendered_and_the_original_stays_closed(client, riya, ready):
    pid, src = ready; assert not seen(client, pid) and closed(src)
    assert client.post(f"/posts/{pid}/publish-now", headers=riya).status_code == 409 and client.post(f"/posts/{pid}/archive", headers=riya).status_code == 409
    from app import models as M
    assert client.patch(f"/posts/{pid}/schedule", headers=riya, json={"publishAt": M.now_ms() + 3_600_000}).status_code == 409
    assert client.patch(f"/posts/{pid}", headers=riya, json={"media": [{"url": src}]}).status_code == 409 and client.post(f"/posts/{pid}/voice-off", headers=riya).status_code == 409
    assert not seen(client, pid) and closed(src); R.run_pending()
    assert seen(client, pid) and closed(src)
    got = client.get(f"/posts/{pid}", headers=riya).json(); assert got["mediaUrl"].split("?")[0] != src and src not in str(got)
    assert client.get(src).status_code in (401, 403, 404)      # a saved link

def test_a_chosen_time_is_kept(client, riya, clip, ready):
    from app import models as M
    from app.db import SessionLocal
    from tests.test_v4 import upload
    at = M.now_ms() + 3_600_000; src = upload(client, riya, "b.mp4", clip.read_bytes(), durationSec=3)["url"]
    pid = client.post("/posts", headers=riya, json={"kind": "motion", "text": "later", "mediaUrl": src, "edit": EDIT, "publishAt": at}).json()["id"]; R.run_pending()
    with SessionLocal() as db: assert db.get(M.Post, pid).publish_at == at
    assert not seen(client, pid)

@pytest.mark.parametrize("why", ["no ffmpeg", "switched off"])
def test_a_failed_render_stays_with_its_author(client, riya, ready, monkeypatch, why):
    from app import models as M
    from app.db import SessionLocal
    pid, src = ready
    with monkeypatch.context() as m:
        if why == "no ffmpeg": m.setattr(R, "FFMPEG", None)
        else: m.setitem(V.BASE["features"], "voiceEffects", False); __import__("app.cache", fromlist=["cache"]).cache.clear()
        R.run_pending()
    assert not seen(client, pid) and closed(src)
    with SessionLocal() as db: assert [n for n in db.query(M.Notice).filter(M.Notice.user_id == "usr_riya") if (n.params or {}).get("id") == pid]
    assert client.post(f"/posts/{pid}/voice-off", headers=riya).status_code == 200 and seen(client, pid)

def test_refused_when_it_cannot_be_made(client, riya, ready, clip, monkeypatch):
    from tests.test_v4 import upload
    new = lambda **k: client.post("/posts", headers=riya, json={"kind": "motion", "text": "x", "mediaUrl": upload(client, riya, "c.mp4", clip.read_bytes(), durationSec=3)["url"], "edit": EDIT, **k}).status_code   # noqa: E731
    assert new(collab="u1") == 400; url = upload(client, riya, "d.mp4", clip.read_bytes(), durationSec=3)["url"]
    assert client.post("/posts", headers=riya, json={"kind": "motion", "text": "x", "mediaUrl": url}).status_code == 200 and new(mediaUrl=url) == 400      # others can open this one already
    with monkeypatch.context() as m: m.setattr(R, "FFMPEG", None); assert new() == 403
    monkeypatch.setitem(V.BASE["features"], "voiceEffects", False); __import__("app.cache", fromlist=["cache"]).cache.clear(); assert new() == 403

def test_cancelled_and_shown_again_by_staff_it_still_waits(client, riya, ready):
    from app import models as M
    from app.db import SessionLocal
    pid, src = ready; assert client.delete(f"/posts/{pid}/schedule", headers=riya).status_code == 200; R.run_pending()
    with SessionLocal() as db: db.get(M.Post, pid).hidden = False; db.commit()      # an appeal or a copyright notice was reversed
    assert not seen(client, pid) and closed(src)

def test_publishing_without_the_effect_never_waits_for_the_worker(client, riya, ready):
    import time
    from app import models as M
    from app.db import SessionLocal, engine
    if engine.dialect.name != "postgresql": pytest.skip("row locks need Postgres")
    pid, _ = ready
    with SessionLocal() as db:
        db.get(M.KV, (R.NS, pid), with_for_update=True); t = time.monotonic()
        assert client.post(f"/posts/{pid}/voice-off", headers=riya).status_code == 409 and time.monotonic() - t < 5; db.rollback()
