"""CodeQL round 3: command-line injection (render.run) and path injection (hls, local_ai, media_cases, media_sizes)."""
import os, pytest
from fastapi import HTTPException
from app import render, local_ai


def test_run_refuses_other_programs_and_strings(monkeypatch):
    monkeypatch.setattr(render, "FFMPEG", "/x/ffmpeg"); monkeypatch.setattr(render, "FFPROBE", "/x/ffprobe")
    for bad in ("/x/ffmpeg -i a b", ["/bin/sh", "-c", "id"], [], ["/x/ffmpeg", 3], ["/x/ffmpeg", "a\x00b"]):
        with pytest.raises(render.FFmpegError): render.safe_cmd(bad)
    assert render.safe_cmd(("/x/ffprobe", "-i", "a")) == ["/x/ffprobe", "-i", "a"]


def test_voice_stays_in_voices_dir(tmp_path, monkeypatch):
    (tmp_path / "hi.onnx").write_text("x"); (tmp_path.parent / "evil.onnx").write_text("x")
    monkeypatch.setenv("PIPER_VOICES", str(tmp_path))
    assert local_ai.voice("hi") == os.path.realpath(tmp_path / "hi.onnx")
    assert local_ai.voice("../evil") is None and local_ai.voice("zz") is None


def test_media_cases_answer_refuses_escape(tmp_path, monkeypatch):
    from app import media_cases, routes_media as RM
    monkeypatch.setattr(RM, "MEDIA_DIR", str(tmp_path))
    class F: kind, mime = "image", "image/png"
    with pytest.raises(HTTPException) as e: media_cases._answer(F(), "../../etc/passwd")
    assert e.value.status_code == 404


def test_redos_inputs_are_bounded():
    import time
    from app import claude_ai, help_center
    t0 = time.monotonic()
    claude_ai.scrub("1" + " " * 200_000 + "x"); help_center.miss_words(None, "1" + "-" * 200_000 + "x")
    assert time.monotonic() - t0 < 2
