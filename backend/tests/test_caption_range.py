"""Captions are limited to the kept part of a video: when made, when rendered, and when shown."""
import pytest
from app.caption_range import auto_from_shown, keep, served

T = lambda text, at, **k: {"text": text, "at": at, **k}                                     # typed
A = lambda text, at, until: {"text": text, "at": at, "until": until, "auto": True}           # automatic
names = lambda caps: [c["text"] for c in caps]


def test_nothing_cut_keeps_everything():
    caps = [T("a", 0), T("b", 5), A("w", 1, 2)]
    for s, e in ((0, 0), (None, None), (0, 60)): assert sorted(names(keep(caps, s, e))) == ["a", "b", "w"]
    assert keep(None) == [] and keep(["x", None, 3]) == [] and keep([T("a", "nan")])[0]["at"] == 0

def test_typed_before_the_start_goes_except_the_one_still_showing():
    caps = [T("one", 0), T("two", 3), T("three", 12), T("four", 25)]
    k = keep(caps, 10, 20); assert names(k) == ["two", "three"] and k[0]["at"] == 10
    assert names(keep(caps, 12, 20)) == ["three"]                                              # its own start: "two" is no longer showing
    assert names(keep([T("gone", 1, until=4), T("in", 12)], 10, 20)) == ["in"]                 # it had ended
    assert names(keep([T("two", 3), A("across", 8, 12)], 10, 20)) == ["two"]                    # a transcript line doesn't replace what is typed
    assert names(keep([T("x", 20), T("y", 19.9)], 10, 20)) == ["y"]

def test_transcript_only_when_all_of_it_is_inside():
    caps = [A("cut", 1, 4), A("across start", 8, 12), A("in", 11, 14), A("across end", 18, 23), A("after", 21, 24), A("edge", 9.8, 12), A("edge end", 18, 20.2)]
    assert set(names(keep(caps, 10, 20))) == {"in", "edge", "edge end"}
    assert names(keep([A("cut", 1, 4), A("in", 11, 14)], 10, 0)) == ["in"]                     # only the start cut
    assert names(keep([{"text": "no end", "at": 12, "auto": True}], 10, 20)) == []             # can't tell where it stops
    assert names(keep([A("cut", 1, 4)], 10, 20)) == []                                          # never "still showing"

@pytest.mark.parametrize("speed", [0.5, 1, 1.5, 2])
def test_shifted_times(speed):
    k = keep([T("a", 12), A("b", 14, 16)], 10, 20, speed, shift=True)
    assert k[0]["at"] == round(2 / speed, 2) and (k[1]["at"], k[1]["until"]) == (round(4 / speed, 2), round(6 / speed, 2))
    assert keep([T("a", 2)], 10, 20, speed, shift=True)[0]["at"] == 0

def test_input_is_not_changed():
    caps = [T("b", 12), T("a", 1)]; before = [dict(c) for c in caps]; keep(caps, 10, 20, 2, True); assert caps == before

def test_served():
    e = {"trimStart": 10, "trimEnd": 20, "captions": [T("old", 1), T("two", 3), A("cut", 1, 4), A("in", 12, 13)]}
    assert names(served(e)) == ["two", "in"] and names(served(e, False)) == ["two"] and served({}) == []
    r = {"rendered": True, "trimStart": 0, "trimEnd": 0, "captions": [T("early", 0), T("late", 0), T("x", 2)]}
    assert names(served(r)) == ["late", "x"]                                                   # two at 0: only the last was ever visible

def test_existing_automatic_captions():
    src, shown = "/media/a.mp4", "/media/b.mp4"
    assert auto_from_shown({"kept": True, "src": src}, shown, None, None) and auto_from_shown({"src": shown}, shown, None, None)
    assert auto_from_shown({"src": src}, shown, 30.0, 30.2) and not auto_from_shown({"src": src}, shown, 30, 20)
    for a, b in ((None, 30), (30, None), (None, None), (0, 0), ("x", 30)): assert not auto_from_shown({"src": src}, shown, a, b)
    assert not auto_from_shown(None, shown, None, None)

def test_render_uses_it():
    from app import render
    got = render.shift_captions({"trimStart": 10, "trimEnd": 20, "speed": 2, "captions": [T("cut", 1), T("two", 3), T("in", 12), T("after", 30)]})
    assert names(got) == ["two", "in"] and [c["at"] for c in got] == [0, 1.0] and render.shift_captions(None) == []

def test_edit_json_uses_it():
    from app.post_edit import edit_json
    e = {"trimStart": 10, "trimEnd": 20, "captions": [A("cut", 1, 4), A("in", 12, 13)]}
    assert names(edit_json(e)["captions"]) == ["in"] and edit_json(e, None, False)["captions"] == [] and len(e["captions"]) == 2


