"""Voice changer: the pitch really changes, the length doesn't, and nothing happens while it is off."""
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
