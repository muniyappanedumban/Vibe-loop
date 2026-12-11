"""R187 DRAW layers (features.drawLayers, OFF): golden tests on the EXPORTED pixels. A drawing is burned into the picture by the same
path as every other layer (layer_export.burn → tile_placed), so these tests read the saved photo's pixels, at points where the
stroke must or must not be, and check the rules that refuse a bad drawing (layers.check)."""
import pytest
from fastapi import HTTPException
from PIL import Image
from app.layer_export import burn
from app.layers import Sticker, check

W = H = 1000      # the picture; a box of size 0.8 is 800 px wide, from x=100 to x=900


def draw(strokes, size=0.8, aspect=1.0, **extra):
    return {"kind": "draw", "value": "draw", "aspect": aspect, "size": size, "x": 0.5, "y": 0.5, "strokes": strokes, **extra}


def stroke(tool, pts, color="#FF0000", width=0.05, opacity=1):
    return {"tool": tool, "color": color, "width": width, "opacity": opacity, "points": pts}


def export(layer):
    img, skipped = burn(Image.new("RGB", (W, H), "white"), [layer])
    assert skipped == []; return img


def near(img, x, y, rgb, tol=3, reach=2):
    """Some pixel within `reach` of (x, y) has these colours (the stroke's anti-aliased edge may sit a pixel off)."""
    return any(all(abs(a - b) <= tol for a, b in zip(px(img, x + dx, y + dy)[:3], rgb))
               for dx in range(-reach, reach + 1) for dy in range(-reach, reach + 1))


RED, WHITE = (255, 0, 0), (255, 255, 255)


def px(img, x, y):
    """The colour of one pixel (the burned picture is RGBA; the colour channels are what a person sees)."""
    return img.getpixel((x, y))[:3]


def test_a_pen_line_is_drawn_where_it_is_and_nowhere_else():
    img = export(draw([stroke("pen", [[0, 0.5], [1, 0.5]], width=0.05)]))
    assert near(img, 500, 500, RED)                       # the middle of the line
    assert near(img, 300, 500, RED) and near(img, 700, 500, RED)
    assert px(img, 500, 470) == WHITE              # 30 px above it: outside the stroke
    assert px(img, 60, 500) == WHITE               # left of the box (its edge is x=100): nothing
    assert px(img, 950, 500) == WHITE              # right of the box: nothing


def test_the_stroke_width_is_a_part_of_the_box_width():
    thin = export(draw([stroke("pen", [[0, 0.5], [1, 0.5]], width=0.01)]))
    thick = export(draw([stroke("pen", [[0, 0.5], [1, 0.5]], width=0.05)]))
    assert px(thick, 500, 508) == RED and px(thin, 500, 508) == WHITE    # 8 px off the centre: only the thick one
    assert px(thin, 500, 500) == RED                                                # the centre line is always there


def test_a_highlighter_is_a_40_percent_veil_and_opacity_is_its_own():
    veil = export(draw([stroke("highlighter", [[0, 0.5], [1, 0.5]], width=0.05)]))
    half = export(draw([stroke("pen", [[0, 0.5], [1, 0.5]], width=0.05, opacity=0.5)]))
    assert all(abs(a - b) <= 3 for a, b in zip(px(veil, 500, 500), (255, 153, 153)))     # 40% red over white
    assert all(abs(a - b) <= 3 for a, b in zip(px(half, 500, 500), (255, 128, 128)))     # 50% red over white


def test_a_rectangle_is_an_outline_and_a_circle_is_a_ring():
    rect = export(draw([stroke("rect", [[0.1, 0.1], [0.9, 0.9]], width=0.02)]))    # corners at x 180..820 (box 100..900)
    assert near(rect, 186, 500, RED, reach=4)                                       # the left edge
    assert px(rect, 500, 500) == WHITE                                       # the inside is empty
    ring = export(draw([stroke("circle", [[0.2, 0.2], [0.8, 0.8]], width=0.02)]))   # a circle of diameter 480 centred on (500, 500)
    assert near(ring, 262, 500, RED, reach=4)
    assert px(ring, 500, 500) == WHITE


