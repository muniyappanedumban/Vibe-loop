"""Clothes and things worn. A garment is a loose copy of the smooth body, cut along lines, let fall by the cloth solver (so it has real folds) and finished with bands,
collars, buttons. `wear` in a person's file is a list, from the skin outwards; every piece is a function here, so festival clothes are more entries, not more code."""
import math
import bpy, bmesh, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import human as H
from human import smooth
from look import Mat, mesh, rgb

unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


# ---------- cloth materials ----------
def cloth(name, w):
    """kind: cotton, knit, denim, silk, fleece, leather. colour, second colour and a pattern: stripes, checks, dots, blocks, border (needs the attribute 'edge'), ends."""
    k = w.get("kind", "cotton"); q = Mat(name); c = rgb(w.get("colour", "#888888")); d = rgb(w.get("second", "#FFFFFF")); co = q.n("TexCoord").outputs["Object"]; sep = q.n("SeparateXYZ"); q.link(co, sep.inputs[0]); X, Y, Z = sep.outputs
    col = q.mix(q.math("MULTIPLY", q.noise(1.4, 3), .35), c, [x * .72 for x in c]); pt, s = w.get("pattern"), w.get("size", .5); at = lambda n: q.n("Attribute", attribute_name=n).outputs["Fac"]
    band = lambda v, wide: q.math("LESS_THAN", q.math("FRACT", q.math("DIVIDE", v, s)), wide)
    if pt == "stripes": col = q.mix(band(Z, w.get("wide", .35)), col, d)
    if pt == "pin": col = q.mix(band(X, w.get("wide", .12)), col, d)
    if pt == "checks": a, b = band(X, .4), band(Z, .4); col = q.mix(q.math("MULTIPLY", q.math("ADD", a, b), .5), col, d)
    if pt == "dots":
        v = q.n("TexVoronoi"); v.inputs["Scale"].default_value = 1 / s; v.inputs["Randomness"].default_value = w.get("random", 0); q.link(co, v.inputs["Vector"]); col = q.mix(q.math("LESS_THAN", v.outputs["Distance"], w.get("wide", .22)), col, d)
    if pt == "flowers":
        v = q.n("TexVoronoi"); v.inputs["Scale"].default_value = 1 / s; v.inputs["Randomness"].default_value = .8; q.link(co, v.inputs["Vector"]); n = q.noise(6 / s, 1); col = q.mix(q.math("LESS_THAN", q.math("ADD", v.outputs["Distance"], q.math("MULTIPLY", n, .35)), w.get("petal", .42)), col, d); col = q.mix(q.math("LESS_THAN", v.outputs["Distance"], .10), col, rgb(w.get("third", "#F2B33D")))
    if pt == "blocks": col = q.mix(q.math("LESS_THAN", Z, w.get("at", -2.3)), col, d)
    if pt == "tie":
        col = q.mix(q.math("MULTIPLY", q.math("SUBTRACT", q.noise(.9, 4), .42), 5, True), col, d)
    if w.get("border"): e = at("edge"); b = q.math("GREATER_THAN", e, 1 - w.get("borderWide", .10)); col = q.mix(b, col, rgb(w["border"])); q.set(Metallic=q.math("MULTIPLY", b, .25))
    rough = {"cotton": .85, "knit": .9, "denim": .82, "silk": .5, "fleece": .95, "leather": .42}[k]; q.set(Base_Color=col, Roughness=rough, Sheen_Weight={"silk": .5, "fleece": .5, "knit": .35}.get(k, .15), Sheen_Roughness=.45, Specular_IOR_Level=.3 if k != "leather" else .5)
    wv = q.n("TexWave", wave_type="BANDS", bands_direction="DIAGONAL" if k == "denim" else "X"); wv.inputs["Scale"].default_value = {"knit": 5.5, "denim": 22, "cotton": 30}.get(k, 30); wv.inputs["Distortion"].default_value = .6; q.link(co, wv.inputs["Vector"])
    fine = q.noise({"fleece": 45, "leather": 26}.get(k, 60), 3); h = q.math("ADD", q.math("MULTIPLY", wv.outputs["Fac"], {"knit": 1.3, "denim": .5}.get(k, .15)), fine); q.bump(h, {"knit": .5, "silk": .04, "leather": .25, "fleece": .45, "denim": .4}.get(k, .18), .02); return q.m


def plain(name, colour, rough=.4, metal=0, coat=0):
    q = Mat(name); q.set(Base_Color=(*rgb(colour), 1), Roughness=rough, Metallic=metal, Coat_Weight=coat); return q.m


# ---------- the cutting table ----------
class Shell:
    """The smooth body made finer, as arrays: now (arms down) and rest (arms out, the way cloth is cut)."""
    def __init__(s, q, ease, low=-5.2, fine=2):
        b = q.b; i = b.verts("helper-tights"); at = {x: k for k, x in enumerate(i)}; a = q.verts({}, arms=0)[i]; n = q.now[i]; f = [[at[x] for x in b.faces[j]] for j in b.group["helper-tights"][1]]; f = [x for x in f if n[x][:, 2].max() > low]
        ln = np.zeros((len(i), 3)); s.a, s.v = [_fine(x, f, fine) for x in (a, n)]; s.f = s.a[1]; s.a, s.v = s.a[0], s.v[0]; s.q = q; e = ease(s.v) if callable(ease) else ease; s.a = s.a + normals(s.a, s.f) * np.reshape(e, (-1, 1)); s.v = s.v + normals(s.v, s.f) * np.reshape(e, (-1, 1))
        for _ in range(3): s.v = _relax(s.v, s.f, .5); s.a = _relax(s.a, s.f, .5)

    def cut(s, fn):
        """Keeps where fn(points) < 0 and moves the edge exactly onto the line."""
        d = fn(s.v); keep = [k for k in s.f if (d[k] < 0).sum() >= 2]; cnt = {}
        for k in keep:
            for a, b in zip(k, k[1:] + k[:1]): e = (min(a, b), max(a, b)); cnt[e] = cnt.get(e, 0) + 1
        rim = sorted({x for e, c in cnt.items() if c == 1 for x in e if abs(d[x]) < .22}); h = 1e-2
        for _ in range(3):
            v = s.v[rim]; d0 = fn(v); g = np.stack([(fn(v + h * np.eye(3)[k]) - d0) / h for k in range(3)], 1); nn = normals(s.v, s.f)[rim]; g = g - (g * nn).sum(1, keepdims=True) * nn; mv = -g * (d0 / np.maximum((g * g).sum(1), .05))[:, None]; mv = np.clip(mv, -.12, .12); s.v[rim] += mv; s.a[rim] += mv
        s.f = keep; return s

    def tidy(s):
        used = sorted({x for k in s.f for x in k}); at = {x: k for k, x in enumerate(used)}; s.v, s.a = s.v[used], s.a[used]; s.f = [[at[x] for x in k] for k in s.f]; return s

    def loops(s):
        """The open edges, each as an ordered ring of point numbers, longest first."""
        nx = {}; cnt = {}
        for k in s.f:
            for a, b in zip(k, k[1:] + k[:1]): cnt[(a, b)] = 1
        for a, b in cnt:
            if (b, a) not in cnt: nx[a] = b
        out = []
        while nx:
            a = next(iter(nx)); r = [a]
            while r[-1] in nx: r.append(nx.pop(r[-1]))
            out.append(r[:-1] if r[0] == r[-1] else r)
        return sorted(out, key=len, reverse=True)


