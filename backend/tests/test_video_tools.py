"""R171 video tools: colour, rotate and quality reach ffmpeg only as fixed, bounded numbers; nothing set = exactly the old command."""
from app import render


def test_filter_bounded_and_off_is_nothing():
    assert render.video_tools_filter({}) == ""
    f = render.video_tools_filter({"bright": 5, "saturation": -1, "rotate": 90})
    assert "brightness=0.250" in f and "saturation=0.000" in f and f.endswith("transpose=1")
    assert render.video_tools_filter({"rotate": 45, "bright": "x"}) == ""


def test_quality_and_unchanged_default():
    base = render.build_cmd("in.mp4", "o.mp4", {}, False)
    assert base[base.index("-crf") + 1] == "23" and "eq=" not in base[base.index("-vf") + 1]
    assert render.build_cmd("in.mp4", "o.mp4", {"quality": "hd"}, False)[render.build_cmd("in.mp4", "o.mp4", {"quality": "hd"}, False).index("-crf") + 1] == "20"