def test_an_arrow_has_its_head_at_the_end():
    img = export(draw([stroke("arrow", [[0, 0.5], [1, 0.5]], width=0.02)]))
    assert near(img, 500, 500, RED) and near(img, 896, 500, RED, reach=4)           # the shaft and the tip
    assert any(px(img, x, y) == RED for x in range(870, 896) for y in range(506, 530))   # a wing goes back and down


def test_a_flip_mirrors_the_drawing_in_the_box():
    left = {"kind": "draw", "value": "draw", "aspect": 1.0, "size": 0.8, "x": 0.5, "y": 0.5,
            "strokes": [stroke("pen", [[0, 0.5], [0.2, 0.5]], width=0.05)]}
    plain = export(left); mirrored = export({**left, "flipX": True})
    assert near(plain, 180, 500, RED) and px(plain, 820, 500) == WHITE
    assert near(mirrored, 820, 500, RED) and px(mirrored, 180, 500) == WHITE


def test_a_drawing_is_stored_in_the_same_layer_shape_as_the_others():
    out = check([Sticker(kind="draw", value="draw", x=0.5, y=0.5, size=0.5, aspect=1.0, strokes=[{"tool": "pen", "points": [[0, 0.5], [1, 0.5]]}])],
                False, placed=True, draw=True)
    assert out[0]["kind"] == "draw" and out[0]["strokes"][0]["points"] == [[0.0, 0.5], [1.0, 0.5]] and out[0]["aspect"] == 1.0


def _refused(items, **kw):
    with pytest.raises(HTTPException) as e: check(items, False, placed=True, draw=kw.get("draw", True))
    assert e.value.status_code == 400; return e.value.detail


def test_off_refuses_a_drawing_and_so_does_a_missing_shape_or_strokes():
    one = Sticker(kind="draw", value="draw", x=0.5, y=0.5, size=0.5, aspect=1.0, strokes=[{"tool": "pen", "points": [[0, 0], [1, 1]]}])
    _refused([one], draw=False)
    _refused([Sticker(kind="draw", value="draw", x=0.5, y=0.5, size=0.5, aspect=1.0)])        # no strokes
    _refused([Sticker(kind="draw", value="draw", x=0.5, y=0.5, size=0.5, strokes=[{"tool": "pen", "points": [[0, 0], [1, 1]]}])])   # no aspect


def test_a_shape_is_exactly_two_points_and_a_drawing_has_a_point_budget():
    _refused([Sticker(kind="draw", value="draw", x=0.5, y=0.5, size=0.5, aspect=1.0,
                      strokes=[{"tool": "rect", "points": [[0, 0], [0.5, 0.5], [1, 1]]}])])
    big = [{"tool": "pen", "points": [[0.001 * i, 0.5] for i in range(400)]} for _ in range(11)]       # 4400 points
    _refused([Sticker(kind="draw", value="draw", x=0.5, y=0.5, size=0.5, aspect=1.0, strokes=big)])


def test_a_bad_tool_colour_or_width_is_refused():
    base = dict(kind="draw", value="draw", x=0.5, y=0.5, size=0.5, aspect=1.0)
    with pytest.raises(Exception): Sticker(**base, strokes=[{"tool": "spray", "points": [[0, 0], [1, 1]]}])
    with pytest.raises(Exception): Sticker(**base, strokes=[{"tool": "pen", "width": 0.5, "points": [[0, 0], [1, 1]]}])
    with pytest.raises(Exception): Sticker(**base, strokes=[{"tool": "pen", "points": [[0, 0], [1.2, 1]]}])   # outside the box
    _refused([Sticker(**base, strokes=[{"tool": "pen", "color": "red", "points": [[0, 0], [1, 1]]}])])


