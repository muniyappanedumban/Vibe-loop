"""The bare person: MakeHuman's CC0 base mesh plus the shape files a person's parameter file names, softly stylised, with face shapes (blink, jaw, smile ...) and a
simple rig (head turn and nod, arms down). Everything is numpy, so any pose of a person fits exactly on the others."""
import gzip, json, os
import numpy as np

DATA = os.environ["PEOPLE3D_DATA"]                      # folder with mpfb/ (its data), fu/ (face units), sys/ (system assets)
T = os.path.join(DATA, "mpfb/data/targets")


class Base:
    def __init__(s):
        v, vt, g, s.faces, s.uvs, s.group = [], [], "", [], [], {}
        for l in open(os.path.join(DATA, "mpfb/data/3dobjs/base.obj")):
            p = l.split()
            if not p: continue
            if p[0] == "v": v.append([float(x) for x in p[1:4]])
            elif p[0] == "vt": vt.append([float(x) for x in p[1:3]])
            elif p[0] == "g": g = p[1]
            elif p[0] == "f":
                c = [q.split("/") for q in p[1:]]; ix = [int(q[0]) - 1 for q in c]
                s.group.setdefault(g, [set(), []]); s.group[g][0].update(ix); s.group[g][1].append(len(s.faces))
                s.faces.append(ix); s.uvs.append([int(q[1]) - 1 for q in c])
        s.v, s.vt = np.array(v), np.array(vt); s.n = len(v); s.cache = {}
        w = json.load(open(os.path.join(DATA, "mpfb/data/rigs/standard/weights.default.json")))["weights"]
        def sm(names):
            a = np.zeros(s.n)
            for n, k in names:
                for i, q in w.get(n, []): a[int(i)] += q * k
            return np.clip(a, 0, 1)
        s.w = {"head": sm([("neck01", .2), ("neck02", .5), ("neck03", .8)] + [(n, 1) for n in w if n == "head" or n.split(".")[0] in HEADBONES or n.startswith(("oculi", "orbicularis", "temporalis", "risorius", "levator", "oris", "special", "jaw", "tongue", "eye"))])}
        for q in "LR": s.w[q] = sm([("shoulder01." + q, .45)] + [(n, 1) for n in w if n.endswith("." + q) and n.startswith(("upperarm", "lowerarm", "wrist", "finger", "metacarpal"))])
        # anything of the head that has no weight in the file (eyes, teeth, lashes, tongue) moves with the head
        for g, (ix, _) in s.group.items():
            if any(k in g for k in ("eye", "teeth", "tongue", "hair", "mouth", "jaw", "joint-head", "lid")): s.w["head"][list(ix)] = 1

    def verts(s, g): return np.array(sorted(s.group[g][0]))

    def target(s, name):
        if name not in s.cache:
            d = np.zeros((s.n, 3))
            f = os.path.join(DATA, "fu/targets/faceunits", name + ".target") if "/" not in name else os.path.join(T, name + ".target.gz")
            for l in (gzip.open(f, "rt") if f.endswith("gz") else open(f)):
                p = l.split()
                if p and p[0][0] != "#": d[int(p[0])] = [float(x) for x in p[1:4]]
            s.cache[name] = d
        return s.cache[name]


HEADBONES = set()
SIDES = lambda n: [n.replace("*", "l"), n.replace("*", "r")] if "*" in n else [n]


def rot(axis, a):
    """One matrix per angle in a (radians)."""
    c, s = np.cos(a), np.sin(a); x, y, z = axis; o = 1 - c
    return np.stack([np.stack([c + x*x*o, x*y*o - z*s, x*z*o + y*s], -1), np.stack([y*x*o + z*s, c + y*y*o, y*z*o - x*s], -1), np.stack([z*x*o - y*s, z*y*o + x*s, c + z*z*o], -1)], -2)


