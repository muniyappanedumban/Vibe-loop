"""Hair, brows, lashes and stubble as real strands. Hair is grown: guide strands leave the scalp in the combing direction, fall, and are kept off the head, the clothes and
the face; then many strands are laid between the guides, gathered into locks, curled and loosened. One style is a handful of numbers in the person's file."""
import math
import bpy, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from human import ball, smooth
from look import Mat, rgb

UP = np.array([0, 0, 1.0])
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def strands(name, P, R, mat, colour=None):
    """P: strands x points x 3, R: radius of the same shape without the last axis."""
    n, m, _ = P.shape; c = bpy.data.objects.get(name)
    if c is None: d = bpy.data.hair_curves.new(name); c = bpy.data.objects.new(name, d); bpy.context.scene.collection.objects.link(c); d.materials.append(mat); d.add_curves([m] * n)
    d = c.data; d.attributes["position"].data.foreach_set("vector", P.astype("f").ravel())
    (d.attributes.get("radius") or d.attributes.new("radius", "FLOAT", "POINT")).data.foreach_set("value", R.astype("f").ravel()); d.update_tag(); return c


def dye(name, a, b=None, at=.6, rough=.32, var=.25):
    """Hair material: colour a, towards the ends colour b from the place `at` on."""
    q = Mat(name); h = q.n("BsdfHairPrincipled"); h.parametrization = "COLOR"; i = q.n("HairInfo"); a = rgb(a); c = a
    if b: c = q.mix(q.math("MULTIPLY", q.math("SUBTRACT", i.outputs["Intercept"], at - .12), 1 / .3, True), a, rgb(b))
    v = q.math("ADD", 1 - var / 2, q.math("MULTIPLY", i.outputs["Random"], var)); s = q.n("HueSaturation"); q.link(v, s.inputs["Value"])
    if hasattr(c, "links"): q.link(c, s.inputs["Color"])
    else: s.inputs["Color"].default_value = (*c, 1)
    q.link(s.outputs[0], h.inputs["Color"]); h.inputs["Roughness"].default_value = rough; h.inputs["Radial Roughness"].default_value = .4; h.inputs["Coat"].default_value = .1; h.inputs["Random Roughness"].default_value = .3
    q.link(h.outputs[0], q.t.nodes["Material Output"].inputs[0]); return q.m


def matt(name, c): q = Mat(name); q.set(Base_Color=(*rgb(c), 1), Roughness=.8, Specular_IOR_Level=.15); return q.m


class Bind:
    """Points glued to the skin: which triangle, where in it. They follow every expression."""
    def __init__(s, q, pts):
        t = BVHTree.FromPolygons(q.flat.tolist(), q.tris.tolist()); s.tri = np.zeros(len(pts), int); s.ba = np.zeros((len(pts), 3))
        for k, x in enumerate(pts): s.tri[k] = t.find_nearest(Vector(x))[2]
        s.set(q, np.asarray(pts))
    def set(s, q, x):
        a, b, c = (q.flat[q.tris[s.tri][:, i]] for i in range(3)); v0, v1, v2 = b - a, c - a, x - a; d = lambda i, j: (i * j).sum(1); den = d(v0, v0) * d(v1, v1) - d(v0, v1) ** 2 + 1e-12
        v = (d(v1, v1) * d(v2, v0) - d(v0, v1) * d(v2, v1)) / den; w = (d(v0, v0) * d(v2, v1) - d(v0, v1) * d(v2, v0)) / den; v, w = np.clip(v, 0, 1), np.clip(w, 0, 1); s.ba = np.stack([1 - v - w, v, w], 1)
    def at(s, V, q):
        t = V[q.tris[s.tri]]; return (t * s.ba[..., None]).sum(1), unit(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]))


def front(q, x, z):
    """The point of the face straight behind (x, z), seen from the front."""
    if not hasattr(q, "fronttree"): q.fronttree = BVHTree.FromPolygons(q.flat.tolist(), q.tris.tolist())
    return [np.array(q.fronttree.ray_cast(Vector((a, -4, b)), Vector((0, 1, 0)))[0] or (a, -.5, b)) for a, b in zip(x, z)]


