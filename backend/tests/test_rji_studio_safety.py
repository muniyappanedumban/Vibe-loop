"""vibeloop6's security read of RAJI Studio and RAJI support: what a person deletes is gone, a yes can be taken back, AI clips say so, limits are real."""
import os
import pytest
from app import models as M, rji_studio as S
from app.db import SessionLocal
from app.kvutil import kv_put
from tests.test_rji_avatar import on  # noqa: F401
pytestmark = pytest.mark.usefixtures("on")
YES = "This is my own voice and I allow RAJI to clone it."

def media(mid, kind="audio", name="s.m4a", **kw):
    from app.render import media_dir
    os.makedirs(media_dir(), exist_ok=True); p = os.path.join(media_dir(), f"{mid}.{name.split('.')[-1]}"); open(p, "wb").write(b"x")
    with SessionLocal() as db: db.add(M.MediaFile(id=mid, owner_id="usr_riya", mime=f"{kind}/{name.split('.')[-1]}", size=1, kind=kind, scan_status="clean", name=name, **kw)); db.commit()
    return p
def sample(mid, **kw):
    with SessionLocal() as db: kv_put(db, "rji", "voicesample:usr_riya", {"url": f"/media/{mid}", "consent": YES, **kw}); db.commit()
def job(jid, **kw):
    with SessionLocal() as db: kv_put(db, "rji", f"studio:usr_riya:{jid}", {"id": jid, "owner": "usr_riya", "kind": "avatar", "photo": "/media/sface1", "script": "Namaste, ek test clip.", "lang": "en", "sec": 5, "status": "queued", "at": M.now_ms(), "tries": 0, **kw}); db.commit()
def kv(key):
    with SessionLocal() as db: r = db.get(M.KV, ("rji", key)); return r.value if r else None
def work():
    with SessionLocal() as db: S.run_studio(db)

def test_deleting_the_voice_sample_deletes_the_recording(client, riya):
    p = media("svoice1"); sample("svoice1"); r = client.delete("/rji/studio/voice-sample", headers=riya); assert r.status_code == 200 and kv("voicesample:usr_riya") is None and not os.path.exists(p)
    with SessionLocal() as db: assert db.get(M.MediaFile, "svoice1") is None
    p = media("svoice2", public=True); sample("svoice2"); client.delete("/rji/studio/voice-sample", headers=riya); assert os.path.exists(p)      # it is in a post too: that one stays

def test_the_yes_can_be_taken_back_on_any_plan(client, riya):
    sample("svoice3", cloneOk=True); r = client.post("/rji/studio/voice-sample/allow-clone", headers=riya, json={"allow": False}); assert r.status_code == 200 and kv("voicesample:usr_riya")["cloneOk"] is False
    assert client.post("/rji/studio/voice-sample/allow-clone", headers=riya, json={"allow": True}).status_code != 200      # a yes still needs everything

def test_a_post_with_a_raji_clip_always_says_ai_made(client, riya):
    media("sclip1", "video", "rji-avatar.mp4", duration_sec=5.0); r = client.post("/posts", headers=riya, json={"id": "p_sclip1", "kind": "motion", "text": "my clip", "mediaUrl": "/media/sclip1.mp4", "aiMade": False}); assert r.status_code == 200, r.text
    with SessionLocal() as db: assert db.get(M.Post, "p_sclip1").synthetic is True

def test_the_admins_daily_limit_holds(client, admin, riya):
    media("sface1", "image", "f.jpg"); client.put("/rji/settings", headers=riya, json={"switches": {"avatarVideo": True}}); assert client.put("/admin/rji/studio", headers=admin, json={"perDayAll": 1}).status_code == 200
    go = lambda: client.post("/rji/studio/avatar", headers=riya, json={"photoUrl": "/media/sface1.jpg", "script": "Namaste, ek test clip hai yeh.", "likeness": True}).status_code
    assert [go(), go()] == [200, 429]

def test_a_clip_deleted_while_it_is_made_leaves_nothing(client, riya, monkeypatch):
    media("sface1", "image", "f.jpg"); job("rs_del1"); made = []
    def clip(photo, wav, srt, out, sec): open(out, "wb").write(b"v"); made.append(out); r = client.delete("/rji/studio/jobs/rs_del1", headers=riya); assert r.status_code == 200
    monkeypatch.setattr(S, "_ffmpeg_clip", clip); work(); assert made and not os.path.exists(made[0]) and kv("studio:usr_riya:rs_del1") is None

def test_a_clip_cut_off_by_a_restart_is_tried_once_more_then_fails(client, monkeypatch):
    media("sface1", "image", "f.jpg"); old = M.now_ms() - 2 * S.STUCK; monkeypatch.setattr(S, "_ffmpeg_clip", lambda photo, wav, srt, out, sec: open(out, "wb").write(b"v"))
    job("rs_a", status="running", tries=1, startedAt=old); job("rs_b", status="running", tries=2, startedAt=old); job("rs_c", status="running", tries=1, startedAt=M.now_ms()); work()
    assert [kv(f"studio:usr_riya:{j}")["status"] for j in ("rs_a", "rs_b", "rs_c")] == ["done", "failed", "running"]

def test_a_long_ticket_through_raji_is_taken(client, riya):
    r = client.post("/rji/support/ticket", headers=riya, json={"subject": "Long one", "details": "a" * 2000}); assert r.status_code == 200, r.text


def test_ai_pictures_stay_off_until_an_engine_is_on_the_server(client, admin):
    got = client.get("/admin/rji/studio", headers=admin).json()
    assert got["textToImage"] is False and got["engines"]["textToImage"].startswith("none installed")
    r = client.put("/admin/rji/studio", headers=admin, json={"textToImage": True}); assert r.status_code == 409 and r.json()["detail"].startswith("Pictures from words can’t be turned on yet")
    assert client.get("/admin/rji/studio", headers=admin).json()["textToImage"] is False


def test_the_months_clips_follow_the_limits_page_and_not_the_day(client, admin, riya, monkeypatch):
    from app import rji_limits as L
    client.put("/rji/settings", headers=riya, json={"switches": {"avatarVideo": True}}); cap = lambda: client.get("/rji/studio/capabilities", headers=riya).json()      # noqa: E731
    d = cap(); before, tier = d["clipsPerMonth"], d["tier"]; assert client.put("/admin/rji/limits", headers=admin, json={tier: {"month": {"avatarVideo": before + 5}}}).status_code == 200
    monkeypatch.setattr(L, "on", lambda db, u: False); assert cap()["clipsPerMonth"] == before
    client.put("/admin/rji/users/usr_riya", headers=admin, json={"limits": {"avatarVideo": 1}}); assert cap()["clipsPerMonth"] == before      # one a day is not one a month
    monkeypatch.setattr(L, "on", lambda db, u: True); assert cap()["clipsPerMonth"] == before + 5
    media("sface2", "image", "f.jpg"); r = client.post("/rji/studio/avatar", headers=riya, json={"photoUrl": "/media/sface2.jpg", "script": "Namaste, ek test clip hai yeh.", "likeness": True}); assert r.status_code == 200 and r.json()["monthLeft"] == before + 4, r.text
