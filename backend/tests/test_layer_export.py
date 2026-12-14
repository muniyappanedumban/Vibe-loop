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


def quads(W=200, H=100):
    """Left-top red, right-top green, left-bottom blue, right-bottom yellow."""
    im = Image.new("RGB", (W, H)); px = im.load()
    for y in range(H):
        for x in range(W): px[x, y] = ((255, 0, 0) if y < H // 2 else (0, 0, 255)) if x < W // 2 else ((0, 255, 0) if y < H // 2 else (255, 255, 0))
    return im


def at(img, fx, fy):
    W, H = img.size; return img.convert("RGB").getpixel((min(W - 1, int(fx * W)), min(H - 1, int(fy * H))))


def test_turn_mirror_and_crop_follow_the_preview_order():
    from app.layer_export import apply_edit
    out, left = apply_edit(quads(), {"rotate": 90}); assert left == [] and out.size == (100, 200)
    assert at(out, 0.75, 0.25) == (255, 0, 0) and at(out, 0.25, 0.25) == (0, 0, 255)   # clockwise: the left-top corner goes to the right-top
    out, _ = apply_edit(quads(), {"flip": True}); assert at(out, 0.75, 0.25) == (255, 0, 0)
    out, _ = apply_edit(quads(), {"rotate": 90, "flip": True}); assert at(out, 0.25, 0.25) == (255, 0, 0)   # turn, then mirror
    out, _ = apply_edit(quads(), {"crop": {"x": 0.5, "y": 0.5, "w": 0.5, "h": 0.5}}); assert out.size == (100, 50) and at(out, 0.5, 0.5) == (255, 255, 0)


def test_light_is_the_same_overlay_and_a_filter_is_named_not_guessed():
    from app.layer_export import apply_edit
    out, left = apply_edit(Image.new("RGB", (10, 10), (100, 100, 100)), {"light": 0.5, "filter": "neon"})       # neon: a special lens
    r, g, b = at(out, 0.5, 0.5); assert abs(r - round(100 + (255 - 100) * 0.4)) <= 2 and left == ["filter"]
    out, _ = apply_edit(Image.new("RGB", (10, 10), (100, 100, 100)), {"light": -0.5}); assert abs(at(out, 0.5, 0.5)[0] - round(100 * (1 - 0.45))) <= 2


def test_layers_sit_on_the_cropped_picture_as_shown():
    from app.layer_export import apply_edit
    pic, _ = apply_edit(Image.new("RGB", (2000, 1000), "white"), {"crop": {"x": 0.25, "y": 0.0, "w": 0.5, "h": 1.0}})
    layer = {"kind": "image", "value": "red square", "src": "/media/red.png", "anchor": "tl", "size": 0.2}
    img, _ = burn(pic, [layer], lambda v: RED); cx, cy, w, h = found(img, red); p = place(layer, 1000, 1000, 1.0)
    assert img.size == (1000, 1000) and abs(cx - p["cx"]) <= TOL and abs(cy - p["cy"]) <= TOL


def test_a_picture_opened_from_a_file_is_closed_after_drawing(tmp_path):
    from app.layer_export import tile_for
    f = tmp_path / "logo.png"; Image.new("RGB", (4, 4), "red").save(f); im = Image.open(f)
    assert tile_for({"kind": "image", "value": "logo", "src": "/media/logo.png"}, lambda v: im).size == (4, 4) and im.fp is None



def test_every_simple_lens_matches_the_app():
    """The server's tints and washes are the app's own (mobile/src/components/Lens.tsx), entry for entry."""
    import os, re
    from app.layer_export import LENS_TINT, LENS_GRAD
    src = open(os.path.join(os.path.dirname(__file__), "..", "..", "mobile", "src", "components", "Lens.tsx")).read()
    tints = dict(re.findall(r"key: '(\w+)', name: '[^']*', t: '(rgba\([^)]*\))'", src))
    grads = {k: tuple(re.findall(r"'(rgba\([^)]*\))'", g)) for k, g in re.findall(r"key: '(\w+)', name: '[^']*', g: \[([^\]]*)\]", src)}
    tints.update(re.findall(r"case '(noir)': return <View [^\n]*?backgroundColor: '(rgba\([^)]*\))' \}\]", src))      # three more that are only a tint or a wash, drawn further down
    grads.update({k: tuple(re.findall(r"'(rgba\([^)]*\))'", g)) for k, g in re.findall(r"case '(warm|cool)': return <LinearGradient [^\n]*?colors=\{\[([^\]]*)\]\}", src)})
    assert tints == LENS_TINT and grads == LENS_GRAD, (set(tints) ^ set(LENS_TINT), set(grads) ^ set(LENS_GRAD))


def test_a_simple_lens_is_in_the_saved_photo_at_its_strength():
    from app.layer_export import apply_edit
    out, left = apply_edit(Image.new("RGB", (10, 10), (255, 255, 255)), {"filter": "slate"})          # rgba(60,70,90,0.35)
    assert left == [] and abs(at(out, 0.5, 0.5)[0] - round(255 + (60 - 255) * 0.35)) <= 2
    half, _ = apply_edit(Image.new("RGB", (10, 10), (255, 255, 255)), {"filter": "slate@0.5"})
    assert abs(half.convert("RGB").getpixel((5, 5))[0] - round(255 + (60 - 255) * 0.175)) <= 2
    wash, _ = apply_edit(Image.new("RGB", (10, 100), (255, 255, 255)), {"filter": "midnight"})        # clear at the top, dark at the bottom
    assert at(wash, 0.5, 0.0) == (255, 255, 255) and at(wash, 0.5, 0.99)[0] < 120



def test_a_special_lens_at_a_strength_is_named_not_half_applied():
    """vibeloop9's read of the intensity chips: only simple lenses take a strength; a special one is named, never drawn at full strength."""
    from app.layer_export import apply_edit
    out, left = apply_edit(Image.new("RGB", (10, 10), (255, 255, 255)), {"filter": "neon@0.5"})
    assert left == ["filter"] and at(out, 0.5, 0.5) == (255, 255, 255)


def test_the_light_veil_sits_above_the_lens_as_in_the_preview():
    """tab vibeloop6's read of 5cd31baaf: EditedMedia draws the lens, then the light veil over it."""
    from app.layer_export import apply_edit
    out, _ = apply_edit(Image.new("RGB", (10, 10), (255, 255, 255)), {"filter": "slate", "light": -0.5})
    lensed = 255 + (60 - 255) * 0.35                       # slate over white
    want = lensed * (1 - 0.45)                               # then black at 0.45 over that
    assert abs(at(out, 0.5, 0.5)[0] - round(want)) <= 2, (at(out, 0.5, 0.5), want)


def test_golden_opacity_and_flips_land_in_the_exported_picture():
    """R187: opacity and flipX/flipY are burned the way the layer shows: a flip in the layer's own frame (before its turn), opacity on its alpha."""
    from PIL import Image
    from app.layer_export import burn
    base = Image.new("RGB", (400, 400), "white")
    def arrow(flip=None, opacity=None):
        t = Image.new("RGBA", (100, 50), (0, 0, 0, 0)); t.paste((255, 0, 0, 255), (0, 0, 30, 50))           # red block on the left
        L = {"kind": "image", "value": "a", "src": "/media/a.png", "anchor": "mc", "size": 0.5, "x": 0.5, "y": 0.5}
        if flip: L[flip] = True
        if opacity is not None: L["opacity"] = opacity
        out, skipped = burn(base, [L], lambda v: t.copy()); assert skipped == []; return out.convert("RGB")
    red = lambda im, x, y: im.getpixel((x, y))[0] > 200 and im.getpixel((x, y))[1] < 60
    plain = arrow(); assert red(plain, 110, 200) and not red(plain, 290, 200)       # 200 px wide tile at 100..300: red on the left
    fx = arrow("flipX"); assert red(fx, 290, 200) and not red(fx, 110, 200)        # mirrored: red on the right
    half = arrow(opacity=0.5).getpixel((110, 200)); assert 120 < half[1] < 136 and half[0] > 250   # red at 50 % over white
