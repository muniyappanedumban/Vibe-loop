"""R187 golden test on the EXPORTED VIDEO (owner's key check): layers drawn by layer_export.tile_placed are overlaid by the real
timeline_render.build FFmpeg command; a frame of the output is measured. The red box must sit where placement.place() says (anchors,
custom, rotation, scale), only inside its time window. Skipped where FFmpeg isn't installed."""
import math, os, shutil, subprocess, tempfile
import pytest
from PIL import Image
from app.layer_export import tile_placed
from app.placement import place
from app.timeline_render import build

FF = shutil.which("ffmpeg")
pytestmark = pytest.mark.skipif(not FF, reason="ffmpeg not installed")
W, H = 1080, 1920
RED = Image.new("RGBA", (100, 100), (255, 0, 0, 255))
TOL = 4.0          # video: resampling and chroma subsampling blur an edge by a few pixels


@pytest.fixture(scope="module")
def clip():
    d = tempfile.mkdtemp(); src = os.path.join(d, "white.mp4")
    subprocess.run([FF, "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c=white:s={W}x{H}:d=3:r=25", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", src], check=True)
    yield d, src
    shutil.rmtree(d, ignore_errors=True)


def render(d, src, layers, at=0.5, until=2.5):
    ovs = []
    for i, layer in enumerate(layers):
        t = tile_placed(layer, W, H, lambda v: RED); assert t is not None
        p = os.path.join(d, f"t{i}.png"); t[0].save(p); ovs.append({"path": p, "x": t[1], "y": t[2], "at": at, "until": until})
    out = os.path.join(d, "out.mp4")
    cmd = build(FF, src, out, [], [], False, height=H, overlays=ovs)
    subprocess.run(cmd, check=True, capture_output=True)
    return out


def frame(d, video, t):
    png = os.path.join(d, f"f{t}.png")
    subprocess.run([FF, "-y", "-v", "error", "-ss", str(t), "-i", video, "-frames:v", "1", png], check=True)
    return Image.open(png).convert("RGB")


def red_box(img):
    mask = img.point(lambda v: v).convert("RGB"); px = mask.load(); w, h = img.size
    xs, ys = [], []
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            r, g, b = px[x, y]
            if r > 170 and g < 100 and b < 100: xs.append(x); ys.append(y)
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


@pytest.mark.parametrize("layer", [
    {"kind": "image", "value": "red square", "src": "/media/red.png", "anchor": "tl", "size": 0.2}, {"kind": "image", "value": "red square", "src": "/media/red.png", "anchor": "mc", "size": 0.2},
    {"kind": "image", "value": "red square", "src": "/media/red.png", "anchor": "br", "size": 0.2}, {"kind": "image", "value": "red square", "src": "/media/red.png", "anchor": "tr", "size": 0.15, "scale": 2},
    {"kind": "image", "value": "red square", "src": "/media/red.png", "x": 0.3, "y": 0.7, "size": 0.1},
], ids=["tl", "mc", "br", "tr-scale2", "custom"])
def test_the_exported_video_shows_the_layer_where_the_preview_puts_it(clip, layer):
    d, src = clip; out = render(d, src, [layer])
    bb = red_box(frame(d, out, 1.0)); assert bb, "the layer is missing from the video"
    p = place(layer, W, H, 1.0)
    cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
    assert abs(cx - p["cx"]) <= TOL and abs(cy - p["cy"]) <= TOL, (cx, cy, p)
    assert abs((bb[2] - bb[0]) - p["w"]) <= 2 * TOL, (bb, p)


def test_rotation_in_the_video_turns_about_the_centre(clip):
    d, src = clip; layer = {"kind": "image", "value": "red square", "src": "/media/red.png", "x": 0.5, "y": 0.5, "size": 0.2, "rot": 45}
    bb = red_box(frame(d, render(d, src, [layer]), 1.0)); s = 0.2 * W; turned = s * math.sqrt(2)
    assert abs((bb[0] + bb[2]) / 2 - W / 2) <= TOL and abs((bb[1] + bb[3]) / 2 - H / 2) <= TOL
    assert abs((bb[2] - bb[0]) - turned) <= 3 * TOL, (bb, turned)


def test_the_layer_is_only_there_in_its_time_window(clip):
    d, src = clip; out = render(d, src, [{"kind": "image", "value": "red square", "src": "/media/red.png", "anchor": "mc", "size": 0.2}], at=1.0, until=2.0)
    assert red_box(frame(d, out, 0.4)) is None and red_box(frame(d, out, 1.5)) is not None and red_box(frame(d, out, 2.6)) is None


def test_text_in_the_video_sits_at_its_anchor(clip):
    d, src = clip; layer = {"kind": "text", "value": "VIBE", "anchor": "bc", "size": 0.5, "color": "#FF0000"}
    t = tile_placed(layer, W, H); p = place(layer, W, H, t[0].height / t[0].width if not layer.get("rot") else 1)
    bb = red_box(frame(d, render(d, src, [layer]), 1.0)); assert bb
    assert abs((bb[0] + bb[2]) / 2 - W / 2) <= 0.03 * p["w"] and (bb[1] + bb[3]) / 2 > H * 0.8, bb
