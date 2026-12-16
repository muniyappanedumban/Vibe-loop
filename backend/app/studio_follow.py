"""Creator Studio: the picture follows a face or a thing (studioTools.project.parts.follow). The person taps it once; from there it is followed by
how the picture itself moves (OpenCV, Apache-2.0). Nobody is recognised, nothing is learned or kept, and no model file is needed. When it is hidden
for a moment the last place holds; when it is seen again the picture goes on with it."""
W_SMALL, RATE, MOST_SEC, POINTS = 240, 10, 300, 40


def small(w: int, h: int) -> tuple[int, int]:
    """The size the steps are looked at in."""
    k = W_SMALL / min(w, h); return max(2, round(w * k / 2) * 2), max(2, round(h * k / 2) * 2)


def on_picture(x: float, y: float, stage: float, pic: float, whole: bool) -> tuple[float, float]:
    """Where on the filmed picture a tap on the screen was. stage, pic: width by height. whole: all of the picture was shown, with room around it."""
    k = pic / stage
    if (k > 1) != whole: x = 0.5 + (x - 0.5) / k      # its sides run out of the stage, or leave room in it
    else: y = 0.5 + (y - 0.5) * k
    return min(1.0, max(0.0, x)), min(1.0, max(0.0, y))


def _walk(frames, order, x: float, y: float) -> dict[int, tuple[float, float]]:
    import cv2, numpy as np
    H, W = frames.shape[1:3]; r = max(10, round(min(W, H) * 0.11)); out = {order[0]: (x, y)}
    def box(cx, cy, q): return max(0, int(cx - q)), max(0, int(cy - q)), min(W, int(cx + q) + 1), min(H, int(cy + q) + 1)
    def marks(g, cx, cy):
        a, b, c, d = box(cx, cy, r); m = np.zeros((H, W), np.uint8); m[b:d, a:c] = 255
        return cv2.goodFeaturesToTrack(g, 60, 0.01, 3, mask=m) if c - a > 4 and d - b > 4 else None
    prev = np.ascontiguousarray(frames[order[0]]); pts = marks(prev, x, y); a, b, c, d = box(x, y, r); first = prev[b:d, a:c].copy(); off = (x - a, y - b); plain = first.std() < 4
    for k in order[1:]:
        g = np.ascontiguousarray(frames[k]); ok = False
        if pts is not None and len(pts) >= 4:
            q, s1, _ = cv2.calcOpticalFlowPyrLK(prev, g, pts, None, winSize=(21, 21), maxLevel=3); back, s2, _ = cv2.calcOpticalFlowPyrLK(g, prev, q, None, winSize=(21, 21), maxLevel=3)
            good = (s1.ravel() == 1) & (s2.ravel() == 1) & (np.abs(back - pts).reshape(-1, 2).max(1) < 1.0)
            if good.sum() >= max(4, len(pts) * 0.3):
                mv = (q - pts).reshape(-1, 2)[good]; mid = np.median(mv, 0); near = np.abs(mv - mid).max(1) < 4
                x, y = min(W - 1, max(0, x + mid[0])), min(H - 1, max(0, y + mid[1])); pts = q[good][near].reshape(-1, 1, 2); ok = True
                if len(pts) < 12: pts = marks(g, x, y)
        if not ok:      # hidden, or another picture: look for what was tapped, else wait where it was
            pts = None
            if not plain:
                m = cv2.matchTemplate(g, first, cv2.TM_CCOEFF_NORMED); _, best, _, at = cv2.minMaxLoc(m)
                if best > 0.75: x, y = at[0] + off[0], at[1] + off[1]; pts = marks(g, x, y)
        out[k] = (x, y); prev = g
    return out


def track(frames, first: int, x: float, y: float) -> list[tuple[float, float]]:
    """frames: grey pictures (n, h, w). x, y: the tap, 0 to 1, on picture `first`. → its place on every picture, 0 to 1, calm enough to look at."""
    import numpy as np
    n, H, W = frames.shape; first = min(n - 1, max(0, first)); at = {**_walk(frames, range(first, n), x * W, y * H), **_walk(frames, range(first, -1, -1), x * W, y * H)}
    a = np.array([at[i] for i in range(n)], dtype=float) / (W, H); k = min(7, n if n % 2 else n - 1)
    if k >= 3: a = np.stack([np.convolve(np.pad(a[:, j], k // 2, mode="edge"), np.ones(k) / k, "valid") for j in (0, 1)], 1)
    return [(float(p), float(q)) for p, q in a]


def thin(path: list[tuple[float, float, float]], most: int = POINTS) -> list[tuple[float, float, float]]:
    """(seconds, x, y): only the points where the way really bends, never more than the engine takes."""
    def cut(tol):
        keep, stack = {0, len(path) - 1}, [(0, len(path) - 1)]
        while stack:
            i, j = stack.pop(); (t0, x0, y0), (t1, x1, y1) = path[i], path[j]; far, at = tol, None
            for m in range(i + 1, j):
                t, x, y = path[m]; s = (t - t0) / max(1e-6, t1 - t0); e = max(abs(x0 + (x1 - x0) * s - x), abs(y0 + (y1 - y0) * s - y))
                if e > far: far, at = e, m
            if at is not None: keep.add(at); stack += [(i, at), (at, j)]
        return [path[i] for i in sorted(keep)]
    tol = 0.004; out = cut(tol)
    while len(out) > most: tol *= 1.5; out = cut(tol)
    return out


def crop(path: list[tuple[float, float, float]], pic: float, film: float, zoom: float, fill: bool) -> str:
    """The part of the picture around it, as one step of the engine. pic, film: width by height."""
    w, h = (min(1, film / pic), min(1, pic / film)) if fill else (1.0, 1.0)
    z = max(zoom, 1.3 if w > 0.85 and h > 0.85 else 1.0); w, h = w / z, h / z
    def way(j):
        s = f"{path[0][j]:.4f}"
        for a, b in zip(path, path[1:]):
            if abs(b[j] - a[j]) > 1e-4: s += f"{b[j] - a[j]:+.4f}*clip((t-{a[0]:.3f})/{max(0.01, b[0] - a[0]):.3f},0,1)"
        return s
    return f"format=yuv444p,crop=w='trunc(iw*{w:.4f}/2)*2':h='trunc(ih*{h:.4f}/2)*2':x='clip(iw*({way(1)})-ow/2,0,iw-ow)':y='clip(ih*({way(2)})-oh/2,0,ih-oh)'"