def _fine(v, f, k):
    m = bpy.data.meshes.new("t"); m.from_pydata(v.tolist(), [], f); o = bpy.data.objects.new("t", m); bpy.context.scene.collection.objects.link(o); x = o.modifiers.new("s", "SUBSURF"); x.levels = k; e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    a = np.zeros(len(e.vertices) * 3); e.vertices.foreach_get("co", a); g = [list(p.vertices) for p in e.polygons]; bpy.data.objects.remove(o); return a.reshape(-1, 3), g


def normals(v, f):
    f = np.array([k if len(k) == 4 else k + [k[-1]] for k in f]); n = np.cross(v[f[:, 2]] - v[f[:, 0]], v[f[:, 3]] - v[f[:, 1]]); o = np.zeros_like(v); [np.add.at(o, f[:, i], n) for i in range(4)]; return unit(o)


def _relax(v, f, k):
    f = np.array([x if len(x) == 4 else x + [x[-1]] for x in f]); s, c = np.zeros_like(v), np.zeros(len(v))
    for i in range(4): np.add.at(s, f[:, i], v[f[:, (i + 1) % 4]] + v[f[:, i - 1]]); np.add.at(c, f[:, i], 2)
    return np.where(c[:, None] > 0, v + (s / np.maximum(c, 1)[:, None] - v) * k, v)


def fall(q, name, s, mat, pin, frames=26, thick=.03, stiff=1.0, attr=None, drape=1.0, sub=1):
    """The cloth solver: the garment starts on the body, wants its cut shape, and settles."""
    o = mesh(name, s.v, s.f, mat); o.shape_key_add(name="Basis"); r = o.shape_key_add(name="cut"); r.data.foreach_set("co", s.a.ravel()); g = o.vertex_groups.new(name="pin"); p = pin(s.v)
    for i, x in enumerate(p):
        if x > .01: g.add([i], float(min(1, x)), "REPLACE")
    if attr is not None: o.data.attributes.new("edge", "FLOAT", "POINT").data.foreach_set("value", attr)
    c = o.modifiers.new("c", "CLOTH"); k = c.settings; k.quality = 5; k.mass = .25; k.tension_stiffness = k.compression_stiffness = 12 * stiff; k.shear_stiffness = 6 * stiff; k.bending_stiffness = .35 * stiff; k.air_damping = 2; k.vertex_group_mass = "pin"; k.pin_stiffness = 1; k.rest_shape_key = r; k.effector_weights.gravity = 1.6 * drape
    c.collision_settings.distance_min = .02; c.collision_settings.collision_quality = 2; c.collision_settings.use_self_collision = False; c.point_cache.frame_start = 1; c.point_cache.frame_end = frames; S = bpy.context.scene
    for f in range(1, frames + 1): S.frame_set(f)
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); a = np.zeros(len(e.vertices) * 3); e.vertices.foreach_get("co", a); a = a.reshape(-1, 3); o.modifiers.remove(c); o.shape_key_clear(); S.frame_set(1); bad = ~np.isfinite(a).all(1) | (np.linalg.norm(a - s.v, axis=1) > 1.2); a[bad] = s.v[bad]
    a = _relax(a, s.f, .35); s.v = a; o.data.vertices.foreach_set("co", a.ravel()); o.data.update()
    solid(o)
    if thick: t = o.modifiers.new("t", "SOLIDIFY"); t.thickness = thick; t.offset = 1; t.use_rim = True
    if sub: m = o.modifiers.new("s", "SUBSURF"); m.levels = 1; m.render_levels = sub
    q.garments.append(o); return o


def solid(o, on=True, thick=.03):
    m = o.modifiers.new("hit", "COLLISION"); o.collision.thickness_outer = thick; o.collision.cloth_friction = 12; bpy.context.view_layer.update()


def ring(p, n, ease=4):
    """A ring of points made even and smooth, n of them."""
    p = np.asarray(p); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[p, p[:1]], axis=0), axis=1))]; t = np.linspace(0, d[-1], n, endpoint=False); c = np.r_[p, p[:1]]; r = np.stack([np.interp(t, d, c[:, k]) for k in range(3)], 1)
    for _ in range(ease): r = (np.roll(r, 1, 0) + 2 * r + np.roll(r, -1, 0)) / 4
    return r


def line(p, n, ease=2):
    p = np.asarray(p, float); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; t = np.linspace(0, d[-1], n); r = np.stack([np.interp(t, d, p[:, k]) for k in range(3)], 1)
    for _ in range(ease): r[1:-1] = (r[:-2] + 2 * r[1:-1] + r[2:]) / 4
    return r


def sweep(name, rows, mat, closed=True, sub=2, thick=0):
    """A surface through rows of points (rows x points x 3)."""
    R = np.asarray(rows); a, n, _ = R.shape; m = n if closed else n - 1; f = [[i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j] for i in range(a - 1) for j in range(m)]; o = mesh(name, R.reshape(-1, 3), f, mat)
    if thick: t = o.modifiers.new("t", "SOLIDIFY"); t.thickness = thick; t.offset = 0
    if sub: x = o.modifiers.new("s", "SUBSURF"); x.levels = 1; x.render_levels = sub
    return o


def tube(name, p, r, mat, closed=False, n=10, sub=1):
    p = np.asarray(p, float); T = unit(np.gradient(p, axis=0) if not closed else np.roll(p, -1, 0) - np.roll(p, 1, 0)); a = unit(np.cross(T, [.13, .21, .97])); b = np.cross(T, a); r = np.broadcast_to(r, len(p)); th = np.linspace(0, 6.2832, n, endpoint=False)
    R = p[:, None] + (a[:, None] * np.cos(th)[None, :, None] + b[:, None] * np.sin(th)[None, :, None]) * r[:, None, None]; m = len(p); f = [[i * n + j, i * n + (j + 1) % n, ((i + 1) % m) * n + (j + 1) % n, ((i + 1) % m) * n + j] for i in range(m if closed else m - 1) for j in range(n)]
    if not closed: f += [list(range(n))[::-1], [(m - 1) * n + j for j in range(n)]]
    o = mesh(name, R.reshape(-1, 3), f, mat); x = o.modifiers.new("s", "SUBSURF"); x.levels = 1; x.render_levels = sub; return o


# ---------- lines on the body ----------
def J(q, n): return q.now[list(q.b.group["joint-" + n][0])].mean(0)


