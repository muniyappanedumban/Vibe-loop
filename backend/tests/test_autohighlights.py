"""L1356 energy curve, L1355 chapter marks, L1364 short-clip picks: from FFmpeg's picture-change and loudness numbers only (no model),
OFF behind autoHighlights (which needs autoEdits and videoTimeline)."""
from app import config
from app.config_resolver import BASE
from app.video_ops import pairs, SCORE, LOUD, energy_of, chapters_of, clips_of, motion_cmd, loud_cmd


def test_ffmpeg_lines_are_read_in_pairs_and_silence_counts_as_quiet():
    out = "frame:0 pts:0 pts_time:0.5\nlavfi.scene_score=0.40\nframe:1 pts_time:1.2\nlavfi.scene_score=0.1\nlavfi.scene_score=0.9"
    assert pairs(out, SCORE) == [(0.5, 0.4), (1.2, 0.1)]                                  # a value without its own time is dropped
    assert pairs("pts_time:0.1\nlavfi.r128.M=-inf\npts_time:2.3\nlavfi.r128.M=-20.5", LOUD) == [(0.1, -70.0), (2.3, -20.5)]
    assert "-an" in motion_cmd("ffmpeg", "x.mp4") and "-vn" in loud_cmd("ffmpeg", "x.mp4")


def test_the_curve_is_one_value_a_second_between_0_and_1():
    e = energy_of([(0.5, 0.4), (1.2, 0.1)], [(0.1, -70), (2.3, -10)], 3)
    assert len(e) == 3 and all(0 <= x <= 1 for x in e) and e[2] == 0.5                    # loud, no picture change: half
    assert energy_of([], [], 0) == [] and len(energy_of([], [], 99999)) == 3600            # bounded


def test_chapters_only_for_a_minute_or_more_and_never_too_short():
    assert chapters_of([10, 30], [], 59) == []
    ch = chapters_of([5, 25, 30, 70, 110], [{"at": 49, "until": 51}], 120)
    assert [c["at"] for c in ch] == [0.0, 25, 50.0, 70]                                  # 110 is too near the end
    assert all(c["until"] - c["at"] >= 20 for c in ch) and ch[-1]["until"] == 120 and [c["n"] for c in ch] == list(range(1, len(ch) + 1))
    assert chapters_of([], [], 70) == []                                                  # one part is no chapter list
    long = chapters_of([float(x) for x in range(25, 7200, 25)], [], 7200)                # a two-hour video with a scene change every 25 s
    assert 2 <= len(long) <= 20 and max(c["until"] - c["at"] for c in long) <= 2 * 7200 / 20     # spread: no part longer than two shares, never one long tail


def test_clip_picks_are_the_liveliest_parts_and_never_overlap():
    e = [0.04] * 30 + [0.37] * 20 + [0.04] * 20
    picks = clips_of(e, [], 70)
    assert picks[0]["at"] >= 30 and picks[0]["until"] <= 50 and 15 <= picks[0]["until"] - picks[0]["at"] <= 30
    assert all(a["until"] <= b["at"] for a, b in zip(picks, picks[1:])) and len(picks) <= 3
    assert clips_of([0.5] * 20, [], 20) == [] and clips_of([], [], 100) == []             # too short, or nothing measured
    e = [0.1] * 3600; e[100:120] = [0.9] * 20
    assert clips_of(e, [3700.0], 4000)[0]["at"] <= 105                                   # over an hour: the curve stops at 3600 and nothing divides by zero
    e = [0.1] * 120; e[60:80] = [0.9] * 20
    assert clips_of(e, [10, 40, 58, 82, 100], 120)[0]["until"] == 82                       # ends where the scene changes


def test_off_unless_autohighlights(client, riya, monkeypatch):
    from app.db import SessionLocal
    from app import models as M
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    assert BASE["features"]["autoHighlights"] is False
    with SessionLocal() as db:
        db.merge(M.Post(id="hl_1", author_id="usr_riya", kind="video", text="v", media_kind="video", media_url="/media/x.mp4")); db.commit()
    monkeypatch.setitem(BASE["features"], "videoTimeline", True); monkeypatch.setitem(BASE["features"], "autoEdits", True)
    assert client.post("/posts/hl_1/suggest", headers=riya, json={"kind": "story"}).status_code == 403