@pytest.mark.parametrize("W,H", [(1000, 1000), (2000, 2000), (1080, 1920), (320, 568)])
def test_the_same_drawing_lands_at_the_same_place_at_any_size(W, H):
    """The box and the stroke are fractions of the picture, so the stroke's edges sit at the same fraction of the picture at any size
    and shape: a full phone picture, a square, a double size and a small one."""
    layer = {"kind": "draw", "value": "draw", "aspect": 1.0, "size": 0.8, "x": 0.5, "y": 0.5,
             "strokes": [stroke("pen", [[0, 0.5], [1, 0.5]], width=0.05)]}
    img = burn(Image.new("RGB", (W, H), "white"), [layer])[0]
    half = 0.05 * 0.8 * W / 2                                 # half the stroke's width, in pixels at this size
    assert px(img, W // 2, H // 2) == RED                      # the middle of the stroke
    assert px(img, W // 2, round(H / 2 - 1.6 * half)) == WHITE  # beyond the stroke's edge, above the middle
    assert px(img, round(0.15 * W), H // 2) == RED              # inside the stroke, a fraction of the way along
    assert px(img, round(0.05 * W), H // 2) == WHITE            # before the box's left edge (the box starts at 0.1 of the picture)


def test_an_erased_stroke_is_not_in_the_export():
    """The eraser (layerDoc.eraseFromLayer, in the app) saves the strokes without the one it removed; the export draws exactly what is saved."""
    top = stroke("pen", [[0, 0.2], [1, 0.2]]); bottom = stroke("pen", [[0, 0.8], [1, 0.8]])
    both = export({"kind": "draw", "value": "draw", "aspect": 1.0, "size": 0.8, "x": 0.5, "y": 0.5, "strokes": [top, bottom]})
    assert px(both, 500, 260) == RED and px(both, 500, 740) == RED
    erased = export({"kind": "draw", "value": "draw", "aspect": 1.0, "size": 0.8, "x": 0.5, "y": 0.5, "strokes": [bottom]})
    assert px(erased, 500, 260) == WHITE and px(erased, 500, 740) == RED


def test_no_more_than_ten_drawings_on_one_photo_and_each_photo_has_its_own():
    from app.layers import Sticker, check
    def items(n, photo=0): return [Sticker(kind="draw", value="draw", x=0.5, y=0.5, size=0.5, aspect=1.0, photo=photo,
                                            strokes=[{"tool": "pen", "points": [[0, 0.5], [1, 0.5]]}]) for _ in range(n)]
    assert len(check(items(10), False, placed=True, draw=True)) == 10
    with pytest.raises(HTTPException) as e: check(items(11), False, placed=True, draw=True)
    assert e.value.status_code == 400
    assert len(check(items(10, 0) + items(10, 1), False, placed=True, draw=True)) == 20   # ten on each of two photos is fine


def test_an_r90_drawing_becomes_one_draw_layer_per_photo_with_the_agreed_mapping():
    from app.layer_draw import from_r90
    R90 = [{"color": "#FF0000", "width": 36, "photo": 0, "points": [0.1, 0.5, 0.9, 0.5]},
           {"color": "#00FF00", "width": 4, "photo": 1, "points": [0.1, 0.1, 0.2, 0.2]},
           {"color": "bad", "width": 4, "photo": 0, "points": [0, 0, 1, 1]}]          # a bad colour is skipped
    L = from_r90(R90, 0, 1.5)
    assert L["kind"] == "draw" and L["photo"] == 0 and L["aspect"] == 1.5 and L["size"] == 1 and (L["x"], L["y"]) == (0.5, 0.5)
    assert L["strokes"] == [{"tool": "pen", "color": "#FF0000", "width": 0.1, "opacity": 1, "points": [[0.1, 0.5], [0.9, 0.5]]}]   # 36 / 360
    assert from_r90(R90, 1, 1)["strokes"][0]["color"] == "#00FF00"                       # only photo 1's strokes
    assert from_r90(R90, 5, 1) is None and from_r90("nope", 0, 1) is None


def test_the_converted_layer_passes_the_same_checks_as_a_new_one():
    from app.layer_draw import from_r90
    from app.layers import Sticker, check
    L = from_r90([{"color": "#FF0000", "width": 40, "photo": 0, "points": [0, 0, 1, 1] * 300}], 0, 1.0)   # 600 points: thinned to 400
    assert len(L["strokes"][0]["points"]) == 400 and L["strokes"][0]["points"][0] == [0, 0] and L["strokes"][0]["points"][-1] == [1, 1]
    out = check([Sticker(**{k: v for k, v in L.items() if k in ("kind", "value", "x", "y", "scale", "rot", "color", "photo", "size", "aspect", "strokes")})],
                False, placed=True, draw=True)
    assert out[0]["strokes"][0]["width"] == round(40 / 360, 4)
