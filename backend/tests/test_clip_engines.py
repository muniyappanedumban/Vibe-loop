"""Clips engines of the social engines page (26 Dec 2026, all OFF): beat cuts, moving captions, duet stage + score + late start, speed curve, live hearts."""
import random, shutil
import numpy as np, pytest
from pydantic import ValidationError
from app import duet_sync, models as M, render, routes_live as L
from app.db import SessionLocal
from tests.conftest import login
from tests.test_cutroom import _done, clip as short
from tests.test_live import on, person
from tests.test_render import clip, video_post
from tests.test_v4 import upload
from tests.test_v5 import set_features

ff = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")


def test_alike():
    r = random.Random(4); a = [abs(np.sin(i / 3.1)) * 4 + r.random() for i in range(120)]
    same = duet_sync.alike(a, a); assert same["score"] == 100 and same["late"] == 0
    late = duet_sync.alike(a, [1.0] * 4 + a[:-4]); assert late["late"] == 400 and late["fixed"] > 95 > late["score"]
    assert duet_sync.alike(a[4:], a[:-4])["late"] == 400 and duet_sync.alike(a[:-4], a[4:])["late"] == -400
    assert duet_sync.alike(a, [1.0] * 120) is None and duet_sync.alike(a[:9], a[:9]) is None and duet_sync.energy(b"") == []


@ff
def test_duet_stage_and_late_start(client, admin, riya, tmp_path, monkeypatch):
    data = clip(tmp_path); orig, _ = video_post(client, riya, data); u1 = login(client, "u1@demo.vibeloop.app"); set_features(client, admin, duets=True)
    send = lambda **k: client.post(f"/posts/{orig['id']}/duet", headers=u1, json={"mediaUrl": upload(client, u1, "me.mp4", data, durationSec=4)["url"], "text": "", **k})
    assert send(layout="stage").status_code == 404      # OFF
    plain = send().json(); render.run_pending(20)
    with SessionLocal() as db: assert "duetSync" not in db.get(M.Post, plain["id"]).edit
    set_features(client, admin, duetPlus=True); monkeypatch.setattr(duet_sync, "of", lambda a, b: {"score": 61, "late": 400, "fixed": 93})
    kept, put_right = send(layout="stage").json(), send(layout="side", fixTime=True).json(); render.run_pending(20)
    with SessionLocal() as db:
        for pid, sync, most in ((kept["id"], {"score": 61, "late": 400}, 4.5), (put_right["id"], {"score": 93, "late": 0}, 3.9)):
            p = db.get(M.Post, pid); mf = db.get(M.MediaFile, p.media_url.split("/")[-1].split(".")[0])
            assert p.edit["rendered"] and p.edit["duetSync"] == sync and 3 < mf.duration_sec <= most, (p.edit, mf.duration_sec)
    assert client.get(f"/posts/{kept['id']}", headers=riya).json()["edit"]["duetSync"]["score"] == 61


def test_curve_numbers():
    c = {"slow": 25, "fast": 150, "at": 50, "w": 16}
    assert render.curve_speed(c, 0.5) == 0.25 and render.curve_speed(c, 0) == 1.5
    parts = render.curve_parts(10, c); assert parts[0][0] == 0 and abs(parts[-1][1] - 10) < 1e-6 and all(abs(a[1] - b[0]) < 1e-9 for a, b in zip(parts, parts[1:]))
    assert len(parts) <= render.CURVE_STEPS and min(k for *_, k in parts) < 0.3


@ff
def test_speed_curve_on_a_post(client, admin, riya, tmp_path):
    p, _ = video_post(client, riya, clip(tmp_path)); body = {"start": 0, "end": 1, "factor": 0.5, "curve": {"slow": 25, "fast": 150, "at": 50, "w": 20}}
    set_features(client, admin, slowMagic=True, videoRender=True)
    assert client.put(f"/posts/{p['id']}/slow-magic", headers=riya, json=body).status_code == 404      # OFF
    set_features(client, admin, speedCurve=True)
    assert client.put(f"/posts/{p['id']}/slow-magic", headers=riya, json={**body, "curve": {"slow": 1, "fast": 150, "at": 50, "w": 20}}).status_code == 422
    r = client.put(f"/posts/{p['id']}/slow-magic", headers=riya, json=body); assert r.status_code == 200, r.text
    render.run_pending(20)
    with SessionLocal() as db:
        q = db.get(M.Post, p["id"]); mf = db.get(M.MediaFile, q.media_url.split("/")[-1].split(".")[0]); assert abs(mf.duration_sec - r.json()["seconds"]) < 0.6, (mf.duration_sec, r.json())
    set_features(client, admin, speedCurve=False); assert client.delete(f"/posts/{p['id']}/slow-magic", headers=riya).json()["removed"] is True      # taking it off always works


