"""R171 video tools: colour, rotate and quality reach ffmpeg only as fixed, bounded numbers; nothing set = exactly the old command."""
from app import render


def test_filter_bounded_and_off_is_nothing():
    assert render.video_tools_filter({}) == ""
    f = render.video_tools_filter({"bright": 5, "saturation": -1})
    assert "brightness=0.250" in f and "saturation=0.000" in f
    assert render.video_tools_filter({"bright": "x"}) == "" and render.rotate_filter({"rotate": 45}) == ""
    vf = render.build_cmd("in.mp4", "o.mp4", {"rotate": 90}, False); vf = vf[vf.index("-vf") + 1]
    assert vf.startswith("transpose=1,scale=")      # rotated first: the height cap applies to the final frame


def test_quality_and_unchanged_default():
    base = render.build_cmd("in.mp4", "o.mp4", {}, False)
    assert base[base.index("-crf") + 1] == "23" and "eq=" not in base[base.index("-vf") + 1]
    assert render.build_cmd("in.mp4", "o.mp4", {"quality": "hd"}, False)[render.build_cmd("in.mp4", "o.mp4", {"quality": "hd"}, False).index("-crf") + 1] == "20"
