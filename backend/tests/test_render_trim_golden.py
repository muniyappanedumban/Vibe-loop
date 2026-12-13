"""R171.16 (owner, 11 Dec: prove it): the saved video is really trimmed. A 6 s test clip with a 1 s to 3.5 s trim and 2x speed is
rendered with the worker's own command (render.build_cmd); the file that comes out is measured with ffprobe."""
import shutil, subprocess
import pytest
from app import render

need = pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="ffmpeg not installed")


def _clip(path: str, secs: int = 6):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc=size=320x240:rate=30:duration={secs}",
                    "-f", "lavfi", "-i", f"sine=frequency=440:duration={secs}", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", path], check=True)


def _secs(path: str) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


@need
@pytest.mark.parametrize("edit,want", [
    ({"trimStart": 1, "trimEnd": 3.5}, 2.5),                       # the trim is in the file, not only in the preview
    ({"trimStart": 1, "trimEnd": 3.5, "speed": 2}, 1.25),          # and the speed
    ({}, 6.0),                                                     # no edit: the whole clip
])
def test_the_saved_video_is_really_trimmed(tmp_path, monkeypatch, edit, want):
    monkeypatch.setattr(render, "FFMPEG", shutil.which("ffmpeg"))
    src, out = str(tmp_path / "in.mp4"), str(tmp_path / "out.mp4")
    _clip(src)
    subprocess.run(render.build_cmd(src, out, edit, True), check=True)
    assert abs(_secs(out) - want) <= 0.15, (edit, _secs(out))