def scatter(q, n, chance):
    """n points on the head's skin, by a chance between 0 and 1 for every point; only what the function likes stays."""
    T = q.tris[(q.b.w["head"][q.tris].min(1) > .15) & ~q.ears[q.tris].any(1)]; a, b, c = (q.flat[T[:, i]] for i in range(3)); ar = np.linalg.norm(np.cross(b - a, c - a), axis=1); out = []
    k = np.random.choice(len(T), n, p=ar / ar.sum()); u, v = np.random.rand(2, n); f = u + v > 1; u[f], v[f] = 1 - u[f], 1 - v[f]
    x = a[k] + (b - a)[k] * u[:, None] + (c - a)[k] * v[:, None]; nn = unit(np.cross(b - a, c - a))[k]; g = np.random.rand(n) < chance(x, nn); return x[g], nn[g]


# ---------- the face's own hair ----------
def face(q, body):
    p = q.p
    if not hasattr(q, "fh"): q.fh = _facehair(q)
    for name, b, m, k, mat, lift in q.fh:                                       # brows and stubble: every point of a strand is bound
        x, n = b.at(q.cur, q); x = x + n * lift[:, None]; strands(name, x.reshape(-1, m, 3), k, mat)
    lashes(q)


def _facehair(q):
    p = q.p; out = []; w = p.get("brows", {}); ex, r = q.ex, q.r; rnd = np.random.RandomState(5); hc = p["hair"].get("colour", "#120C0A")
    n = int(900 * w.get("dense", 1)); t = rnd.rand(n) ** .82; hgt, arch, ang, thick, lng = (w.get(k, d) for k, d in (("height", 1.42), ("arch", .22), ("angle", 0), ("thick", .30), ("long", 1)))
    path = lambda t: (ex + r * (-1.12 + 2.75 * lng * t), r * (hgt + arch * np.sin(np.pi * np.clip(t * .82 + .08, 0, 1)) * 1.5 - arch * .75 + ang * (t - .5) - .35 * np.clip(t - .7, 0, 1) * (1 + arch)))
    prof = thick * r * (1 - smooth(.55, 1.02, t) * .82) * (.45 + .55 * smooth(0, .30, t)); off = (rnd.rand(n) + rnd.rand(n) * .5 - .75) * 1.0; X, Z = path(t); Z = Z + off * prof
    t2 = np.clip(t + .05, 0, 1.2); dx, dz = path(t2)[0] - path(t)[0], path(t2)[1] - path(t)[1]; a = np.arctan2(dz, dx) - off * .45 + (1 - smooth(0, .22, t)) * .55 + rnd.randn(n) * .04; L = (.075 + .03 * rnd.rand(n)) * (.6 + .4 * smooth(0, .12, t)) * (r / .2) * (1 - .3 * t)
    s = np.linspace(0, 1, 5); pts = [];
    for sg in (1, -1):
        px = X[:, None] + np.cos(a - 0)[:, None] * L[:, None] * s; pz = Z[:, None] + np.sin(a)[:, None] * L[:, None] * s - (s ** 2) * L[:, None] * .12; pts += front(q, sg * px.ravel(), pz.ravel())
    rad = np.tile(np.array([.0010, .0019, .0018, .0012, .0003]), (2 * n, 1)); out.append(("brows", Bind(q, pts), 5, rad, matt("browdye", w.get("colour", hc)), np.tile(np.array([-.001, .004, .007, .008, .006]), 2 * n)))
    b = p.get("beard")
    if b:
        mask = _onpoints(q, q.beard); x, nn = scatter(q, int(90000 * b.get("dense", 1)), lambda x, n_: mask(x) ** 1.5 * b.get("cover", 1)); L = b.get("long", .06) * (.6 + .6 * np.random.rand(len(x))); d = unit(np.stack([x[:, 0] * .25, np.zeros(len(x)) - .25, -np.ones(len(x))], 1) + np.random.randn(len(x), 3) * .22); d = unit(d - (d * nn).sum(1, keepdims=True) * nn + nn * b.get("lift", .5))
        q.stub = (Bind(q, x), d, L); m = 4 if b.get("long", .06) < .12 else 7
        s = np.linspace(0, 1, m); P = x[:, None] + d[:, None] * (L[:, None] * s)[..., None] - UP * ((s ** 2) * .35 * L[:, None])[..., None]; bi = q.stub[0]
        # hairs are longer than the bound skin point: keep the root bound and carry the rest along
        class Beard:
            def at(self, V, q): a, n1 = bi.at(V, q); a0, n0 = bi.at(q.flat, q); g = P + (a - a0)[:, None]; g = np.where(True, g, g); return q.fromhead_all(g.reshape(-1, 3), bi) if False else (g.reshape(-1, 3), np.zeros((g.size // 3, 3)))
        rad = b.get("thick", .0035) * np.tile(1 - .8 * s ** 2, (len(x), 1)); out.append(("beard", Beard(), m, rad, matt("bearddye", b.get("colour", hc)), np.zeros(len(x) * m)))
    return out


def _onpoints(q, val):
    from mathutils.kdtree import KDTree
    k = KDTree(len(val)); [k.insert(Vector(x), i) for i, x in enumerate(q.flat[:len(val)])]; k.balance()
    def f(x):
        r = np.zeros(len(x))
        for i, y in enumerate(x): h = k.find_n(Vector(y), 3); w = np.array([1 / (a[2] + 1e-4) for a in h]); r[i] = (w * val[[a[1] for a in h]]).sum() / w.sum()
        return r
    return f


def lashes(q):
    """One soft dark band along the upper lid, thin at the inner corner, longer outside, and a hint of a line below."""
    w = q.p.get("lashes", {}); out = q.R @ np.array([0, -1.0, 0]); up = q.R @ UP; X = q.R @ np.array([1.0, 0, 0])
    for sd in "lr":
        c, rr = ball(q.now[q.b.verts(f"helper-{sd}-eye")])
        for g, L in (("2", w.get("long", .048)),):
            i = q.b.verts(f"helper-{sd}-eyelashes-{g}"); i = i[np.linalg.norm(q.now[i] - c, axis=1) < rr * 1.13]; v = q.cur[i]; sg = 1 if sd == "l" else -1; v = v[np.argsort(q.now[i] @ X * sg)]; seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(v, axis=0), axis=1))]; n = 48; t = np.linspace(0, 1, n)
            x = np.stack([np.interp((.02 + t * (.90 if g == "2" else .8)) * seg[-1], seg, v[:, k]) for k in range(3)], 1)
            for _ in range(14): x[1:-1] = (x[:-2] + 2 * x[1:-1] + x[2:]) / 4
            opened = np.clip((((x - c) @ up) / rr + .30) * 2, 0, 1)[:, None] if g == "2" else np.zeros((n, 1)); d = unit(unit(x - c) + X * sg * (t[:, None] - .30) * 1.1 + up * (opened * .9 - .25 if g == "2" else -.8))
            k = L * (q.r / .2) * (.16 + .84 * smooth(.05, .62, t) if g == "2" else np.ones(n)) * np.clip((1 - t) / .34, 0, 1) ** .8 * np.sqrt(np.clip(t / .06, 0, 1)); nrm = unit(np.cross(np.gradient(x, axis=0), d)); base = x + out * .018 + unit(x - c) * .030
            row = lambda u, h: base + d * (k * u)[:, None] + up * (opened[:, 0] * k * .35 * u * u)[:, None] + nrm * (h * (1 - u) * .011)
            R = [row(u, h) for u, h in ((-.12, 0), (0, 1), (.35, 1), (.7, 1), (1, 0), (.7, -1), (.35, -1), (0, -1), (-.12, 0))]; V = np.array(R); nm = f"lash{sd}{g}"; o = bpy.data.objects.get(nm)
            if o is None: from wear import sweep; o = sweep(nm, V, matt(nm, w.get("colour", "#0B0706") if g == "2" else w.get("lowColour", "#3A211A")), closed=False, sub=1)
            o.data.vertices.foreach_set("co", V.reshape(-1, 3).ravel()); o.data.update()