def neckline(q, w):
    """The upper edge of a garment. depth: how far down in front; wide: how far out on the shoulders; v: pointed."""
    n = J(q, "neck"); i = q.b.verts("helper-tights"); c = q.now[i]; top = c[:, 2].max(); ax = np.array([0, n[1], 0]); dp, wd, v = w.get("depth", .12), w.get("wide", -.10), w.get("v", 0); hw = np.abs(c[np.abs(c[:, 2] - (top - .25)) < .12][:, 0]).max()
    def f(x):
        X, Y, Z = np.abs(x[:, 0]), x[:, 1] - n[1], x[:, 2]; fr = np.clip((.45 - Y) / 1.25, 0, 1); side = 1 - smooth(hw * .5, hw * 1.7, X)
        return Z - (n[2] + .17 - wd - fr ** 1.2 * (.34 + dp * (side if not v else 1)) + v * fr * np.clip(X / (hw * 1.15) - 1, -1, 0))
    q.neckw = hw; return f


def top_ring(s):
    r = [k for k in s.loops() if len(k) > 20]; return max(r, key=lambda k: s.v[k][:, 2].mean() - abs(s.v[k][:, 0].mean()) * 3)


def pins(q, w, fn, low=-4.6, hold=.12):
    return lambda v: np.maximum(1 - smooth(0, hold, np.abs(fn(v))), 1 - smooth(low, low + .4, v[:, 2])) if fn else 1 - smooth(low, low + .4, v[:, 2])


# ---------- the pieces ----------
def tee(q, w, name):
    """T-shirt, sweater, sweatshirt, blouse: a neckline with a band."""
    fn = neckline(q, w); lo = w.get("loose", .10); s = Shell(q, lambda v: w.get("gap", .05) + lo * (1 - smooth(-2.3, -1.5, v[:, 2]))).cut(fn).tidy(); m = cloth(name, w); o = fall(q, name, s, m, pins(q, w, fn), stiff=w.get("stiff", 1))
    if w.get("band", .11): _band(q, name, s, w, m)
    return o


def _band(q, name, s, w, m, high=None):
    r = ring(s.v[top_ring(s)], 96); h = high or w.get("band", .11); n = J(q, "neck"); hd = J(q, "head"); ax = unit(hd - n); c = r.mean(0); inw = c - r; inw = unit(inw - (inw @ ax)[:, None] * ax); tilt = w.get("stand", .55); up = ax * tilt + inw * (1 - tilt)
    if w.get("bandColour"): m = cloth(name + "band", {**w, "colour": w["bandColour"], "pattern": None, "border": None})
    rows = [r + inw * -.01 - ax * .02 + (-inw) * .0, r - inw * .035 + up * h * .2, r - inw * .035 + up * h * .8, r + up * h - inw * .0, r + up * h * .85 + inw * .035, r + up * h * .1 + inw * .04]
    return sweep(name + "band", rows, m)


def kurta(q, w, name):
    """Kurta with a standing collar, a placket and buttons."""
    o = tee(q, {**w, "band": 0, "loose": w.get("loose", .16)}, name); s = q.last = _arr(o); m = o.data.materials[0]; col = cloth(name + "trim", {**w, "colour": w.get("trim", w.get("colour")), "pattern": None, "border": None}); fn = neckline(q, w)
    sh = Shape(s[0], s[1]); r = ring(sh.v[top_ring(sh)], 120, 6); front = r[:, 1].argmin(); r = np.roll(r, -front, 0); gap = 3; p = r[gap:-gap]; n, hd = J(q, "neck"), J(q, "head"); ax = unit(hd - n); inw = unit((r.mean(0) - p) - ((r.mean(0) - p) @ ax)[:, None] * ax); h = w.get("collar", .30); t = np.linspace(0, 1, len(p)); e = np.minimum(1, np.minimum(t, 1 - t) * 14) ** .5
    rows = [p - ax * .03, p + ax * h * .5 + inw * .045, p + ax * (h * e)[:, None] + inw * .07]; sweep(name + "collar", rows, col, closed=False, thick=.05)
    tr = BVHTree.FromPolygons(s[0].tolist(), s[1]); zt = r[0][2]; zs = np.linspace(zt - .02, zt - w.get("placket", 2.0), 24); g = lambda x, z, k=.045: np.array(tr.ray_cast(Vector((x, -6, z)), Vector((0, 1, 0)))[0] or (x, -1, z)) - [0, k, 0]; x0 = 0; hw = .085
    sweep(name + "placket", [[g(x0 + a * hw, z, k) for z in zs] for a, k in ((-1, .02), (-.95, .055), (0, .06), (.95, .055), (1, .02))], col, closed=False, sub=1)
    bm = plain(name + "button", w.get("button", "#E8DCC0"), .3, w.get("buttonMetal", 0), .4)
    for z in np.arange(zt - .18, zt - w.get("placket", 2.0) + .1, -.42): ballat(name + "b", g(x0, z, .075), (.036, .018, .036), bm)
    return o


class Shape(Shell):
    def __init__(s, v, f): s.v, s.a, s.f = v, v.copy(), f


