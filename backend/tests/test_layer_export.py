"""R187 golden-image tests (owner's key check): what is in the EXPORTED photo, measured on its pixels, not the preview. A red square
(image overlay) and a text line are burned in; the drawn pixels' centre and size must match placement.place() for all 9 anchors,
a custom position, rotation and scale, at three picture shapes. The app's preview uses the same rule (mobile placement.test.ts)."""
import math
import pytest
from PIL import Image
from app.layer_export import burn
from app.placement import place, ANCHORS

SHAPES = [(1080, 1920), (1080, 1080), (1920, 1080)]
RED = Image.new("RGBA", (100, 100), (255, 0, 0, 255))
TOL = 2.0          # pixels: resampling at the edges


def found(img: Image.Image, test) -> tuple[float, float, int, int]:
    """Centre (of the bounding box) and size of the pixels where test(r, g, b) holds."""
    mask = Image.new("L", img.size); mp, ip = mask.load(), img.convert("RGB").load()
    W, H = img.size
    for y in range(H):
        for x in range(W):
            if test(*ip[x, y]): mp[x, y] = 255
    bb = mask.getbbox(); assert bb, "nothing was drawn"
    return (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2, bb[2] - bb[0], bb[3] - bb[1]


red = lambda r, g, b: r > 180 and g < 90 and b < 90          # noqa: E731


def export(W, H, layer, tile=RED):
    img, skipped = burn(Image.new("RGB", (W, H), "white"), [layer], lambda v: tile)
    assert skipped == []; return img


@pytest.mark.parametrize("W,H", SHAPES)
@pytest.mark.parametrize("anchor", ANCHORS)
def test_every_anchor_lands_where_the_preview_puts_it(W, H, anchor):
    layer = {"kind": "image", "value": "red square", "src": "/media/red.png", "anchor": anchor, "size": 0.2}
    cx, cy, w, h = found(export(W, H, layer), red); p = place(layer, W, H, 1.0)
    assert abs(cx - p["cx"]) <= TOL and abs(cy - p["cy"]) <= TOL, (cx, cy, p)
    assert abs(w - p["w"]) <= TOL and abs(h - p["h"]) <= TOL, (w, h, p)


@pytest.mark.parametrize("W,H", SHAPES)
def test_a_custom_position_and_a_bigger_scale(W, H):
    layer = {"kind": "image", "value": "red square", "src": "/media/red.png", "x": 0.3, "y": 0.7, "size": 0.1, "scale": 2}
    cx, cy, w, _ = found(export(W, H, layer), red); p = place(layer, W, H, 1.0)
    assert abs(cx - 0.3 * W) <= TOL and abs(cy - 0.7 * H) <= TOL and abs(w - 0.2 * W) <= TOL, (cx, cy, w, p)


@pytest.mark.parametrize("rot", [30, 45, -60, 90])
def test_rotation_turns_about_the_centre(rot):
    W, H = 1080, 1920; layer = {"kind": "image", "value": "red square", "src": "/media/red.png", "x": 0.5, "y": 0.4, "size": 0.2, "rot": rot}
    cx, cy, w, h = found(export(W, H, layer), red); s = 0.2 * W; t = math.radians(rot)
    turned = s * (abs(math.cos(t)) + abs(math.sin(t)))        # the bounding box of a turned square
    assert abs(cx - 0.5 * W) <= TOL and abs(cy - 0.4 * H) <= TOL, (cx, cy)
    assert abs(w - turned) <= 2 * TOL and abs(h - turned) <= 2 * TOL, (w, h, turned)


def test_text_is_fitted_to_its_box_at_its_anchor():
    W, H = 1080, 1920; layer = {"kind": "text", "value": "VIBE", "anchor": "bc", "size": 0.5, "color": "#FF0000"}
    img = export(W, H, layer); cx, cy, w, h = found(img, red)
    tile = __import__("app.layer_export", fromlist=["tile_for"]).tile_for(layer, lambda v: None); p = place(layer, W, H, tile.height / tile.width)
    assert abs(cx - p["cx"]) <= 0.03 * p["w"] and w <= p["w"] + TOL and w >= 0.8 * p["w"], (cx, w, p)   # the glyphs fill their box, centred
    assert p["cy"] - p["h"] / 2 - TOL <= cy <= p["cy"] + p["h"] / 2 + TOL and cy > H / 2                # in the bottom safe area


def test_what_cannot_be_drawn_is_named_not_guessed():
    img, skipped = burn(Image.new("RGB", (100, 100), "white"), [{"kind": "emoji", "value": "x", "x": 0.5, "y": 0.5}, {"kind": "image", "value": "gone", "src": "/media/gone.png", "x": 0.5, "y": 0.5}], lambda v: None)
    assert skipped == [0, 1] and img.getpixel((50, 50))[:3] == (255, 255, 255)