# ---------- the hair of the head ----------
LINE = [(0, .60), (20, .605), (38, .56), (50, .42), (62, .20), (71, -.10), (79, -.10), (86, .16), (108, .16), (117, -.12), (132, -.40), (180, -.52)]


def grow(q, body):
    st = q.p["hair"]; q.hairmat = dye("hairdye", st.get("colour", "#120C0A"), st.get("ends"), st.get("endsAt", .6), st.get("rough", .30))
    if st.get("kind") == "none": return
    dep = bpy.context.evaluated_depsgraph_get()
    V, Fc = [q.now[:13380]], [q.tris]; n0 = 13380
    for o in getattr(q, "garments", []):
        m = o.evaluated_get(dep).to_mesh(); m.calc_loop_triangles(); a = np.zeros(len(m.vertices) * 3); m.vertices.foreach_get("co", a); f = np.zeros(len(m.loop_triangles) * 3, int); m.loop_triangles.foreach_get("vertices", f); V.append(a.reshape(-1, 3)); Fc.append(f.reshape(-1, 3) + n0); n0 += len(V[-1])
    q.solid = BVHTree.FromPolygons(np.concatenate(V).tolist(), np.concatenate(Fc).tolist()); q.headtree = BVHTree.FromPolygons(q.now[:13380].tolist(), q.tris.tolist())
    for k, t in enumerate(st.get("tails", [])): tail(q, t, f"tail{k}")
    for k, part in enumerate(st.get("parts", [st])): _grow(q, {**{a: b for a, b in st.items() if a != "parts"}, **part}, "hair" + str(k))