def _arr(o):
    a = np.zeros(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", a); return a.reshape(-1, 3), [list(p.vertices) for p in o.data.polygons]


def ballat(name, at, r, mat, seg=20, rot=None):
    U, V = seg, seg // 2; v = np.array([(math.sin(math.pi * i / V) * math.cos(6.2832 * j / U), math.sin(math.pi * i / V) * math.sin(6.2832 * j / U), math.cos(math.pi * i / V)) for i in range(V + 1) for j in range(U)]) * r
    if rot is not None: v = v @ np.asarray(rot).T
    return mesh(name, v + at, [[i * U + j, (i + 1) * U + j, (i + 1) * U + (j + 1) % U, i * U + (j + 1) % U] for i in range(V) for j in range(U)], mat)


def shirt(q, w, name):
    """Shirt or jacket: open or closed in front, with a turned-down collar. open: half the gap at the hem line (0 = buttoned)."""
    fn0 = neckline(q, {**w, "depth": w.get("depth", .10)}); op = w.get("open", 0); nz = J(q, "neck")[2]
    def slit(v): z = np.clip((nz - .45 - v[:, 2]) / 3.4, 0, 1); return np.where(v[:, 1] < J(q, "neck")[1] - .1, op * (w.get("openTop", .55) + (1 - w.get("openTop", .55)) * z) - np.abs(v[:, 0] - w.get("shift", 0)), -1)
    lo = w.get("loose", .16); s = Shell(q, lambda v: w.get("gap", .06) + lo * (1 - smooth(-2.3, -1.4, v[:, 2]))).cut(fn0)
    if op: s.cut(slit)
    s.tidy(); m = cloth(name, w); fr = lambda v: np.maximum(pins(q, w, fn0)(v), (1 - smooth(0, .06, np.abs(slit(v)))) * .35 if op else 0); o = fall(q, name, s, m, fr, stiff=w.get("stiff", 1.6), thick=w.get("thick", .045))
    r = max((k for k in s.loops() if len(k) > 20), key=lambda k: s.v[k][:, 2].max()); p = s.v[r]
    if op: keep = fn0(p) > -.12; i = int(np.nonzero(~keep)[0][0]) if (~keep).any() else 0; p, keep = np.roll(p, -i, 0), np.roll(keep, -i, 0); p = p[keep]; p = p if p[0][0] < p[-1][0] or True else p[::-1]; p = line(p, 110, 6)
    else: p = ring(p, 120, 6); k = p[:, 1].argmin(); p = np.roll(p, -k, 0)[1:-1]
    _collar(q, name, p, w, m)
    tr = BVHTree.FromPolygons(s.v.tolist(), s.f); hit = lambda x, z, k: (lambda h: None if h is None else np.array(h) - [0, k, 0])(tr.ray_cast(Vector((x, -6, z)), Vector((0, 1, 0)))[0]); bm = plain(name + "button", w.get("button", "#F1ECE0"), .3, w.get("buttonMetal", 0), .3)
    zt = p[0][2]
    if not op:
        zs = np.linspace(zt + .02, getattr(q, 'hem', -4.4) + .02, 40); rows = [[hit(a * .10, z, k) if hit(a * .10, z, k) is not None else np.array((a * .1, -1.5, z)) for z in zs] for a, k in ((-1, .03), (-.95, .065), (.95, .065), (1, .03))]; sweep(name + "placket", rows, m, closed=False, sub=1)
        for z in np.arange(zt - .22, getattr(q, 'hem', -4.4) + .1, -.52): h = hit(0, z, .085); h is not None and ballat(name + "b", h, (.036, .018, .036), bm)
    elif w.get("buttons", True):
        for z in np.arange(zt - .5, getattr(q, 'hem', -4.4) + .1, -.62):
            zz = np.clip((nz - .45 - z) / 3.4, 0, 1); x = op * (w.get("openTop", .55) + (1 - w.get("openTop", .55)) * zz) + .09 + w.get("shift", 0); h = hit(x, z, .06); h is not None and ballat(name + "b", h, (.045, .02, .045), bm)
    if w.get("seams"):                                                                                # denim jacket: yoke seam and chest pockets
        sm = plain(name + "seam", w["seams"], .8)
        for sg in (1, -1):
            for dz in (0, .045):
                pts = [hit(sg * x, nz - 1.05 - dz + .05 * math.sin(x * 2), .058) for x in np.linspace(op + .12, 1.75, 40)]; pts = [x for x in pts if x is not None]; len(pts) > 5 and tube(name + "seam", pts, .008, sm, n=5, sub=0)
    return o


def _collar(q, name, p, w, m):
    """A turned-down collar: stands up at the neck, folds over, ends in two points."""
    n, hd = J(q, "neck"), J(q, "head"); ax = unit(hd - n); c = p.mean(0); out = p - c; out = unit(out - (out @ ax)[:, None] * ax); t = np.linspace(0, 1, len(p)); e = np.minimum(t, 1 - t); h = w.get("collar", .26); fallw = w.get("leaf", .42); pt = 1 - smooth(0, .16, e); sh = smooth(0, .03, e)
    a = p + out * .01; b = p + ax * (h * (.35 + .65 * smooth(0, .14, e)))[:, None] - out * .035; fold = b + out * .06 + ax * .025; tan = unit(np.gradient(p, axis=0)); sg = np.where(t < .5, 1.0, -1.0)
    d = p + out * (.17 + .06 * pt)[:, None] - ax * (fallw * .30 + fallw * .55 * pt)[:, None] + tan * (sg * pt * .10)[:, None]; mid = (fold + d) / 2 + out * .035
    if w.get("lapel"): d = d - ax * (pt * w["lapel"])[:, None] + out * (pt * .06)[:, None]
    tr = q.garments[-1]; sweep(name + "collar", [a, b, fold, mid, d], m, closed=False, thick=.045)


def hoodie(q, w, name):
    o = tee(q, {**w, "band": 0, "kind": w.get("kind", "fleece"), "loose": w.get("loose", .20), "stiff": 1.5, "depth": w.get("depth", .22), "wide": .0}, name); v, f = _arr(o); sh = Shape(v, f); r = ring(sh.v[top_ring(sh)], 120, 8); r = np.roll(r, -r[:, 1].argmin(), 0); m = o.data.materials[0]; n, hd = J(q, "neck"), J(q, "head"); ax = unit(hd - n); c = r.mean(0)
    out = unit((r - c) - ((r - c) @ ax)[:, None] * ax); t = np.linspace(0, 1, len(r)); bk = smooth(.12, .5, np.minimum(t, 1 - t)); fr = 1 - smooth(0, .06, np.minimum(t, 1 - t)); rnd = np.random.RandomState(4); wob = lambda k, a: sum(a / (j + 1) * np.sin(6.283 * t * (j + 2) + rnd.rand() * 6.3) for j in range(k))
    rows = []                                                                                         # the hood lies back: a thick soft roll that is higher and deeper behind
    for a, (o_, u) in enumerate([(.00, -.05), (.10, .10), (.14, .26), (.06, .38), (-.06, .40), (-.12, .28), (-.11, .10)]): rows.append(r + out * (o_ * (.6 + 1.6 * bk) + .13 * bk * (a in (1, 2, 3)) + wob(5, .012))[:, None] + ax * (u * (.55 + .75 * bk) - .10 * fr * (u > 0) + wob(4, .014))[:, None])
    sweep(name + "hood", rows, m, thick=.05)
    # the hood's bag on the back
    i = np.nonzero(bk > .3)[0]; p = r[i]; oo = out[i]; k = np.sin(np.linspace(0, math.pi, len(i))) ** .6; rows = [p + ax * .22 + oo * .1]; rows += [p + oo * (.34 * k + .05)[:, None] * a - np.array([0, 0, 1]) * (b * k)[:, None] for a, b in ((1.0, .15), (1.15, .6), (.95, 1.05), (.55, 1.25))]; sweep(name + "bag", rows, m, closed=False, thick=.06)
    cm = plain(name + "cord", w.get("cord", "#F2EEE6"), .7); tr = BVHTree.FromPolygons(v.tolist(), f)
    for sg in (1, -1):
        z0 = r[0][2] + .06; pts = []
        for j, z in enumerate(np.linspace(z0, z0 - w.get("cordLong", .95), 16)):
            x = sg * (.17 + .03 * math.sin(j * .5) + .05 * j / 16); h = tr.ray_cast(Vector((x, -6, z)), Vector((0, 1, 0)))[0]; y = (h[1] if h else r[0][1]) - .05; pts.append((x, min(y, r[0][1] - .06 if j < 3 else 9), z))
        tube(name + "cord", line(pts, 30, 3), .024, cm); tube(name + "tip", [pts[-1], np.array(pts[-1]) - [0, 0, .1]], .03, plain(name + "tip", "#C9C9CC", .25, 1))
    return o


def blazer(q, w, name):
    """A work jacket over a shirt: open in a long V, a collar at the neck and a lapel on each side with the notch between them."""
    cut = {"open": .05, "openTop": 9, "loose": .16, "gap": .15, "stiff": 2.2, **w, "buttons": False}; o = shirt(q, cut, name); v, f = _arr(o); tr = BVHTree.FromPolygons(v.tolist(), f); nz = J(q, "neck")[2]; op, tp = cut["open"], cut["openTop"]; low = nz - 3.3
    def on(x, z, k): h = tr.ray_cast(Vector((x, -6, z)), Vector((0, 1, 0)))[0]; return None if h is None else np.array(h) - [0, k, 0]
    m = o.data.materials[0]; wd = w.get("lapel", .72); shape = lambda t: wd * float(np.interp(t, [0, .10, .30, .75, 1], [.55, 1, .92, .40, .04]))
    for sg in (1, -1):
        rows = []
        for t in np.linspace(0, 1, 34):
            z = nz - .52 + (low - nz + .52) * t; e = op * (tp + (1 - tp) * float(np.clip((nz - .45 - z) / 3.4, 0, 1))); p = [on(sg * (e + .03 + u * shape(t)), z + u * .30 * (1 - t) ** 3, k) for u, k in ((0, .04), (.02, .11), (.5, .17), (.95, .15), (1, .05))]
            if all(x is not None for x in p): rows.append(p)
        if len(rows) > 6: sweep(name + "lapel", rows, m, closed=False, sub=1, thick=.035)
    h = on(op + .12, low - .12, .06)
    if h is not None: ballat(name + "b", h, (.06, .025, .06), plain(name + "button", w.get("button", "#14161C"), .3, 0, .4))
    return o


def drape(q, w, name):
    """A long cloth laid over the clothes. how: sari (over the left shoulder), dupatta (both shoulders), stole (round the neck), shawl."""
    how = w.get("how", "dupatta"); n = J(q, "neck"); sl = J(q, "l-shoulder"); wd = w.get("wide", .62); x0 = w.get("out", .95)
    def d(v):
        X, Y, Z = v[:, 0], v[:, 1], v[:, 2]; fr = Y < n[1] + .1; dn = np.maximum(0, n[2] - Z)
        if how == "sari": a, b = np.array([sl[0] * .60, sl[2] + .25]), np.array([-1.5, sl[2] - 3.2]); u = (b - a) / np.linalg.norm(b - a); nr = np.array([-u[1], u[0]]); e = (X - a[0]) * nr[0] + (Z - a[1]) * nr[1]; g = X - sl[0] * .60; k = smooth(n[1] - .5, n[1] + .4, Y); return (e * (1 - k) + g * k), wd * (1 + .28 * np.minimum(dn, 3) * (1 - k))
        return np.abs(X) - (x0 + .10 * dn * fr), np.full(len(v), wd)
    fr = lambda v: (lambda e, k: np.abs(e) - k)(*d(v)); fr2 = lambda v: np.maximum(fr(v), neckline(q, {"depth": -.05})(v) + .02)
    s = Shell(q, w.get("gap", .15), fine=3).cut(fr2).tidy(); e, k = d(s.v); r = e / k; np_ = w.get("pleats", 7); nn = normals(s.v, s.f); a_, c_ = s.v[:, 2] + s.v[:, 1] * .8, r * np_ / 2; wob = .5 * np.sin(a_ * 1.1 + 1) + .3 * np.sin(a_ * 2.3 + r * 2); amp = w.get("deep", .034) * (1 - smooth(.90, 1.0, np.abs(r)) * .8); hp = amp * (.62 * np.sin((c_ + wob * .5) * 2 * math.pi) + .38 * np.sin((c_ * 1.7 + wob * .8 + .3) * 2 * math.pi) + .3 * np.sin(c_ * 5 + a_ * 2.6)); s.v += nn * np.maximum(hp, -.3 * amp)[:, None]; s.a = s.v.copy()
    m = cloth(name, w); o = mesh(name, s.v, s.f, m); o.data.attributes.new("edge", "FLOAT", "POINT").data.foreach_set("value", np.clip(np.abs(r), 0, 1)); t = o.modifiers.new("t", "SOLIDIFY"); t.thickness = .012; t.offset = 1; x = o.modifiers.new("s", "SUBSURF"); x.levels = x.render_levels = 1; q.garments.append(o); return o


def glasses(q, w, name):
    m = plain(name, w.get("colour", "#1B1B1E"), .28, w.get("metal", 0), .5); r = w.get("size", 1.62) * q.r; th = w.get("thick", .016); hgt = w.get("tall", .92); ex = q.ex + w.get("out", .03); z0 = w.get("down", -.03); yf = min(q.flat[:13380][np.abs(q.flat[:13380][:, 0] - ex) < .1][:, 1].min(), q.eyey) - .06; sq = w.get("square", 2.6); T = lambda x: q.fromhead(np.asarray(x, float)); th_ = np.linspace(0, 6.2832, 64, endpoint=False)
    se = lambda c: np.sign(c) * np.abs(c) ** (2 / sq); curve = lambda x: yf + .16 * (np.abs(x) / .8) ** 2 - .01
    for sg in (1, -1):
        X = sg * ex + r * se(np.cos(th_)); Z = z0 + r * hgt * se(np.sin(th_)); rim = np.stack([X, curve(X), Z], 1); tube(name + "rim", T(rim), th, m, closed=True); xh = sg * (ex + r); ear = np.array([sg * (np.abs(q.flat[:13380][q.ears][:, 0]).min() + .045), q.eary - .02, q.earz + .26])
        tube(name + "arm", T(line([[xh, curve(xh), z0 + r * hgt * .45], [xh + sg * .05, curve(xh) + .06, z0 + r * hgt * .47], [max(abs(xh) + .05, abs(ear[0])) * sg, (curve(xh) + ear[1]) / 2, ear[2] - .0], ear, ear + [-sg * .02, .22, -.16]], 30, 3)), th * .9, m)
        g = Mat(name + "glass"); tr = g.n("BsdfTransparent"); gl = g.n("BsdfAnisotropic"); gl.inputs["Roughness"].default_value = .02; tint = w.get("tint"); tr.inputs[0].default_value = (*(rgb(tint) if tint else (.97, .98, 1)), 1); fz = g.n("Fresnel"); mx = g.n("MixShader"); g.link(g.math("MULTIPLY", fz.outputs[0], .5), mx.inputs[0]).link(tr.outputs[0], mx.inputs[1]).link(gl.outputs[0], mx.inputs[2]).link(mx.outputs[0], g.t.nodes["Material Output"].inputs[0])
        c = np.array([[sg * ex, curve(ex) , z0]]); rows = [c + (rim - c) * k for k in (.02, .5, .98)]; sweep(name + "lens", [T(x) for x in rows], g.m, sub=0)
    a = [[x, curve(x) - .012, z0 + r * hgt * .30 + .05 * (1 - (x / (ex - r)) ** 2)] for x in np.linspace(-(ex - r), ex - r, 12)]; tube(name + "bridge", T(a), th, m)


def _lobe(q, sg):
    v = q.flat[:13380][q.ears]; v = v[v[:, 0] * sg > 0]; low = v[v[:, 2] < v[:, 2].min() + .10]; return low.mean(0) + [sg * .05, -.02, 0], v


def earrings(q, w, name):
    m = plain(name, w.get("colour", "#D9A53A"), .22, 1); k = w.get("kind", "stud")
    for sg in (1, -1):
        c, _ = _lobe(q, sg); T = lambda x: q.fromhead(np.atleast_2d(np.asarray(x, float)))
        if k == "stud": ballat(name, T(c)[0], (.045,) * 3, m)
        else:
            top = T(c)[0]; ballat(name, top, (.035,) * 3, m); r = w.get("size", .16); down = np.array([0, 0, -1.0]); th = np.linspace(0, 6.2832, 40, endpoint=False)
            if k == "hoop": tube(name, top + np.stack([sg * .02 + 0 * th, np.sin(th) * r, -r + np.cos(th) * r], 1), .018, m, closed=True)
            if k == "jhumka":                                                                         # little bell under the lobe
                p = [(.02, -.07), (.10, -.12), (.135, -.20), (.145, -.24), (.12, -.245)]; sweep(name, [top + np.stack([np.cos(th) * a, np.sin(th) * a, 0 * th + z], 1) for a, z in p], m)
                for a in th[::4]: ballat(name, top + [math.cos(a) * .135, math.sin(a) * .135, -.265], (.018,) * 3, m, 10)
            if k == "drop": ballat(name, top + [0, 0, -.14], (.035, .035, .075), plain(name + "gem", w.get("gem", "#0E7C86"), .1, 0, 1))


def dot(q, w, name):
    from hair import front
    p = q.fromhead(np.array(front(q, [0], [w.get("up", .24)])))[0]; ballat(name, p, (w.get("size", .034), .012, w.get("size", .034)), plain(name, w.get("colour", "#9C1230"), .5))


def nosepin(q, w, name):
    sg = w.get("side", 1); v = q.flat[:13380]; k = (np.abs(v[:, 0] - sg * .115) < .05) & (np.abs(v[:, 2] - q.nose[2] - .0) < .06); p = v[k][v[k][:, 1].argmin()] if k.any() else q.nose; ballat(name, q.fromhead(p[None])[0], (.02,) * 3, plain(name, w.get("colour", "#F0C75E"), .15, 1))


def chain(q, w, name):
    r = None; s = Shell(q, .02, fine=2); fn = neckline(q, {"depth": w.get("depth", .45), "wide": .10, "v": w.get("v", .0)}); s.cut(fn).tidy(); p = ring(s.v[top_ring(s)], 200, 10); d = BVHTree.FromPolygons(q.now[:13380].tolist(), q.tris.tolist()); p = np.array([np.array(h[0]) + np.array(h[1]) * .02 for h in (d.find_nearest(Vector(x)) for x in p)]); m = plain(name, w.get("colour", "#D9A53A"), .22, 1); tube(name, p, w.get("thick", .013), m, closed=True)
    if w.get("pendant"): ballat(name, p[p[:, 1].argmin()] + [0, -.03, -.07], (.05, .025, .06), plain(name + "p", w["pendant"], .15, .3, .5))


def hearing(q, w, name):
    """A hearing aid behind one ear, with its thin tube."""
    sg = w.get("side", 1); v = q.flat[:13380][q.ears]; v = v[v[:, 0] * sg > 0]; m = plain(name, w.get("colour", "#E8E4DC"), .3, 0, .4); top = v[:, 2].max(); y = v[:, 1].mean(); x = np.abs(v[:, 0]); at = lambda *p: q.fromhead(np.array(p, float)[None] * [[sg, 1, 1]])[0]; ex = x.max()
    tube(name, line([at(ex - .04, y + .20, top - .34), at(ex + .01, y + .17, top - .15), at(ex + .00, y + .07, top + .03), at(ex - .03, y - .04, top + .06)], 24, 3), np.interp(np.linspace(0, 1, 24), [0, .3, .75, 1], [.075, .09, .07, .028]), m)
    tube(name + "wire", line([at(ex - .03, y - .04, top + .06), at(ex - .05, y - .15, top - .05), at(ex - .10, y - .13, top - .24), at(ex - .16, y - .06, top - .30)], 24, 3), .017, plain(name + "w", w.get("colour", "#DDE6EA"), .2, 0, .5)); ballat(name + "tip", at(ex - .17, y - .04, top - .31), (.035,) * 3, m)


def headphones(q, w, name):
    """Over the head, or round the neck (at: neck)."""
    m, pad = plain(name, w.get("colour", "#E9E7E2"), .35, 0, .3), plain(name + "pad", w.get("pad", "#26262B"), .7); acc = plain(name + "acc", w.get("accent", "#F0A43A"), .3, .5); ear = q.flat[:13380][q.ears]; ex = np.abs(ear[:, 0]).max()
    if w.get("at", "ears") == "ears": T = lambda x: q.fromhead(np.asarray(x, float)); cy, cz = q.eary + .02, q.earz + .02; hi = q.top + w.get("over", .16); wx = ex + .10 + w.get("out", 0); tilt = 0
    else:
        n = J(q, "neck"); a = math.radians(74); R = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]]); T = lambda x: (np.asarray(x, float) * [.98, 1, .8]) @ R.T + [0, n[1] - .55, n[2] - .22]; cy = cz = 0; hi = 1.25; wx = .82
    th = np.linspace(math.pi, 0, 40); band = np.stack([np.cos(th) * (wx + .04), 0 * th + cy, cz + .1 + np.sin(th) ** .8 * (hi - cz - .1)], 1); rows = [T(band + [0, d, 0] + np.stack([np.cos(th), 0 * th, np.sin(th)], 1) * u) for d, u in ((-.09, 0), (-.08, .05), (.08, .05), (.09, 0), (.08, -.04), (-.08, -.04), (-.09, 0))]; sweep(name + "band", rows, m, closed=False)
    t2 = np.linspace(0, 6.2832, 40, endpoint=False)
    for sg in (1, -1):
        cup = lambda r, x: T(np.stack([0 * t2 + sg * x, cy + np.cos(t2) * r * .86, cz + np.sin(t2) * r], 1)); x0 = wx - .11
        sweep(name + "pad", [cup(.02, x0 - .01), cup(.17, x0 - .01), cup(.27, x0), cup(.30, x0 + .05), cup(.27, x0 + .1)], pad); sweep(name + "cup", [cup(.27, x0 + .09), cup(.28, x0 + .13), cup(.25, x0 + .21), cup(.16, x0 + .24), cup(.02, x0 + .24)], m); sweep(name + "ring", [cup(.15, x0 + .235), cup(.155, x0 + .255), cup(.13, x0 + .26), cup(.125, x0 + .235)], acc)


