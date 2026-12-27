"""R49 (vibeloop2 lane): the timeline document (OFF), versions that never overwrite silently, locked tracks, history/restore; SRT/VTT
export with a bilingual second line (OFF)."""
import pytest
from app import config
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M


@pytest.fixture()
def vid(client, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    with SessionLocal() as db:
        db.merge(M.Post(id="vp_r49", author_id="usr_riya", kind="video", text="v", media_kind="video", media_url="/media/x.mp4",
                        edit={"captions": [{"text": "வணக்கம்", "alt": "Vanakkam", "at": 0.5, "until": 2.0}, {"text": "Next --> line", "at": 2.5}]}))
        db.commit()
    return "vp_r49"


def test_off_by_default(client, riya, vid):
    assert BASE["features"]["videoTimeline"] is False and BASE["features"]["captionExport"] is False
    assert client.get(f"/posts/{vid}/timeline", headers=riya).status_code == 403
    assert client.get(f"/posts/{vid}/captions.srt", headers=riya).status_code == 403


def test_versions_locks_history_and_restore(client, riya, vid, monkeypatch):
    from tests.conftest import login
    monkeypatch.setitem(BASE["features"], "videoTimeline", True)
    assert client.get(f"/posts/{vid}/timeline", headers=login(client, "u2@demo.vibeloop.app")).status_code == 404   # the author's only
    d = client.get(f"/posts/{vid}/timeline", headers=riya).json(); assert d["version"] == 0
    T = [{"id": "v1", "kind": "video", "items": [{"id": "c1", "at": 0, "until": 4, "src": "/media/x.mp4"}]},
         {"id": "m1", "kind": "music", "locked": True, "items": [{"id": "s1", "at": 0, "until": 4, "gain": -6}]}]
    a = client.put(f"/posts/{vid}/timeline", headers=riya, json={"version": 0, "tracks": T}); assert a.status_code == 200 and a.json()["version"] == 1
    assert client.put(f"/posts/{vid}/timeline", headers=riya, json={"version": 0, "tracks": T}).status_code == 409          # stale: never overwritten
    T2 = [T[0], {**T[1], "items": [{"id": "s1", "at": 0, "until": 4, "gain": 0}]}]
    assert client.put(f"/posts/{vid}/timeline", headers=riya, json={"version": 1, "tracks": T2}).status_code == 409         # locked track
    bad = [{"id": "x", "kind": "video", "items": [{"id": "i", "at": 5, "until": 2}]}]
    assert client.put(f"/posts/{vid}/timeline", headers=riya, json={"version": 1, "tracks": bad}).status_code == 422
    T3 = [T[0]]; assert client.put(f"/posts/{vid}/timeline", headers=riya, json={"version": 1, "tracks": T3}).status_code == 409   # a locked track can't be removed (b11924bc)
    U = [T[0], {**T[1], "locked": False}]; assert client.put(f"/posts/{vid}/timeline", headers=riya, json={"version": 1, "tracks": U}).json()["version"] == 2   # unlock first
    assert client.put(f"/posts/{vid}/timeline", headers=riya, json={"version": 2, "tracks": T3}).json()["version"] == 3
    assert [h["version"] for h in client.get(f"/posts/{vid}/timeline/history", headers=riya).json()] == [3, 2, 1]
    r = client.post(f"/posts/{vid}/timeline/restore", headers=riya, json={"version": 1}).json()
    assert r["version"] == 4 and len(r["tracks"]) == 2                                                                      # restore is a new version


def test_srt_and_vtt_with_a_second_line(client, riya, vid, monkeypatch):
    from app.video_edit import srt, vtt
    monkeypatch.setitem(BASE["features"], "captionExport", True)
    s = client.get(f"/posts/{vid}/captions.srt", headers=riya); assert s.status_code == 200 and "attachment" in s.headers["content-disposition"]
    assert s.text.startswith("1\n00:00:00,500 --> 00:00:02,000\nவணக்கம்\nVanakkam\n") and "Next → line" in s.text and "Next --> line" not in s.text
    v = client.get(f"/posts/{vid}/captions.vtt", headers=riya).text; assert v.startswith("WEBVTT\n\n00:00:00.500 --> 00:00:02.000\nவணக்கம்\nVanakkam")
    assert "2\n00:00:02,500 --> 00:00:05,500\nNext → line" in srt([{"text": "a", "at": 0, "until": 1}, {"text": "Next --> line", "at": 2.5}])   # no end: 3 s
    assert vtt([]) == "WEBVTT\n\n"


def test_erasing_the_person_takes_the_edit_document_and_its_versions(client, riya, vid, monkeypatch):
    """vibeloop5 HIGH: timeline/timelineHist are keyed by the post id, so they go with the person's posts (erase_extra BY_POST)."""
    from app.erase_extra import BY_POST
    assert {"timeline", "timelineHist"} <= set(BY_POST)
    monkeypatch.setitem(BASE["features"], "videoTimeline", True)
    client.put(f"/posts/{vid}/timeline", headers=riya, json={"version": 0, "tracks": []})
    from app import erase_extra as E
    with SessionLocal() as db: E.run(db, "usr_riya"); db.commit()
    with SessionLocal() as db: assert db.get(M.KV, ("timeline", vid)) is None and db.get(M.KV, ("timelineHist", vid)) is None


def test_a_locked_track_cant_be_changed_in_the_save_that_unlocks_it(client, riya, vid, monkeypatch):
    monkeypatch.setitem(BASE["features"], "videoTimeline", True)
    L = {"id": "m1", "kind": "music", "locked": True, "items": [{"id": "s1", "at": 0, "until": 4}]}
    assert client.put(f"/posts/{vid}/timeline", headers=riya, json={"version": 0, "tracks": [L]}).status_code == 200
    sneaky = {**L, "locked": False, "items": [{"id": "s1", "at": 0, "until": 9}]}
    assert client.put(f"/posts/{vid}/timeline", headers=riya, json={"version": 1, "tracks": [sneaky]}).status_code == 409
    assert client.put(f"/posts/{vid}/timeline", headers=riya, json={"version": 1, "tracks": []}).status_code == 409      # nor removed
    assert client.put(f"/posts/{vid}/timeline", headers=riya, json={"version": 1, "tracks": [{**L, "locked": False}]}).status_code == 200   # unlock alone


def test_vtt_escapes_tags_and_cues_follow_time():
    from app.video_edit import vtt, cues
    assert "&lt;b&gt;hi &amp; bye&lt;/b&gt;" in vtt([{"text": "<b>hi & bye</b>", "at": 0, "until": 1}])
    c = cues([{"text": "b", "at": 5}, {"text": "a", "at": 1}])
    assert [x[2][0] for x in c] == ["a", "b"] and c[0][1] == 5.0      # a ends where b begins


def test_how_far_the_music_goes_down_asks_its_own_switch(client, riya, vid, monkeypatch):
    p = f"/posts/{vid}/timeline/duck"; monkeypatch.setitem(BASE["features"], "videoTimeline", True); assert client.get(p, headers=riya).status_code == 403
    monkeypatch.setitem(BASE["features"], "duckCurve", True)      # the subtitle files (captionExport) stay off: another part
    assert client.put(p, headers=riya, json={"level": "strong"}).status_code == 200 and client.get(p, headers=riya).json() == {"level": "strong"}