def where(q, x):
    a = np.degrees(np.arctan2(np.abs(x[:, 0]), -(x[:, 1] - q.cy))); return a, x[:, 2] / q.top


def hairline(q, st, x):
    a, h = where(q, x); L = np.array(LINE, float).copy(); L[:3, 1] += st.get("line", 0); L[2:4, 1] += st.get("temple", 0); return h - np.interp(a, L[:, 0], L[:, 1])


def comb(q, st, x, nn):
    """The way the hair is combed at a place of the unturned head."""
    k = st.get("comb", "part"); c = np.zeros_like(x); px = st.get("part", 0); side = np.where(x[:, 0] >= px, 1.0, -1.0); q.side = side; a, h = where(q, x)
    if k == "part": low = 1 - smooth(.15, .75, h) * (1 - .6 * smooth(100, 150, a)); c[:] = np.stack([side * (1.0 - .85 * low * smooth(80, 130, a)), st.get("back", .35) * (1 - low * .5), -.25 - 1.2 * low], 1)
    elif k == "crown": w = np.array([st.get("part", .1), q.cy + .55, q.top * 1.02]); c[:] = x - w; c[:, 0] += st.get("sweep", 0) * smooth(.4, .9, h)
    elif k == "back": c[:] = [0, 1, -.15]; c[:, 0] = x[:, 0] * .5 + st.get("sweep", 0) * smooth(.4, .9, h)
    elif k == "to": c[:] = np.array(st["at"]) * [1, 1, q.top] + [0, q.cy, 0] - x
    return unit(c - (c * nn).sum(1, keepdims=True) * nn)


