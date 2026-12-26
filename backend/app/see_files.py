"""Works on one picture or sound with a file of engine_packs.py, as its own process (`python see_files.py places|far|quiet FILE IN OUT`), so a hard one can be stopped and its memory is free again.
OpenCV reads the files; nothing leaves the server. The app side is ask(): None when it can't be done here, and then the caller goes on in today's way.
  places  a photo -> [{key, sure, x, y, w, h}] as JSON, boxes from 0 to 1. Kinds of things only: who somebody is is never looked for
  far     a photo -> a grey picture of 256 x 256, lighter = nearer. Only an order of near and far, no metres
  quiet   a 16 kHz sound (32-bit numbers) -> the same with less noise"""
import json, os, subprocess, sys, tempfile

THINGS = ("person bicycle car motorcycle aeroplane bus train truck boat traffic_light fire_hydrant stop_sign parking_meter bench bird cat dog horse sheep cow elephant bear zebra giraffe backpack umbrella handbag tie suitcase "
          "flying_disc skis snowboard ball kite baseball_bat baseball_glove skateboard surfboard tennis_racket bottle wine_glass cup fork knife spoon bowl banana apple sandwich orange broccoli carrot hot_dog pizza doughnut cake "
          "chair sofa plant bed table toilet television laptop mouse remote keyboard phone microwave oven toaster sink fridge book clock vase scissors teddy hair_dryer toothbrush").split()
SURE, MOST, SEC = 0.4, 20, 20


def boxes(raw, scale: float, w: int, h: int) -> list[dict]:
    """The file's rows (middle, size, how sure, one number for each kind) -> what is seen, the surest first; one thing is told once."""
    import cv2, numpy as np
    at, size = [], []
    for s in (8, 16, 32): n = 416 // s; y, x = np.mgrid[:n, :n]; at.append(np.stack([x, y], -1).reshape(-1, 2)); size.append(np.full((n * n, 1), s))
    at, size = np.concatenate(at), np.concatenate(size); mid = (raw[:, :2] + at) * size / scale; wh = np.exp(np.clip(raw[:, 2:4], -8, 8)) * size / scale
    p = raw[:, 4:5] * raw[:, 5:]; kind = p.argmax(1); sure = p.max(1); ok = sure >= SURE; mid, wh, kind, sure = mid[ok], wh[ok], kind[ok], sure[ok]; out = []
    if not len(sure): return out
    keep = cv2.dnn.NMSBoxesBatched(np.concatenate([mid - wh / 2, wh], 1).tolist(), sure.tolist(), kind.tolist(), SURE, 0.45)
    for i in sorted((int(i) for i in np.array(keep).reshape(-1)), key=lambda i: -sure[i])[:MOST]:
        x0, y0 = np.clip((mid[i] - wh[i] / 2) / (w, h), 0, 1); x1, y1 = np.clip((mid[i] + wh[i] / 2) / (w, h), 0, 1)
        out.append({"key": THINGS[kind[i]], "sure": round(float(sure[i]), 2), "x": round(float(x0), 4), "y": round(float(y0), 4), "w": round(float(x1 - x0), 4), "h": round(float(y1 - y0), 4)})
    return out


def places(net, img) -> list[dict]:
    import cv2, numpy as np
    h, w = img.shape[:2]; k = min(416 / h, 416 / w); pad = np.full((416, 416, 3), 114, np.uint8); s = cv2.resize(img, (max(1, int(w * k)), max(1, int(h * k)))); pad[:s.shape[0], :s.shape[1]] = s
    net.setInput(pad.astype(np.float32).transpose(2, 0, 1)[None]); return boxes(net.forward()[0], k, w, h)


def far(net, img):
    import cv2, numpy as np
    s = (cv2.resize(img, (256, 256), interpolation=cv2.INTER_AREA)[:, :, ::-1].astype(np.float32) / 255 - (0.485, 0.456, 0.406)) / (0.229, 0.224, 0.225)
    net.setInput(s.astype(np.float32).transpose(2, 0, 1)[None]); d = net.forward(); d = d.reshape(256, 256); lo, hi = float(d.min()), float(d.max())
    return ((d - lo) / max(1e-6, hi - lo) * 255).round().astype(np.uint8)


def quiet(net, x):
    """Sixteen thousandths of a second at a time, each knowing what came before."""
    import numpy as np
    win = np.sqrt(np.hanning(513)[:512]).astype(np.float32); p = np.concatenate([np.zeros(256, np.float32), x, np.zeros(512 + -len(x) % 256, np.float32)]); out = np.zeros(len(p), np.float32)
    kept = {"conv_cache": np.zeros((2, 1, 16, 16, 33), np.float32), "tra_cache": np.zeros((2, 3, 1, 1, 16), np.float32), "inter_cache": np.zeros((2, 1, 33, 16), np.float32)}; names = ("enh", *(f"{k}_out" for k in kept))
    for i in range(0, len(p) - 511, 256):
        f = np.fft.rfft(p[i:i + 512] * win); net.setInput(np.stack([f.real, f.imag], -1).astype(np.float32)[None, :, None, :], "mix")
        for k, v in kept.items(): net.setInput(v, k)
        e, *new = net.forward(names); kept = {k: v.copy() for k, v in zip(kept, new)}; e = e[0, :, 0]; out[i:i + 512] += (np.fft.irfft(e[:, 0] + 1j * e[:, 1]) * win).astype(np.float32)
    return np.clip(out[256:256 + len(x)], -1, 1)


def run(what: str, file: str, src: str, out: str) -> None:
    import cv2, numpy as np
    net = cv2.dnn.readNetFromONNX(file)
    if what == "quiet": quiet(net, np.fromfile(src, np.float32)).astype(np.float32).tofile(out); return
    img = cv2.imread(src, cv2.IMREAD_COLOR)
    if what == "places":
        with open(out, "w", encoding="utf-8") as f: json.dump(places(net, img), f)
    elif not cv2.imwrite(out, far(net, img)): raise OSError("not written")


def ask(what: str, file: str | None, data, sec: int = SEC):
    """`data`: a picture as OpenCV has it, or for quiet the sound's numbers. None: no file, too slow or not readable here."""
    if not file: return None
    import logging, cv2, numpy as np
    with tempfile.TemporaryDirectory(prefix="see-") as d:
        src, out = os.path.join(d, "in.raw" if what == "quiet" else "in.png"), os.path.join(d, "out.png" if what == "far" else "out")
        if what == "quiet": np.asarray(data, np.float32).tofile(src)
        else: k = min(1.0, 832 / max(data.shape[:2])); cv2.imwrite(src, cv2.resize(data, (max(1, round(data.shape[1] * k)), max(1, round(data.shape[0] * k))), interpolation=cv2.INTER_AREA) if k < 1 else data)
        try:
            r = subprocess.run([sys.executable, os.path.abspath(__file__), what, file, src, out], capture_output=True, timeout=sec, env={**{k: v for k, v in os.environ.items() if k in ("PATH", "LD_LIBRARY_PATH", "PYTHONPATH", "TMPDIR")}, "OMP_NUM_THREADS": "1"})
            if r.returncode != 0: logging.getLogger("vibeloop.see").warning("%s ended with %s: %s", what, r.returncode, r.stderr[-300:].decode("utf-8", "replace")); return None
            if what == "quiet": return np.fromfile(out, np.float32)
            if what == "far": return cv2.imread(out, cv2.IMREAD_GRAYSCALE)
            with open(out, encoding="utf-8") as f: return json.load(f)
        except (subprocess.TimeoutExpired, OSError, ValueError): return None


if __name__ == "__main__": run(*sys.argv[1:5])