@ff
def test_beat_cuts(client, riya, admin):
    set_features(client, admin, videoRender=True); ups = [upload(client, riya, f"{i}.mp4", short(2, True), durationSec=2)["url"] for i in range(2)]
    body = {"clips": [{"mediaUrl": u, "start": 0, "end": 2} for u in ups], "transition": "punch"}
    assert client.post("/cutroom/jobs", headers=riya, json=body).status_code == 403      # OFF
    set_features(client, admin, beatCuts=True)
    assert client.post("/cutroom/jobs", headers=riya, json={**body, "transition": "fade"}).status_code == 403      # the older ones keep their own switch
    for k in ("punch", "whip", "flash", "split"): assert 3.6 <= _done(client, riya, {**body, "transition": k})["durationSec"] <= 4.0, k


def test_moving_captions_are_kept(client, riya, admin):
    from app.captions import Cap
    for k in ("word", "karaoke", "type", "bounce"): assert Cap(text="a", at=0, style=k).style == k
    with pytest.raises(ValidationError): Cap(text="a", at=0, style="spin")


def test_live_hearts_slow_mode_and_spam(client, admin, riya, dated, monkeypatch):
    on(client, admin); monkeypatch.setattr(L, "close_room", lambda cfg, room: True); monkeypatch.setattr(L, "remove_participant", lambda *a: True)
    from app.ratelimit import limiter; limiter.reset()
    lid = client.post("/live", json={"title": "Hearts"}, headers=riya).json()["id"]; a, b = person("usr_lh_a"), person("usr_lh_b")
    send = lambda n, h=a: client.post(f"/live/{lid}/reactions", json={"key": "heart", "n": n}, headers=h); say = lambda t, h=a: client.post(f"/live/{lid}/comments", json={"text": t}, headers=h)
    assert send(12).json()["totals"]["heart"] == 1      # OFF: one tap is one heart
    assert client.put(f"/live/{lid}/calm", json={"slow": 5, "clean": True}, headers=riya).status_code == 404 and client.put(f"/live/{lid}/calm", json={"slow": 0}, headers=riya).status_code == 200
    set_features(client, admin, liveHearts=True)
    assert send(12).json()["totals"]["heart"] == 13 and send(21).status_code == 422
    assert 429 in [send(20).status_code for _ in range(8)]
    assert client.put(f"/live/{lid}/calm", json={"slow": 5}, headers=a).status_code == 403
    assert client.put(f"/live/{lid}/calm", json={"slow": 5, "clean": True}, headers=riya).json()["slow"] == 5
    assert say("hello").status_code == 200; r = say("hello again"); assert r.status_code == 429 and "Slow mode" in r.json()["detail"]
    assert say("host may").status_code == 429 and say("hi all", riya).status_code == 200 and say("me too", riya).status_code == 200
    client.put(f"/live/{lid}/calm", json={"slow": 0, "clean": True}, headers=riya)
    for t in ("Buy cheap followers here", "la la", "la la", "la la", "nice show, follow the beat"): assert say(t).status_code == 200
    seen = lambda h, q="": [c["text"] for c in client.get(f"/live/{lid}/comments{q}", headers=h).json()]
    assert "Buy cheap followers here" not in seen(b) and seen(b).count("la la") == 2 and "nice show, follow the beat" in seen(b) and "Buy cheap followers here" in seen(a) and seen(a).count("la la") == 3
    last = client.get(f"/live/{lid}/comments", headers=riya).json()[-1]["at"]; say("la la"); assert seen(b, f"?after={last}") == []      # counted over the last minutes, not only in the new ones
