"""R187 one placement rule for every layer (text, sticker, icon, image overlay), shared by the app's preview and every export (photo with
Pillow, video with FFmpeg). The app's copy is mobile/src/lib/placement.ts; both are checked against tests/fixtures/placement_cases.json,
so a layer lands on the same pixels in the preview, the saved photo, the download and the published video.

A layer has its size as a part of the picture's width (`size`, before `scale`), and either
  - an `anchor` (tl tc tr ml mc mr bl bc br): its box touches that edge of the safe area (`margin`, a part of the shorter side), or
  - no anchor: `x`, `y` are where its centre is (0..1 of width and height), as every layer saved before R187.
`scale` multiplies the size; `rot` (degrees, clockwise) turns the box around its centre. Pure: numbers in, numbers out."""
ANCHORS = ("tl", "tc", "tr", "ml", "mc", "mr", "bl", "bc", "br")
MARGIN = 0.05


def place(layer: dict, W: float, H: float, aspect: float = 1.0) -> dict:
    """→ {cx, cy, w, h, rot} in pixels. aspect: the layer's own height / width (text and images know theirs)."""
    scale = float(layer.get("scale", 1) or 1)
    w = float(layer.get("size", 0.2) or 0.2) * W * scale
    h = w * (aspect if aspect > 0 else 1.0)
    a = layer.get("anchor")
    if a in ANCHORS:
        m = float(layer.get("margin", MARGIN)) * min(W, H)
        col, row = "lcr".index(a[1]) if a[1] in "lcr" else 1, "tmb".index(a[0])
        cx = (m + w / 2, W / 2, W - m - w / 2)[col]
        cy = (m + h / 2, H / 2, H - m - h / 2)[row]
    else:
        cx, cy = min(max(float(layer.get("x", 0.5)), 0.0), 1.0) * W, min(max(float(layer.get("y", 0.5)), 0.0), 1.0) * H
    return {"cx": round(cx, 3), "cy": round(cy, 3), "w": round(w, 3), "h": round(h, 3), "rot": float(layer.get("rot", 0) or 0)}


def top_left(p: dict) -> tuple[int, int]:
    """Where to paste the (already turned) box: its centre stays at (cx, cy) whatever the rotation made its size."""
    return round(p["cx"] - p["w"] / 2), round(p["cy"] - p["h"] / 2)
