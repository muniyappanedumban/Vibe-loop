"""Reads the small file of a whole person (pack.py bodies; the app reads the same bytes in backend/app/assets/eye/body_fit.mjs). Only numpy."""
import gzip, json, struct
import numpy as np
from pack import BONES

PARENT = [None if b == "pelvis" else {"spine_01": "pelvis", "spine_02": "spine_01", "spine_03": "spine_02", "neck_01": "spine_03", "head": "neck_01", "clavicle": "spine_03", "upperarm": "clavicle", "lowerarm": "upperarm", "hand": "lowerarm", "thigh": "pelvis", "calf": "thigh", "foot": "calf", "ball": "foot"}.get(b if b[-2:] not in ("_l", "_r") else b[:-2])
          or ("hand" if b[-4:-2] == "01" else f"{b[:-4]}0{int(b[-3]) - 1}") for b in BONES]
PARENT = [None if p is None else p if p in BONES else p + b[-2:] for p, b in zip(PARENT, BONES)]


def read(path):
    """The list of the file, and p (points), f (triangles), W (weight of every bone for every point), uv of the face, ex, shapes {name: moves of all points}, skin (the picture's bytes), J and tail (joints)."""
    raw = open(path, "rb").read(); raw = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
    if raw[:4] != b"LVB1": raise ValueError("This is no body file")
    n = struct.unpack("<I", raw[4:8])[0]; d = json.loads(raw[8:8 + n]); at = [8 + n]
    def row(t, k): a = np.frombuffer(raw, t, k, at[0]); at[0] += a.nbytes; at[0] += -a.nbytes % 4; return a      # noqa: E702
    N = d["n"]; p = row("<i2", N * 3).reshape(-1, 3) / 1800; bone = row("u1", N * 3).reshape(-1, 3); w = row("u1", N * 2).reshape(-1, 2) / 255; ao = row("u1", N) / 255; f = row("<u2", d["t"] * 3).reshape(-1, 3).astype(int); uv = row("<u2", d["uvs"] * 2).reshape(-1, 2) / 65535; twin = row("<u2", d["uvs"]).astype(int); ex = row("i1", d["ex"] * 4).reshape(-1, 4) / 127; shapes = {}
    for s in d["shapes"]: i = row("<u2", s["c"]).astype(int); x = np.zeros((N, 3)); x[i] = row("i1", s["c"] * 3).reshape(-1, 3) / 127 * s["m"]; shapes[s["n"]] = x
    W = np.zeros((N, len(BONES))); ww = np.c_[w, np.maximum(0, 1 - w.sum(1))]
    for k in range(3): np.add.at(W, (np.arange(N), bone[:, k]), ww[:, k])
    return {**d, "p": p, "f": f, "W": W, "ao": ao, "uv": uv, "twin": twin, "ex": ex, "shape": shapes, "picture": raw[at[0]:at[0] + d["skin"]], "J": np.array(d["joint"]), "T": np.array(d["tail"])}