def smooth(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


class Human:
    """p: a person's parameters. shape(...) gives all vertices (Blender axes: x to the person's left, -y forward, z up; one unit is 10 cm)."""
    def __init__(s, base, p):
        s.b, s.p = base, p; b = base; f = p.get("frame", {}); sex = p["body"]; v = b.v.copy()
        old, mus, wei = 0.0, f.get("muscle", .5), f.get("weight", .5)
        for m, km in _mix(mus, ("minmuscle", "averagemuscle", "maxmuscle")):
            for q, kq in _mix(wei, ("minweight", "averageweight", "maxweight")): v += km * kq * b.target(f"macrodetails/universal-{sex}-young-{m}-{q}")
        for n, k in zip(("african", "asian", "caucasian"), p["mix"]): v += k * b.target(f"macrodetails/{n}-{sex}-young")   # three shape files of the base set, mixed freely
        for n, k in p.get("face", {}).items():
            # "nose/nose-hump": .4 uses -incr, a minus value -decr; the pairs are named differently per file, so they are looked up
            for q in SIDES(n): v += abs(k) * b.target(_pair(q, k))
        s.v0 = v; k = p.get("soft", .7)
        if k:                                                                   # young skin: the small hollows of cheeks and eye sockets are evened out, nose and lips stay
            s.young(np.ones_like(v)); n = 13380; nose = s.joint(v, "mouth") + [0, .22, 0]; d = (v[:n] - nose) * [1 / .20, 1 / .24, 0]; keep = smooth(.9, 1.5, np.linalg.norm(d, axis=1))[:, None]; x = v[:n].copy(); w = s.soft * keep * k * (s.v0[:n, 2:3] > s.joint(v, "head")[2] + .25)
            for i in range(24): x += (s.around(x) - x) * w * (.62 if i % 2 == 0 else -.60)
            v = v.copy(); v[:n] = x; s.v0 = v

    def joint(s, v, n): return v[list(s.b.group["joint-" + n][0])].mean(0)

    def shape(s, expr=None, turn=(0, 0, 0), arms=None, style=True):
        b, p = s.b, s.p; v = np.zeros_like(s.v0)
        for n, k in _plus(p.get("rest", {}), expr).items():
            if n == "lift": continue
            for q in ([n] if os.path.exists(os.path.join(DATA, "fu/targets/faceunits", n + ".target")) else [n + "Left", n + "Right"]): v += k * b.target(q)
        v = s.v0 + s.young(v); lift = p.get("smile", .5) + (expr or {}).get("lift", 0)
        for q, sg in (("Left", 1), ("Right", -1)):                               # a smile of our own: corners up and out, cheeks full, no folds
            c = s.v0[int(np.argmax(np.linalg.norm(b.target("mouthSmile" + q)[:13380], axis=1)))]; d = s.v0 - c; near = np.exp(-(d[:, 0] / .19) ** 2 - (d[:, 1] / .17) ** 2 - (d[:, 2] / .4) ** 2)
            ck = c + [sg * .13, .30, -.05]; e = s.v0 - ck; full = np.exp(-(e[:, 0] / .27) ** 2 - (e[:, 1] / .24) ** 2 - (e[:, 2] / .4) ** 2)
            v = v + lift * (near[:, None] * [sg * .035, .085, -.015] + full[:, None] * [sg * .008, .02, .035])
        if style: v = s.stylise(v)
        nk, hd = s.joint(s.v0, "neck"), s.joint(s.v0, "head")
        a = p.get("arms", 38) if arms is None else arms
        for q, sg in (("L", -1), ("R", 1)):
            j = s.joint(s.v0, f"{q.lower()}-shoulder"); r = rot((0, 0, 1), np.radians(a) * sg * b.w[q]); v = np.einsum("nij,nj->ni", r, v - j) + j
        for ax, d in zip(((0, 1, 0), (1, 0, 0), (0, 0, 1)), turn):      # turn (to the person's left), nod (down), tilt
            if d: r = rot(ax, np.radians(d) * b.w["head"]); c = nk * .6 + hd * .4; v = np.einsum("nij,nj->ni", r, v - c) + c
        k = p.get("shoulders", .62); x = np.abs(v[:, 0]); over = np.maximum(0, x - .62); slim = .62 + over * k + (1 - k) * .30 * (1 - np.exp(-over / .30)); v = v.copy()       # shoulders as slim as the larger head asks for: they stand inside the picture
        v[:, 0] = np.where(x > .62, np.sign(v[:, 0]) * (slim * (1 - b.w["head"]) + x * b.w["head"]), v[:, 0])
        return v

    def around(s, x): return np.stack([np.bincount(s.edges[:, 0], x[s.edges[:, 1], k], 13380) for k in range(3)], 1) / s.deg

    def young(s, d):
        """Smooths what an expression moves on cheeks and round the eyes, so a smile makes no old folds. Lids and lips stay exact."""
        if not np.abs(d).any(): return d
        if not hasattr(s, "soft"):
            b = s.b; n = 13380; e = np.array([(a, c) for i in b.group["body"][1] for f in [b.faces[i]] for a, c in zip(f, f[1:] + f[:1])]); s.edges = np.r_[e, e[:, ::-1]]; s.deg = np.maximum(np.bincount(s.edges[:, 0], minlength=n), 1)[:, None]
            k = np.ones(n)
            for q in "lr": c, r = s.eye(q); k = np.minimum(k, smooth(r * 1.12, r * 1.75, np.linalg.norm((s.v0[:n] - c) * [.9, 1, 1], axis=1)))
            m = s.joint(s.v0, "mouth"); lip = np.linalg.norm((s.v0[:n] - m) * [1 / .46, 1 / .21, 0], axis=1); s.soft = (k * smooth(.85, 1.5, lip) * (s.v0[:n, 2] > s.joint(s.v0, "head")[2] - .2))[:, None]
        n = 13380; x = d[:n].copy()
        for _ in range(14):
            x += (s.around(x) - x) * s.soft * .8
        d = d.copy(); d[:n] = x; return d

    def eye(s, side):
        """centre and radius of the eyeball before stylising"""
        i = s.b.verts(f"helper-{side}-eye"); q = s.v0[i]; r = (q[:, 0].max() - q[:, 0].min()) / 2; c = (q.max(0) + q.min(0)) / 2; c[2] = q[:, 2].max() - r; return c, r   # the helper is only the front of a ball

    def stylise(s, v):
        """Eyes a little larger (lids and ball grow together, so blinks still close), head a little larger on the body. Kept small: these are adults."""
        k = s.p.get("eyeSize", 1.22) - 1; out = v.copy()
        for q in "lr":
            c, r = s.eye(q); d = v - c; e = np.sqrt((d[:, 0] / 1.1) ** 2 + d[:, 1] ** 2 + (d[:, 2] / 1.2) ** 2); near = 1 - smooth(r * 1.0, r * 3.2, e); wide = 1 - smooth(r * .9, r * 3.6, e)
            out += d * np.stack([wide, wide, near], 1) * k
        if hasattr(s, "soft"):                                                  # no ridge where the larger eyes end
            n = 13380; m = np.zeros(n)
            for q in "lr": c, r = s.eye(q); e = np.linalg.norm((v[:n] - c) * [.9, 1, .8], axis=1); m = np.maximum(m, smooth(r * 1.15, r * 1.6, e) * (1 - smooth(r * 3.4, r * 4.6, e)))
            x = out[:n].copy()
            for _ in range(9): x += (s.around(x) - x) * m[:, None] * .6
            out[:n] = x
        h = s.joint(s.v0, "neck"); w = s.b.w["head"]; g = s.p.get("headSize", 1.06) - 1
        return out + (out - h) * (g * w)[:, None]


def _plus(a, b):
    a = dict(a); [a.__setitem__(k, a.get(k, 0) + v) for k, v in (b or {}).items()]; return a


def _mix(x, n):
    x = min(1, max(0, x)); return [(n[0], 1 - 2 * x), (n[1], 2 * x)] if x <= .5 else [(n[1], 2 - 2 * x), (n[2], 2 * x - 1)]


PAIRS = [("-incr", "-decr"), ("-up", "-down"), ("-out", "-in"), ("-forward", "-backward"), ("-convex", "-concave"), ("-uncompress", "-compress")]


def _pair(n, k):
    if os.path.exists(os.path.join(T, n + ".target.gz")): return n
    for a, b in PAIRS:
        if os.path.exists(os.path.join(T, n + a + ".target.gz")): return n + (a if k >= 0 else b)
    raise KeyError(n)


def ball(e):
    """Centre and radius of an eyeball from the helper's points in Blender axes (unturned or turned a little)."""
    A = np.c_[2 * e, np.ones(len(e))]; x = np.linalg.lstsq(A, (e ** 2).sum(1), rcond=None)[0]; return x[:3], float(np.sqrt(x[3] + x[:3] @ x[:3]))


def blend(v): return np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1)