# ---- with the app ----
def _worker(monkeypatch, segs, during=None):
    import json, subprocess
    from app import captions as CAP, render
    used = []
    def fake(cmd, **kw):
        if "-oj" in cmd:
            with open(cmd[cmd.index("-of") + 1] + ".json", "w") as fh: json.dump({"transcription": [{"offsets": {"from": a * 1000, "to": b * 1000}, "text": t} for t, a, b in segs]}, fh)
            if during: during()
        return subprocess.CompletedProcess(cmd, 0)
    monkeypatch.setattr(CAP, "capable", lambda: True); monkeypatch.setattr(CAP.subprocess, "run", fake)
    monkeypatch.setattr(CAP, "whisper_bin", lambda: "/bin/true"); monkeypatch.setattr(CAP, "whisper_model", lambda: "/dev/null")
    monkeypatch.setattr(render, "FFMPEG", "/bin/true"); monkeypatch.setattr(render, "path_of", lambda url: used.append(url) or "/dev/null")
    return CAP, used

def _post(edit, url="/media/aaaa0000orig.mp4"):
    from app import models as M
    from app.db import SessionLocal
    with SessionLocal() as db:
        db.add(M.Post(id="cr1", author_id="usr_riya", kind="motion", text="t", media_url=url, media_kind="video", audience="public", at=M.now_ms(), edit=edit)); db.commit()

def _edit():
    from app import models as M
    from app.db import SessionLocal
    with SessionLocal() as db: return db.get(M.Post, "cr1").edit

def _set(**kw):
    from app import models as M
    from app.db import SessionLocal
    with SessionLocal() as db:
        p = db.get(M.Post, "cr1")
        for k, v in kw.items(): setattr(p, k, v)
        db.commit()

SEGS = [("cut words", 1, 4), ("kept words", 12, 14), ("late words", 25, 27)]

def test_made_for_a_trimmed_post(client, riya, admin, monkeypatch):
    from tests.test_v5 import set_features
    set_features(client, admin, autoCaptions=True); CAP, used = _worker(monkeypatch, SEGS); _post({"trimStart": 10, "trimEnd": 20, "speed": 1})
    assert client.post("/posts/cr1/captions/auto", headers=riya).json()["status"] == "queued"; CAP.run_pending()
    assert names(_edit()["captions"]) == ["kept words"]

def test_made_after_the_render_from_what_is_shown(client, riya, admin, monkeypatch):
    from tests.test_v5 import set_features
    set_features(client, admin, autoCaptions=True); CAP, used = _worker(monkeypatch, [("kept words", 2, 4)])
    _post({"rendered": True, "trimStart": 0, "trimEnd": 0, "source": "/media/aaaa0000orig.mp4"}, "/media/bbbb0000out.mp4")
    client.post("/posts/cr1/captions/auto", headers=riya); CAP.run_pending()
    assert used == ["/media/bbbb0000out.mp4"] and names(client.get("/posts/cr1", headers=riya).json()["edit"]["captions"]) == ["kept words"]

def test_render_finishing_meanwhile_makes_them_again(client, riya, admin, monkeypatch):
    from tests.test_v5 import set_features
    set_features(client, admin, autoCaptions=True); done = []
    def finish():
        if not done: done.append(1); _set(media_url="/media/bbbb0000out.mp4", edit={"rendered": True, "trimStart": 0, "trimEnd": 0, "captions": []})
    CAP, used = _worker(monkeypatch, SEGS, finish); _post({"trimStart": 10, "trimEnd": 20})
    client.post("/posts/cr1/captions/auto", headers=riya); CAP.run_pending(1)
    assert _edit()["captions"] == []; CAP.run_pending(1)
    assert used == ["/media/aaaa0000orig.mp4", "/media/bbbb0000out.mp4"] and client.get("/posts/cr1/captions", headers=riya).json()["status"] == "done"

@pytest.mark.parametrize("secs,shown", [((30, 20), []), ((30, 30), ["cut words"]), ((None, 20), [])])
def test_existing_post_is_not_rewritten_only_shown_differently(client, riya, secs, shown):
    from app import models as M
    from app.db import SessionLocal
    with SessionLocal() as db:
        for i, s in (("aaaa0000orig", secs[0]), ("bbbb0000out", secs[1])): db.add(M.MediaFile(id=i, owner_id="usr_riya", mime="video/mp4", kind="video", size=1, public=True, duration_sec=s))
        db.add(M.KV(ns="captions", key="cr1", value={"postId": "cr1", "src": "/media/aaaa0000orig.mp4", "status": "done"})); db.commit()
    _post({"rendered": True, "trimStart": 0, "trimEnd": 0, "captions": [A("cut words", 1, 4), T("typed", 2)]}, "/media/bbbb0000out.mp4")
    assert names(client.get("/posts/cr1", headers=riya).json()["edit"]["captions"]) == shown + ["typed"]
    assert len(_edit()["captions"]) == 2 and len(client.get("/posts/cr1/captions", headers=riya).json()["captions"]) == 2     # the author's editor still has both


def test_render_shifts_a_hook_caption_until_and_drops_one_that_ended():
    from app.render import shift_captions
    hook = {"text": "Wait for it", "at": 0, "until": 3, "style": "pop"}
    assert [(c["at"], c["until"]) for c in shift_captions({"captions": [hook], "trimStart": 2, "trimEnd": 10, "speed": 1})] == [(0, 1)]
    assert [(c["at"], c["until"]) for c in shift_captions({"captions": [hook], "trimStart": 1, "trimEnd": 10, "speed": 2})] == [(0, 1)]
    assert shift_captions({"captions": [hook], "trimStart": 4, "trimEnd": 10, "speed": 1}) == []