def headshell(q, n=(120, 60), low=-1.0):
    """How far the head's surface is from its middle, in every direction: a base for turbans, caps and head scarves."""
    c = np.array([0, q.cy0, .30]); t = BVHTree.FromPolygons(q.flat[:13380].tolist(), q.tris.tolist()); az = np.linspace(0, 6.2832, n[0], endpoint=False); el = np.linspace(low, math.pi / 2, n[1]); R = np.zeros((n[1], n[0]))
    D = lambda a, e: np.stack([np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)], -1); A, E = np.meshgrid(az, el); U = D(A, E)
    for i in range(n[1]):
        for j in range(n[0]): h = t.ray_cast(Vector(c + U[i, j] * 4), Vector(-U[i, j]))[0]; R[i, j] = np.linalg.norm(np.array(h) - c) if h else np.nan
    return c, az, el, U, R


def _soften(R, k=6):
    for _ in range(k): R = (R + np.roll(R, 1, 1) + np.roll(R, -1, 1) + np.r_[R[:1], R[:-1]] + np.r_[R[1:], R[-1:]]) / 5
    return R


def turban(q, w, name):
    c, az, el, U, R = headshell(q, (240, 130), -.75); R = _soften(np.nan_to_num(R, nan=1.0), 24); A, E = np.meshgrid(az, el); ca = np.cos(A); a = np.abs(np.where(A > math.pi, A - 6.2832, A))
    low = .27 - .66 * smooth(.50, 1.55, a) - .14 * smooth(1.8, 2.9, a); v = (E - low) / (math.pi / 2 - low)                        # the lower edge: straight over the forehead, over the upper part of the ears, low at the neck
    n = w.get("folds", 7); up = np.exp(-(a * a / (a + .12)) / .62); lay = (v * 1.05 - .36 * up * (1 - .45 * v)) * n + 4; saw = lay - np.floor(lay); st = saw ** .85 * (1 - smooth(.88, 1, saw))                        # even folds from both sides, rising to a point in front
    th = w.get("high", .34); vv = np.clip(v, 0, 1); big = .06 + th * smooth(-.12, .42, vv) * (1 - .25 * smooth(.6, 1, vv)); r = R + big + .095 * st * (1 - smooth(.80, .97, v)) + .05 * up * np.exp(-((v - .55) / .30) ** 2); P = c + U * r[..., None]; P[..., 2] += w.get("tall", .30) * smooth(.30, .95, vv)
    rows, idx, m = P.shape[0], P.shape[1], cloth(name, w); low_i = np.clip(np.searchsorted(el, low[0]), 0, rows - 2)
    G = np.zeros((90, idx, 3)); inner = np.zeros((idx, 3))
    for j in range(idx): e = np.linspace(low[0, j], el[-1], 90); G[:, j] = np.stack([np.interp(e, el, P[:, j, k]) for k in range(3)], 1); inner[j] = c + U[low_i[j], j] * (R[low_i[j], j] + .01)
    o = sweep(name, [q.fromhead(x) for x in np.concatenate([inner[None], (inner * .35 + G[0] * .65)[None], G])], m, sub=1); q.garments.append(o)
    if w.get("under"): ed = c + U[np.clip(low_i - 2, 0, None), np.arange(idx)] * (R[low_i, np.arange(idx)] + .045)[:, None]; k = np.nonzero(a[0] < .75)[0]; k = k[np.argsort(np.where(az[k] > math.pi, az[k] - 6.2832, az[k]))]; tube(name + "under", q.fromhead(line(ed[k], 60, 6)), np.interp(np.linspace(-1, 1, 60), [-1, 0, 1], [.004, .04, .004]), plain(name + "u", w["under"], .8))


