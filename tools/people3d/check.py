"""The check of a made person: eyes, lids, mouth, likeness of the two halves, mesh, strands, age and frame. Only numpy, so a test can run it without Blender.
look(d) -> rows {id, ok, value, want, hint}. Measured on the head as it looks straight ahead; one unit is 10 cm."""
import numpy as np


def ball(e):
    A = np.c_[2 * e, np.ones(len(e))]; x = np.linalg.lstsq(A, (e ** 2).sum(1), rcond=None)[0]; return x[:3], float(np.sqrt(x[3] + x[:3] @ x[:3]))


def lids(v, d, side):
    """Opening between the lids in the middle of an eye, as a part of the ball's width, and how close the lid edge comes to the ball."""
    c, r = ball(d["rest"][d["eyes"][side]]); up, lo = (v[d["lids"][side][k]] for k in ("up", "low")); up, lo = (x[np.linalg.norm(d["rest"][i] - c, axis=1) < r * 1.13] for x, i in ((up, d["lids"][side]["up"]), (lo, d["lids"][side]["low"])))
    m = lambda x: np.sort(x[np.abs(x[:, 0] - c[0]) < r * .45][:, 2]); u, l = m(up), m(lo); gap = float((np.median(u) - np.median(l)) / (2 * r)) if len(u) and len(l) else -1.0
    return gap, float(np.linalg.norm(np.r_[up, lo] - c, axis=1).min() / r)


def look(d):
    """d: rest, poses {name: points}, faces, eyes {l, r: points}, lids, lips {up, low}, twin (the point on the other side), strands [arrays], person (the recipe), frame {top, left, right} or None"""
    R = []; row = lambda i, ok, value, want, hint: R.append({"id": i, "ok": bool(ok), "value": round(float(value), 4), "want": want, "hint": hint}); v = d["rest"]; p = d["person"]
    (cl, rl), (cr, rr) = (ball(v[d["eyes"][s]]) for s in "lr"); wide = float(np.ptp(v[d["head"]][:, 0]))
    row("eyesSame", abs(rl / rr - 1) < .02 and abs(cl[2] - cr[2]) < .02, abs(rl / rr - 1), "below 0.02", "Give both eyes the same size and height")
    g = [lids(v, d, s) for s in "lr"]; row("eyesOpen", all(.25 < a < .95 for a, _ in g), min(a for a, _ in g), "0.25 to 0.95", "Change eyeWide in rest"); row("lidsOnEyes", all(b > .90 for _, b in g), min(b for _, b in g), "above 0.90", "The lid goes into the eye: lower eyeSize")
    if "blink" in d["poses"]: s = max(lids(d["poses"]["blink"], d, q)[0] for q in "lr"); row("eyesShut", s < .12, s, "below 0.12", "The lids don't close: lower eyeWide")
    lip = lambda x: float(np.linalg.norm(x[d["lips"]["up"]][:, None] - x[d["lips"]["low"]][None], axis=2).min()); a = lip(v); row("mouthShut", a < .05, a, "below 0.05", "The lips stand apart: lower mouthSmile or smile")
    for n in ("talk", "laugh"):
        if n in d["poses"]: b = lip(d["poses"][n]); row("mouth" + n.title(), b > a + .02, b, "wider than shut", "The mouth stays shut: raise jawOpen")
    h = d["head"]; t = d["twin"][h]; k = t >= 0; diff = np.linalg.norm(v[h][k] * [-1, 1, 1] - v[t[k]], axis=1); row("even", np.percentile(diff, 95) < .03 * wide, np.percentile(diff, 95) / wide, "below 0.03 of the width", "One half of the face differs: use * in the face names")
    f = d["faces"]; n = np.linalg.norm(np.cross(v[f[:, 2]] - v[f[:, 0]], v[f[:, 3]] - v[f[:, 1]]), axis=1); row("finite", all(np.isfinite(x).all() for x in [v, *d["poses"].values(), *d["strands"]]), 0, "only numbers", "A step made no number"); row("flat", (n < 1e-7).sum() == 0, (n < 1e-7).sum(), "0 crushed faces", "Lower the strongest face value")
    for q, x in d["poses"].items(): far = np.linalg.norm(x - v, axis=1).max(); row("moves_" + q, far < .6, far, "below 0.6", "A pose moves the face too far")
    row("adult", 18 <= p.get("age", 0) <= 30 and p.get("headSize", 1) <= 1.15 and p.get("eyeSize", 1) <= 1.6, p.get("age", 0), "18 to 30", "Every person is a grown-up of 18 to 30")
    w = {x["piece"] for x in p.get("wear", [])}; row("dressed", w & {"tee", "kurta", "shirt", "hoodie"}, len(w), "a garment", "Give the person clothes"); row("described", len(p.get("says", "")) > 12, len(p.get("says", "")), "a sentence", "Write what can be seen in says")
    if d.get("frame"): x = d["frame"]; row("frame", x["top"] > .01, x["top"], "space above the head", "Move the camera back: shot.far")
    return R


def body(d, img):
    """The whole person: d as bodyfile.read() gives it, img the picture of the skin (rows x columns x 3, 0..1). One unit is 10 cm."""
    R = []; row = lambda i, ok, value, want, hint: R.append({"id": i, "ok": bool(ok), "value": round(float(value), 4), "want": want, "hint": hint}); h, w = img.shape[:2]      # noqa: E731
    burnt, empty, seam = (img.min(2) > .985).mean(), (img.max(2) < .008).mean(), np.abs(img[:, 0] - img[:, -1]).mean(); worst = max(burnt / .002, empty / .002, seam / .06); small = min(h, w) < 512
    row("skinPicture", worst < 1 and not small, min(h, w) if small else worst, "512 points or more, without empty, burnt or hard places", "Draw it with 512 points" if small else "The two edges of the picture don't fit: look at around() in whole.py" if worst == seam / .06 else "A place of the picture is empty: look at painted() in whole.py" if worst == empty / .002 else "The skin is too light: choose a darker tone")
    W, p, J, T = d["W"], d["p"], d["J"], d["T"]; g = T - J; t = np.clip(((p[:, None] - J) * g).sum(2) / np.maximum((g * g).sum(1), 1e-6), 0, 1); far = np.linalg.norm(p[:, None] - (J + t[..., None] * g), axis=2); off = np.abs(W.sum(1) - 1).max(); away = np.where(W > .25, far - far.min(1)[:, None], 0).max()
    row("bones", off < .01 and away < 2.6 and (W >= 0).all(), away if off < .01 else off, "weights of 1 in all, at most 26 cm further than the nearest bone", "A point hangs on a bone far away: look at weights() in whole.py"); return R