def _grow(q, st, name):
    edge = st.get("edge", .05); zone = st.get("zone"); g = lambda v, d=None: st.get(v, d)
    def chance(x, n):
        m = smooth(-edge, edge, hairline(q, st, x)); a, h = where(q, x); m = m * ((x[:, 2] > 0) | (x[:, 1] > q.eary + .12) | (a < 82))
        if zone: m = m * ((h >= zone[0]) & (h <= zone[1]) & (a >= zone[2]) & (a <= zone[3]))
        if g("half"): m = m * (x[:, 0] * g("half") > 0)
        if g("bare"): m = m * (np.abs(x[:, 0] - st.get("part", 0)) > .012)                          # the parting shows a little skin
        return m
    gx, gn = scatter(q, g("guides", 5200), chance); cx, cn = scatter(q, g("count", 150000), chance); cx = cx[:g("keep", 76000)]; cn = cn[:len(cx)]; m = g("points", 26)
    a, h = where(q, gx); L = g("long", [1.6, 1.2, 1.4]); top = smooth(.45, .8, h); bk = smooth(100, 140, a); ln = (L[0] * top + (1 - top) * (L[1] * (1 - bk) + L[2] * bk)) * (1 + (np.random.rand(len(gx)) - .5) * g("uneven", .15))
    if g("fringe"): fr = g("fringe"); f = smooth(fr.get("width", 38) + 6, fr.get("width", 38) - 4, a) if False else (1 - smooth(fr.get("width", 38) - 6, fr.get("width", 38) + 6, a)) * (1 - smooth(fr.get("deep", .30), fr.get("deep", .30) + .08, hairline(q, st, gx))); ln = ln * (1 - f) + f * fr.get("long", 1.0) * (1 + (np.random.rand(len(gx)) - .5) * .2)
    else: f = np.zeros(len(gx))
    C = comb(q, st, gx, gn); side = q.side.copy(); lift = np.full(len(gx), g("lift", .35)) + f * (g("fringe", {}) or {}).get("lift", 0)
    if g("fringe") and "dir" in g("fringe"): fd = unit(np.stack([side * g("fringe")["dir"][0], np.full(len(gx), g("fringe")["dir"][1]), np.full(len(gx), g("fringe")["dir"][2])], 1)); C = unit(C * (1 - f[:, None]) + fd * f[:, None])
    G = _fall(q, st, gx, gn, C, lift, ln, side, f, m, top); _lay(q, st, name, gx, G, cx, cn, side, m)


def _fall(q, st, gx, gn, C, lift, ln, side, f, m, top):
    R = q.R; P = q.fromhead(gx); N = gn @ R.T; D = unit(N * lift[:, None] + (C @ R.T) * (1 - lift)[:, None]); C = C @ R.T; ds = ln / (m - 1); out = [P.copy()]
    grav, keep, vol, ramp = (st.get(k, d) for k, d in (("fall", 1.6), ("keep_dir", 1.0), ("volume", .10), ("ramp", .35))); opn = st.get("open", [.62, .78]); fo = (st.get("fringe") or {}).get("open", [.36, .80]); at = np.array(st["at"]) * [1, 1, q.top] + [0, q.cy, 0] if "at" in st else None; X = R @ np.array([1.0, 0, 0]); done = np.zeros(len(gx), bool)
    for i in range(1, m):
        s = ds * i; t = i / (m - 1); w = np.exp(-s / .45)[:, None]; D = unit(D + (C * (st.get("hold", .5) * keep) * w - UP * (grav * (1 - .6 * w))) * ds[:, None])
        if at is not None: A = q.fromhead(at[None])[0]; to = A - P; dist = np.linalg.norm(to, axis=1); D = unit(D * .25 + unit(to)); step = np.minimum(ds, dist)[:, None]
        else: step = ds[:, None]
        P = P + D * step; clr = .02 + vol * smooth(0, ramp, s) * (.55 + .45 * top) * (1 if at is None else np.clip(dist / .5, .0, 1)); H = q.tohead(P)
        for j in range(len(P)):
            loc, n, _, d = q.solid.find_nearest(Vector(P[j])); k = (Vector(P[j]) - loc).dot(n)
            if d < clr[j] or (k < 0 and d < .6): P[j] = np.array(loc) + np.array(n) * clr[j]; b = D[j] @ np.array(n); D[j] = D[j] - min(0, b) * np.array(n)
        if at is None:                                                                              # the face stays free, as far as the style wants it
            H = q.tohead(P); o0 = opn[0] * (1 - f) + fo[0] * f; o1 = opn[1] * (1 - f) + fo[1] * f; zf = smooth(.62 * q.top, -.05, H[:, 2]) if False else 1 - smooth(-.05, .62 * q.top, H[:, 2]); lim = o0 + (o1 - o0) * zf; infront = H[:, 1] < q.eary - .30
            x = H[:, 0] * side; bad = infront & (x < lim) & (H[:, 2] < .66 * q.top) & (H[:, 2] > -1.6); H[bad, 0] = side[bad] * (x[bad] + (lim[bad] - x[bad]) * .45); P = np.where(bad[:, None], q.fromhead(H), P)
            tk = st.get("tuck", 0)
            if tk: k = (side == np.sign(tk)) & (H[:, 2] < q.earz + .32) & (H[:, 1] < q.eary + .16) & (f < .5); H[k, 1] += (q.eary + .16 - H[k, 1]) * .5; P = np.where(k[:, None], q.fromhead(H), P)
        out.append(P.copy())
    G = np.stack(out, 1)
    for _ in range(st.get("even", 2)): G[:, 1:-1] = (G[:, :-2] + G[:, 1:-1] * 2 + G[:, 2:]) / 4
    return G