def cap(q, w, name):
    c, az, el, U, R = headshell(q, (160, 70), -.2); R = _soften(np.nan_to_num(R, nan=1.0), 14); A, E = np.meshgrid(az, el); tilt = w.get("up", .34) - .30 * (1 - np.cos(A)) / 2; back = w.get("back", 0); m = cloth(name, w); G = np.zeros((40, 160, 3)); In = np.zeros((160, 3)); face = -1 if back else 1
    for j in range(160): lo = w.get("up", .34) - .34 * (1 - math.cos(az[j])) / 2; e = np.linspace(lo, el[-1], 40); r = np.interp(e, el, R[:, j]) + .09 + .06 * np.sin(np.linspace(0, math.pi, 40)); d = np.stack([math.sin(az[j]) * np.cos(e), -math.cos(az[j]) * np.cos(e), np.sin(e)], 1); G[:, j] = c + d * r[:, None]; In[j] = c + d[0] * (r[0] - .06)
    o = sweep(name, [q.fromhead(x) for x in np.r_[In[None], G]], m); q.garments.append(o); sm = plain(name + "seam", w.get("seam", w.get("colour", "#222222")), .8); ballat(name, q.fromhead(G[-1].mean(0)[None])[0] + [0, 0, .02], (.06, .06, .03), m)
    for j in range(13, 160, 27): tube(name + "seam", q.fromhead(G[2:, j] + unit(G[2:, j] - c) * .004), .008, sm, n=5, sub=0)
    a = np.linspace(-1.05, 1.05, 50); bi = [int(round((x + (math.pi if back else 0)) % 6.2832 / 6.2832 * 160)) % 160 for x in a]; e0 = G[1][bi]; dirn = np.array([0, -1 if not back else 1, 0]); L = .78 * np.cos(a / 1.05 * math.pi / 2) ** .55; rows = []
    for t in np.linspace(0, 1, 8): rows.append(q.fromhead(e0 + dirn * (L * t)[:, None] + np.array([0, 0, 1]) * (-.10 * t - .10 * t * t + .10 * (np.cos(a) - .5) * 0 - .10 * (a / 1.05) ** 2 * t)[:, None]))
    sweep(name + "peak", rows, cloth(name + "peak", {**w, "colour": w.get("peak", w.get("colour"))}), closed=False, thick=.035)


