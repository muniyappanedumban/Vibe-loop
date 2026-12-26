"""Cuts the subject out of a photo: `python photo_cut.py in.png out.png` (social_more runs it as its own process, so a picture that is too hard can be stopped).
OpenCV GrabCut, nothing leaves the server. Exit code 3: nothing stands out. Assumes the subject is around the middle.
With a seventh word, the path of the file of the pack "cutout" (engine_packs.py), the subject is found with that file instead: softer edges, also at hair, and anywhere in the picture."""
import sys
SIDE, LOOK = 512, 320      # the sticker's longest side; the size the subject is looked for in


def with_rim(pic, rim):
    """A white border round the subject, as wide as a sticker's: rim 0 to 10, at twice that many points of a 512 picture."""
    import cv2, numpy as np
    r = round(rim * 1.9 * max(pic.shape[:2]) / 512)
    if r < 1: return pic
    p = np.zeros((pic.shape[0] + 2 * r + 4, pic.shape[1] + 2 * r + 4, 4), np.uint8); p[r + 2:-r - 2, r + 2:-r - 2] = pic
    a = p[..., 3:].astype(np.float32) / 255; wide = cv2.dilate(p[..., 3], cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))).astype(np.float32)
    return np.dstack([(p[..., :3] * a + 255 * (1 - a)).round().astype(np.uint8), np.maximum(cv2.GaussianBlur(wide, (3, 3), 0), p[..., 3]).astype(np.uint8)])


def fine_mask(img, file):
    """How much each point belongs to the subject, 0 to 1, in the picture's own size; None when nothing stands out. Looked at in 256 x 256:
    100 MB less than the 320 it was made for, and as good on the pictures we compared."""
    import cv2, numpy as np
    s = cv2.resize(img, (256, 256), interpolation=cv2.INTER_AREA)[:, :, ::-1].astype(np.float32); s = (s / max(1.0, float(s.max())) - (0.485, 0.456, 0.406)) / (0.229, 0.224, 0.225)
    net = cv2.dnn.readNetFromONNX(file); net.setInput(s.astype(np.float32).transpose(2, 0, 1)[None]); m = net.forward(net.getUnconnectedOutLayersNames()[0])[0, 0]
    if m.max() < 0.5 or not 0.005 <= (m > 0.5).mean() <= 0.97: return None
    return np.clip(cv2.resize(m, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_CUBIC), 0, 1)


def cut_fine(img, file, side=SIDE, sense=18):
    """As cut_out, with the file."""
    import cv2, numpy as np
    k = side / max(img.shape[:2]); img = cv2.resize(img, (max(1, round(img.shape[1] * k)), max(1, round(img.shape[0] * k))), interpolation=cv2.INTER_AREA) if k < 1 else img
    if min(img.shape[:2]) < 32 or (m := fine_mask(img, file)) is None: return None
    low = min(0.6, max(0.02, 0.1 + (sense - 18) / 100)); a = (np.clip((m - low) / (0.9 - low), 0, 1) * 255).round().astype(np.uint8)      # higher cuts closer
    ys, xs = np.where(a > 8); return np.dstack([img, a])[ys.min():ys.max() + 1, xs.min():xs.max() + 1] if len(xs) else None


def cut_out(img, side=SIDE, sense=18):
    """BGR picture → BGRA of at most SIDE: the subject, the rest see-through. None when nothing stands out."""
    import cv2, numpy as np
    def fit(x, side):
        k = side / max(x.shape[:2]); return cv2.resize(x, (max(1, round(x.shape[1] * k)), max(1, round(x.shape[0] * k))), interpolation=cv2.INTER_AREA) if k < 1 else x
    img = fit(img, side); small = fit(img, LOOK); h, w = small.shape[:2]
    if min(h, w) < 32 or small.reshape(-1, 3).std(axis=0).max() < 4: return None      # one plain colour
    grain = np.random.default_rng(7).integers(-3, 4, small.shape)      # flat areas (logos, screenshots) otherwise make GrabCut run for minutes
    seen = np.clip(small.astype(np.int16) + grain, 0, 255).astype(np.uint8); mask = np.zeros((h, w), np.uint8); mx, my = max(1, w // 20), max(1, h // 20)
    try: cv2.grabCut(seen, mask, (mx, my, w - 2 * mx, h - 2 * my), np.zeros((1, 65)), np.zeros((1, 65)), 4, cv2.GC_INIT_WITH_RECT)
    except cv2.error: return None
    fg = np.isin(mask, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.uint8); n, lab, st, _ = cv2.connectedComponentsWithStats(fg)
    if n < 2: return None
    big = st[1:, cv2.CC_STAT_AREA].max(); fg = np.isin(lab, [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] >= big / 8]).astype(np.uint8)
    if not 0.02 <= fg.mean() <= 0.97: return None
    step = round((sense - 18) / 10)      # higher cuts closer, lower keeps a little more
    if step: fg = (cv2.erode if step > 0 else cv2.dilate)(fg, np.ones((3, 3), np.uint8), iterations=abs(step))
    if not fg.any(): return None
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)); a = cv2.GaussianBlur(cv2.resize(fg * 255, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_LINEAR), (5, 5), 0)
    ys, xs = np.where(a > 8); return np.dstack([img, a])[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


if __name__ == "__main__":
    import cv2
    more = [int(x) for x in sys.argv[3:6]]; ask = (min(1600, max(SIDE, more[0])) if more else SIDE, more[2] if len(more) > 2 else 18); img = cv2.imread(sys.argv[1], cv2.IMREAD_COLOR)
    out = None
    if len(sys.argv) > 6:
        try: out = cut_fine(img, sys.argv[6], *ask)
        except cv2.error as e: print(e, file=sys.stderr)      # a file this OpenCV can't read: today's way
    if out is None: out = cut_out(img, *ask)
    if out is not None and len(more) > 1: out = with_rim(out, more[1])
    sys.exit(3 if out is None else 0 if cv2.imwrite(sys.argv[2], out) else 1)