def _lay(q, st, name, gx, G, cx, cn, side, m):
    from mathutils.kdtree import KDTree
    g = lambda v, d=None: st.get(v, d); cs = np.where(cx[:, 0] >= g("part", 0), 1.0, -1.0) if g("comb", "part") == "part" else np.ones(len(cx)); gs = side if g("comb", "part") == "part" else np.ones(len(gx)); n = len(cx); idx = np.zeros((n, 4), int); wt = np.zeros((n, 4))
    for s in (1.0, -1.0):
        gi, ci = np.nonzero(gs == s)[0], np.nonzero(cs == s)[0]
        if not len(gi) or not len(ci): continue
        k = KDTree(len(gi)); [k.insert(Vector(gx[i]), int(i)) for i in gi]; k.balance()
        for c in ci: r = k.find_n(Vector(cx[c]), 4); r = r + [r[-1]] * (4 - len(r)); idx[c] = [a[1] for a in r]; w = np.array([1 / (a[2] + .01) ** 2 for a in r]); wt[c] = w / w.sum()
    root = q.fromhead(cx); rel = G - G[:, :1]; P = root[:, None] + (rel[idx] * wt[..., None, None]).sum(1); t = np.linspace(0, 1, m)[None, :, None]
    # locks: every strand leans to the lock leader next to it
    nl = g("locks", 500); lead = np.random.choice(n, min(nl, n), replace=False); k = KDTree(len(lead)); [k.insert(Vector(cx[i]), j) for j, i in enumerate(lead)]; k.balance(); own = np.array([k.find(Vector(x))[1] for x in cx]); cl = g("clump", .55); Lp = P[lead][own]
    P = P + (Lp - P) * cl * smooth(.12, .85, t) * (1 - g("splay", .25) * smooth(.7, 1, t)) * (1 - .3 * np.random.rand(n, 1, 1)) * np.clip(np.linalg.norm(P[:, -1] - P[:, 0], axis=1) / .5, .25, 1)[:, None, None]
    seg = np.linalg.norm(np.diff(P, axis=1), axis=2); arc = np.concatenate([np.zeros((n, 1)), np.cumsum(seg, 1)], 1); T = unit(np.gradient(P, axis=1)); a1 = unit(np.cross(T, np.array([.13, .9, .4]))); a2 = np.cross(T, a1)
    rn = np.random.RandomState(g("seed", 2)); ph, hand, wl = rn.rand(nl) * 6.283, np.where(rn.rand(nl) < .5, 1, -1), g("wave", .8) * (.8 + .4 * rn.rand(nl))
    if g("curl"): A = g("curl") * smooth(0, g("curlFrom", .5), arc) * (.7 + .5 * rn.rand(nl)[own])[:, None]; th = arc / wl[own][:, None] * 6.283 * hand[own][:, None] + ph[own][:, None] + np.random.randn(n, 1) * g("loose", .25); P = P + a1 * (A * np.cos(th))[..., None] + a2 * (A * np.sin(th) * g("round", 1))[..., None]
    fz = g("frizz", .008); w1, w2, w3 = (np.random.rand(n, 1) * 6.283 for _ in range(3)); P = P + (a1 * (np.sin(arc * 4.1 + w1) + .5 * np.sin(arc * 9 + w2))[..., None] + a2 * (np.sin(arc * 3.3 + w3))[..., None]) * (fz * smooth(0, .5, arc))[..., None]
    fly = np.random.rand(n) < g("fly", .004); P[fly] = P[fly] + (np.random.randn(fly.sum(), 1, 3) * .10 + UP * .03) * smooth(.2, 1, t) * np.minimum(1, arc[fly, -1:, None])
    H = np.abs(hairline(q, st, cx)); fine = .55 + .45 * smooth(0, .16, H); short = 1 - g("baby", .35) * (H < .05) * np.random.rand(n)                              # finer, shorter hair at the hairline
    if g("baby", .35): P = P[:, :1] + _cut(P, short) - P[:, :1]
    P = P[:, :1] + _cut(P, 1 - g("soft", .16) * np.random.rand(n) ** 1.5) - P[:, :1]
    H_ = q.tohead(P.reshape(-1, 3)).reshape(P.shape); own2 = np.sign(cx[:, 0] - g("part", 0)); bad = np.zeros(n, bool); yf = q.eary - .30; k = np.arange(2, m, 2)
    for z0, z1, wx in (((.30 * q.top, .56 * q.top, .0 if g("fringe") and g("fringe").get("over") else .42),) + ((-.55, .30 * q.top, .60), (-1.15, -.55, .42))): bad |= ((np.abs(H_[:, k, 0]) < wx) & (H_[:, k, 1] < yf) & (H_[:, k, 2] > z0) & (H_[:, k, 2] < z1)).any(1)
    near = np.nonzero(((np.abs(H_[:, :, 0]) < .75) & (H_[:, :, 2] < -.35) & (H_[:, :, 2] > -2.2)).any(1) & ~bad)[0]
    for i in near:
        for j in range(4, m, 3):
            h, nn_, _, d = q.solid.find_nearest(Vector(P[i, j]))
            if (Vector(P[i, j]) - h).dot(nn_) < 0 and d < .5: bad[i] = True; break
    P, n, fine, fly = P[~bad], int((~bad).sum()), fine[~bad], fly[~bad]
    s = np.linspace(0, 1, m); rad = g("thick", .0044) * fine[:, None] * (1 - smooth(g("taper", .55), 1, s)[None] * .85) * np.where(fly, .6, 1)[:, None]; strands(name, P, rad, q.hairmat)