def scarf(q, w, name):
    """Hijab: over the hair, close round the face, crossed under the chin and falling on the chest."""
    c, az, el, U, R = headshell(q, (200, 100), -1.35); R = _soften(np.nan_to_num(R, nan=.9), 30); A, E = np.meshgrid(az, el); fx, fz, zc = w.get("faceWide", .66), w.get("faceTall", .97), w.get("faceAt", -.30)
    cz = q.lipz - .29; th = np.linspace(0, 6.2832, 200, endpoint=False); tr = BVHTree.FromPolygons(q.flat[:13380].tolist(), q.tris.tolist()); neck = J(q, "neck"); hd = q.tohead(neck[None])[0]
    top = w.get("line", .60) * q.top; bot = cz - .17; mid = (top + bot) / 2; face = []
    for t in th:                                                                                        # the opening round the face, on the skin
        x, z = fx * math.sin(t) * (1 - .10 * (math.cos(t) < 0) * abs(math.cos(t))), mid + (top - bot) / 2 * math.cos(t); h = tr.ray_cast(Vector((x, -4, z)), Vector((0, 1, 0)))[0]; y = h[1] if h else -.3; face.append((x, min(y, -.02 if z > cz + .02 else -.12) - .02, z))
    face = ring(np.array(face), 200, 10); rows = [face + [0, .05, 0], face + [0, -.02, 0]]
    # from the opening back over the head and down the neck, as rings that open wider and wider
    bodyt = BVHTree.FromPolygons([tuple(x) for x in q.now[:13380]], q.tris.tolist()); G = []; back = np.array([0, q.cy0 + .55, .35]); m_ = 46; rad = lambda x: np.array([np.interp(1, [0, 1], [0, 1])] * len(x))
    for i in range(1, m_ + 1):
        s = i / m_; a = s * math.pi * .5; out = np.stack([np.sin(th) * (fx + .36 * math.sin(min(1, s * 2.2) * math.pi / 2)), np.full(200, face[:, 1].mean() + .15 + s * 1.65), mid + .02 + np.cos(th) * ((top - bot) / 2 + .32 * math.sin(min(1, s * 2.2) * math.pi / 2))], 1)
        k = 1 - smooth(.55, 1.0, np.full(200, s)); sh = np.sqrt(np.clip(1 - ((s - .35) / .68) ** 2, 0, 1)) if s > .35 else 1; out[:, 0] *= sh; out[:, 2] = (out[:, 2] - .30) * sh + .30; bl = smooth(0, .22, s); G.append(face * (1 - bl) + out * bl)
    G = np.array(rows + G); t3 = BVHTree.FromPolygons(q.flat[:13380].tolist(), q.tris[~q.ears[q.tris].any(1)].tolist())
    for i in range(2, len(G)):
        for j in range(200):
            p = G[i, j]; h, n, _, d = t3.find_nearest(Vector(p)); k = (Vector(p) - h).dot(n); lim = .05 + .05 * min(1, i / 12)
            if d < lim or k < 0: G[i, j] = np.array(h) + np.array(n) * lim
    fold = np.random.RandomState(3); up = np.cos(th); W = np.zeros(G.shape[:2])
    for f in range(9): W += .010 * np.sin(np.arange(len(G))[:, None] / len(G) * fold.uniform(5, 16) + th[None] * fold.randint(1, 4) + fold.rand() * 6.3)
    G = G + unit(G - np.array([0, q.cy0, .2])) * (W * smooth(1, 10, np.arange(len(G)))[:, None])[..., None]
    m = cloth(name, w); o = sweep(name, [q.fromhead(x) for x in G], m, thick=.02); q.garments.append(o)
    _cowl(q, w, name, m, face, cz)


