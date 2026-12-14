"""R187 one drawing format: an old R90 drawing (post.canvas.drawing, DrawPad) becomes ONE draw layer per photo, the first time the author
opens that post to edit and saves it again (never on read, never for a saved or shared picture). Mapping, checked against CanvasDrawing.tsx:
R90's width is a fraction of 1/360 of the box (strokeWidth = width × box/360), so the draw width is R90 width / 360; the tool is a pen,
opacity 1, and the points are the same 0..1 pairs. The layer covers the photo (size 1, centred) at the photo's own height / width.
The app's copy is fromR90 in mobile/src/lib/layerDoc.ts; both are checked by tests/test_layer_draw.py."""
from .layers import DRAW_POINTS, MAX_POINTS_PER_STROKE, MAX_STROKES_PER_LAYER
import re

HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _pairs(flat) -> list[list[float]] | None:
    if not isinstance(flat, list) or len(flat) < 4 or len(flat) % 2: return None
    try: nums = [float(v) for v in flat]
    except (TypeError, ValueError): return None
    if any(not (0 <= v <= 1) for v in nums): return None
    return [[nums[i], nums[i + 1]] for i in range(0, len(nums), 2)]


def _thin(pts: list[list[float]], cap: int) -> list[list[float]]:
    """More points than a stroke may keep: an even pick that keeps the first and the last."""
    if len(pts) <= cap: return pts
    step = (len(pts) - 1) / (cap - 1)
    return [pts[int(i * step + 0.5)] for i in range(cap)]     # round half up, as the app (Math.round)


def from_r90(drawing, photo: int, aspect: float) -> dict | None:
    """One draw layer for this photo's R90 strokes, or None when it has none that are valid. Malformed strokes are skipped, never a crash."""
    if not isinstance(drawing, list): return None
    strokes, total = [], 0
    for s in drawing:
        if len(strokes) >= MAX_STROKES_PER_LAYER: break
        if not isinstance(s, dict) or int(s.get("photo", 0) or 0) != int(photo): continue
        if not HEX.match(str(s.get("color", ""))): continue
        pts = _pairs(s.get("points"))
        if not pts: continue
        pts = _thin(pts, MAX_POINTS_PER_STROKE)
        if total + len(pts) > DRAW_POINTS: break
        total += len(pts)
        width = min(0.2, max(0.002, float(s.get("width", 4) or 4) / 360))
        strokes.append({"tool": "pen", "color": s["color"], "width": round(width, 4), "opacity": 1, "points": pts})
    if not strokes: return None
    a = min(5.0, max(0.2, float(aspect or 1)))
    return {"kind": "draw", "value": "draw", "x": 0.5, "y": 0.5, "scale": 1, "rot": 0, "color": "#FFFFFF", "photo": int(photo),
            "size": 1, "aspect": round(a, 4), "strokes": strokes}