def _cut(P, k):
    """Every strand shortened to the part k of itself, with the same number of points."""
    n, m, _ = P.shape; x = np.linspace(0, 1, m)[None] * k[:, None] * (m - 1); i = np.minimum(x.astype(int), m - 2); f = (x - i)[..., None]; r = np.arange(n)[:, None]; return P[r, i] * (1 - f) + P[r, i + 1] * f


def tail(q, t, name):
    """Hair that is gathered at a place of the head: a bun, a ponytail, a braid."""
    from wear import ballat, line, plain, ring, tube
    at = np.array(t["at"]) * [1, 1, q.top] + [0, q.cy, 0]; loc, n, _, _ = q.headtree.find_nearest(Vector(q.fromhead(at[None])[0])); A = np.array(loc); n = np.array(n); k, w = t.get("kind", "pony"), t.get("wide", .2); mat = q.hairmat
    if k == "bun":
        c = A + n * w * .75; a = unit(np.cross(n, [.1, .2, .97])); b = np.cross(n, a); u = np.linspace(0, 1, 60); th = u * 6.283 * 1.45
        for j, (r, o, wd) in enumerate(((.62, -.10, .52), (.42, .32, .44))): bundle(q, f"{name}{j}", c + (a * np.cos(th + j * 2.3)[:, None] + b * np.sin(th + j * 2.3)[:, None]) * (r * w) + n * (o * w + .10 * w * np.sin(th * 1.5))[:, None], np.full(60, wd * w), 4200, mat, turns=1.6 if j else -1.3, taper=.1, seed=j + 3)
        ballat(name + "core", c, (w * .55,) * 3, matt(name + "core", q.p["hair"].get("colour", "#120C0A"))); return
    L = t.get("long", 2.4)
    if "way" in t: way = np.concatenate([[A, A + n * .16], np.array(t["way"], float)])
    else: dn = np.array([0, 0, -1.0]); u = np.linspace(0, 1, 12)[:, None]; way = A + n * (t.get("out", .45) * np.sin(np.minimum(1, u * 1.6) * 1.57)) + dn * (L * u ** 1.35) + UP * (t.get("rise", .12) * np.sin(np.minimum(1, u * 3) * 3.14)) + np.array([1.0, 0, 0]) * (t.get("lean", 0) * u ** 1.5)
    way = line(way, 90, 10)
    for i in range(len(way)):
        h, m, _, d = q.solid.find_nearest(Vector(way[i])); m = np.array(m); sg = (way[i] - np.array(h)) @ m; lim = w * .75
        if i > 4 and (d < lim or sg < 0) and d < 1: way[i] = np.array(h) + m * lim
    way = line(way, 90, 8); u = np.linspace(0, 1, 90); tie = matt(name + "tie", t.get("tie", "#1A1A1F"))
    if k == "pony": bundle(q, name, way, w * (.42 + .62 * smooth(0, .25, u) - .45 * smooth(.6, 1, u)), 9000, mat, turns=.35, taper=.5, spread=.10); tube(name + "tie", ring(_circle(way, 3, w * .50), 30, 1), w * .16, tie, closed=True); return
    T = unit(np.gradient(way, axis=0)); face_ = unit(way - way.mean(0) * 0 - np.array([0, .6, 0]) * [1, 1, 0] - UP * way[:, 2:3]); a = unit(np.cross(T, face_)); b = np.cross(a, T); turns = L / (w * 2.1); wd = w * (1 - .45 * u); e = 82
    for j in range(3): ph = u * turns * 6.283 + j * 2.094; bundle(q, f"{name}{j}", (way + a * (np.sin(ph) * wd * .52)[:, None] + b * (np.sin(2 * ph) * wd * .30)[:, None])[:e], (wd * .50)[:e], 2600, mat, turns=.6, taper=.05, seed=j)
    end = way[e - 1]; tube(name + "tie", ring(_circle(way, e - 1, w * .30), 30, 1), w * .13, tie, closed=True); bundle(q, name + "tuft", line([end, end - UP * w * .8, end - UP * w * 1.9], 14), w * np.linspace(.26, .30, 14), 1500, mat, taper=.8, spread=.12)