def _cowl(q, w, name, m, face, cz):
    """The part under the chin: soft rings of cloth round the neck that fall onto the chest."""
    n = J(q, "neck"); th = np.linspace(0, 6.2832, 160, endpoint=False); tr = BVHTree.FromPolygons(np.concatenate([_arr(o)[0] for o in q.garments[:1]] or [q.now[:13380]]).tolist(), _arr(q.garments[0])[1]) if q.garments and q.garments[0].name != name else BVHTree.FromPolygons(q.now[:13380].tolist(), q.tris.tolist()); rows = []; r0 = np.random.RandomState(8); jaw = q.fromhead(np.array([[0, face[:, 1].min() + .28, cz - .02]]))[0]
    st = [(jaw[2] + .16, .58, .70), (jaw[2] - .06, .66, .72), (jaw[2] - .26, .76, .80), (jaw[2] - .48, .90, .92), (jaw[2] - .72, 1.12, 1.06), (jaw[2] - .98, 1.38, 1.18), (jaw[2] - 1.28, 1.62, 1.28), (jaw[2] - 1.62, 1.80, 1.36), (jaw[2] - 1.98, 1.92, 1.42)]; Z = np.linspace(0, len(st) - 1, 54); st = np.array(st)
    for i, zz in enumerate(Z):
        z, a, b = (np.interp(zz, range(len(st)), st[:, k]) for k in range(3)); k = zz / (len(st) - 1); f = np.zeros(160)
        x = np.sin(th) * a; y = n[1] - .25 - np.cos(th) * b; swag = np.cos(th) ** 2 * (np.cos(th) > 0); ph = zz * 2.1 + .9 * np.sin(th + .5) * 1.5; f = (.050 * np.abs(np.sin(ph * 1.3 + th * 1.0)) + .035 * np.sin(ph * 2.3 - th * 2.0 + 1)) * (.5 + swag) * smooth(0, .15, k); zz2 = z - .22 * swag * smooth(0, .4, k) * (1 - k * .3); rows.append(np.stack([x + np.sin(th) * f, y - np.cos(th) * f, zz2], 1))
    R = np.array(rows)
    for i in range(len(R)):
        for j in range(160):
            h, nn, _, d = tr.find_nearest(Vector(R[i, j])); kk = (Vector(R[i, j]) - h).dot(nn)
            if (d < .06 or kk < 0) and R[i, j, 2] < n[2] + .1: R[i, j] = np.array(h) + np.array(nn) * (.06 + .02 * math.sin(j * .4 + i * .3))
    for _ in range(2): R[1:-1] = (R[:-2] + 2 * R[1:-1] + R[2:]) / 4; R = (np.roll(R, 1, 1) + 2 * R + np.roll(R, -1, 1)) / 4
    o = sweep(name + "cowl", R, m, thick=.025); q.garments.append(o)


PIECES = dict(tee=tee, kurta=kurta, shirt=shirt, hoodie=hoodie, blazer=blazer, drape=drape, glasses=glasses, earrings=earrings, dot=dot, nosepin=nosepin, chain=chain, headphones=headphones, turban=turban, cap=cap, scarf=scarf, hearing=hearing)


def dress(q, body):
    q.garments = []; hv = q.b.w["head"][:13380] > .99; y = q.flat[:13380][hv][:, 1]; q.cy0 = (y.max() + y.min()) / 2 + .05
    c = mesh("collider", q.now[q.b.verts("helper-tights")], [[k for k in f] for f in _tight(q)], None); solid(c, thick=.025); c.hide_render = True
    for i, w in enumerate(q.p.get("wear", [])): PIECES[w["piece"]](q, w, f"{w['piece']}{i}")
    bpy.data.objects.remove(c)


def _tight(q):
    i = q.b.verts("helper-tights"); at = {x: k for k, x in enumerate(i)}; return [[at[x] for x in q.b.faces[j]] for j in q.b.group["helper-tights"][1]]
