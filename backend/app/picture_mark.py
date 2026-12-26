"""A hidden mark in a photo (features.editedSigns, OFF; owner yes 26 Dec 2026): 40 yes/no answers laid as a very faint pattern over the whole picture, so that a copy can be told from its first owner's photo later.
It is not seen, and it lives through a smaller size, being saved again and small changes of light. Cutting a large part away or turning the picture takes it off; so "no mark" says nothing.
Pure: numpy and OpenCV, which are on this server already. No model, no key, nothing is sent anywhere.  put(bytes, code) → bytes | None ·  read(bytes) → code | None (code: 32 bits)"""
import binascii

SIDE, PER, BITS, SEED, POWER = 512, 220, 40, 0x4C56, 3.1      # the picture is looked at in 512 x 512; 220 places for each answer


def _plan():
    """Which places of the middle tones carry which answer, and with which sign: the same on every server."""
    import numpy as np
    global _kept
    try: return _kept
    except NameError: pass
    r = np.random.default_rng(SEED); y, x = np.mgrid[0:SIDE, 0:SIDE]; d = np.hypot(x, y); ok = np.argwhere((d > 26) & (d < 118) & (x > 3) & (y > 3)); pick = ok[r.permutation(len(ok))[: PER * BITS]]
    _kept = (pick[:, 0].reshape(BITS, PER), pick[:, 1].reshape(BITS, PER), r.choice([-1.0, 1.0], size=(BITS, PER)).astype("float32")); return _kept

def _bits(code: int):
    import numpy as np
    b = code.to_bytes(4, "big"); v = b + bytes([binascii.crc_hqx(b, 0x1D0F) & 0xFF]); return np.unpackbits(np.frombuffer(v, "uint8")).astype("float32") * 2 - 1

def _open(data: bytes):
    import cv2, numpy as np
    im = cv2.imdecode(np.frombuffer(data, "uint8"), cv2.IMREAD_COLOR); return im if im is not None and min(im.shape[:2]) >= 200 else None

def put(data: bytes, code: int, quality: int = 95) -> bytes | None:
    """The same JPEG with the mark, read back once to be sure. None: too small, too plain, or not a picture that can be opened here."""
    import cv2, numpy as np
    im = _open(data)
    if im is None: return None
    ys, xs, sign = _plan(); ycc = cv2.cvtColor(im, cv2.COLOR_BGR2YCrCb); light = ycc[:, :, 0].astype("float32"); small = cv2.resize(light, (SIDE, SIDE), interpolation=cv2.INTER_AREA)
    f = np.zeros((SIDE, SIDE), "float32"); f[ys, xs] = sign * _bits(code)[:, None] * POWER * 4.0; add = cv2.idct(f)
    busy = cv2.GaussianBlur(np.abs(small - cv2.GaussianBlur(small, (0, 0), 2)), (0, 0), 6); add *= np.clip(0.55 + busy / 9.0, 0.55, 1.6)      # fainter on a plain sky, a little more on leaves and cloth
    add = cv2.resize(add, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_CUBIC)
    for more in (1.0, 1.7):      # a very dark or very bright picture takes less of it: once more, a little stronger
        ycc[:, :, 0] = np.clip(light + add * more, 0, 255).astype("uint8"); ok, out = cv2.imencode(".jpg", cv2.cvtColor(ycc, cv2.COLOR_YCrCb2BGR), [cv2.IMWRITE_JPEG_QUALITY, quality])
        if ok and read(out.tobytes()) == code: return out.tobytes()
    return None

def read(data: bytes) -> int | None:
    import cv2, numpy as np
    im = _open(data)
    if im is None: return None
    ys, xs, sign = _plan(); small = cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGR2YCrCb)[:, :, 0].astype("float32"), (SIDE, SIDE), interpolation=cv2.INTER_AREA); f = cv2.dct(small)[ys, xs]
    v = np.tanh(f * sign / 9.0).mean(axis=1); noise = 1 / np.sqrt(PER)      # one loud place must not outvote the others
    if np.abs(v).mean() < noise * 1.15: return None
    b = np.packbits((v > 0).astype("uint8")).tobytes(); return int.from_bytes(b[:4], "big") if binascii.crc_hqx(b[:4], 0x1D0F) & 0xFF == b[4] else None