def _circle(way, i, r): T = unit(way[i + 1] - way[i - 1]); a = unit(np.cross(T, [.1, .97, .2])); b = np.cross(T, a); th = np.linspace(0, 6.283, 30, endpoint=False)[:, None]; return way[i] + (a * np.cos(th) + b * np.sin(th)) * r


def bundle(q, name, path, width, n, mat, turns=0, flat=1, taper=.4, thick=.005, spread=0, seed=1):
    """A bound bundle of hair along a path (points x 3): ponytail, strand of a braid, coil of a bun. width: one number per path point."""
    r = np.random.RandomState(seed); m = len(path); T = unit(np.gradient(path, axis=0)); a = unit(np.cross(T, np.array([.2, .95, .1]))); b = np.cross(T, a); u, th = np.sqrt(r.rand(n)), r.rand(n) * 6.283; t = np.linspace(0, 1, m)
    th = th[:, None] + t * turns * 6.283; w = np.asarray(width)[None] * (u[:, None] + spread * t * r.randn(n, 1)); P = path[None] + a[None] * (w * np.cos(th))[..., None] + b[None] * (w * np.sin(th) * flat)[..., None]; P += np.cumsum(r.randn(n, m, 3), 1) * .0012
    return strands(name, P, np.tile(thick * (1 - smooth(1 - taper, 1, t) * .8), (n, 1)), mat)
