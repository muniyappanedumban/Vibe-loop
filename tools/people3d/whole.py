"""One of our people from head to toe, light enough to move on a phone. Run by Blender without a window:
  blender -b --factory-startup -P whole.py -- people/meera.json OUT      (writes OUT/meera.npz and OUT/meera-skin.png; pack.py bodies makes the file for the app; with --body it does that itself and checks it, for export.py)
The face, hair and clothes come from the same recipe as the pictures; whole.json adds sleeves, trousers and shoes. Everybody is fully dressed. The skeleton and its weights are
MakeHuman's (CC0). Axes in the file: x to the person's left, y up, z to the front, one unit is 10 cm, the ground is y = 0."""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import human as H, look, hair, wear, build
from human import smooth
from look import mesh

HERE = os.path.dirname(os.path.abspath(__file__)); BODY = .84; N = 13380      # the body a little smaller against the head, as in the pictures
RIG = json.load(open(os.path.join(H.DATA, "mpfb/data/rigs/standard/rig.game_engine.json"))); WEI = json.load(open(os.path.join(H.DATA, "mpfb/data/rigs/standard/weights.game_engine.json")))["weights"]
FINGERS = [f"{f}_0{k}" for f in ("thumb", "index", "middle", "ring", "pinky") for k in (1, 2, 3)]
BONES = ["pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "head"] + [b + "_" + q for q in "lr" for b in ["clavicle", "upperarm", "lowerarm", "hand", *FINGERS]] + [b + "_" + q for q in "lr" for b in ("thigh", "calf", "foot", "ball")]
# what the face can do: the mouth for sounds, the lids, the brows, and two feelings
SHAPES = {"open": {"jawOpen": .52, "mouthLowerDown": .15}, "round": {"mouthFunnel": .55, "mouthPucker": .50, "jawOpen": .10}, "wide": {"mouthStretch": .45, "mouthSmile": .25, "jawOpen": .12, "mouthUpperUp": .18, "mouthLowerDown": .25}, "press": {"mouthPress": .7, "mouthRollLower": .35, "mouthRollUpper": .35},
          "teeth": {"mouthRollLower": .55, "mouthUpperUp": .40, "jawOpen": .05}, "smile": {"lift": .5, "mouthSmile": .35, "cheekSquint": .25}, "sad": {"lift": -.45, "mouthFrown": .55, "browInnerUp": .75}, "browsUp": {"browInnerUp": .9, "browOuterUp": .9}, "browsDown": {"browDown": 1}, "blinkL": {"eyeBlinkLeft": 1}, "blinkR": {"eyeBlinkRight": 1}, "eyesWide": {"eyeWide": .6}}


class Whole(H.Human):
    def shape(s, *a, **k):
        v = super().shape(*a, **k); n = s.joint(s.v0, "neck"); return n + (v - n) * (BODY + (1 - BODY) * s.b.w["head"][:, None])


H.Human = Whole


# ---------- clothes down to the shoes ----------
def prepare(q, w):
    """The pieces of wear.py were made for a bust: here they get a hem, sleeves, and fall freely."""
    J = lambda n: wear.J(q, n); hip = J("l-upper-leg")[2]; q.hem = hip - .30; low = q.hem - 1.0; S, E, W = J("l-shoulder"), J("l-elbow"), J("l-hand"); a, b = np.linalg.norm(E - S), np.linalg.norm(W - E); most = w["sleeve"]
    def sleeve(v):
        p = v * [1, 1, 1]; p[:, 0] = np.abs(p[:, 0]); t = (p - S) @ (E - S) / a; u = (p - E) @ (W - E) / b; k = np.where(t < a, t / a, 1 + np.maximum(u, 0) / b); far = np.minimum(np.linalg.norm(p - S - np.clip(t, 0, a)[:, None] * (E - S) / a, axis=1), np.linalg.norm(p - E - np.clip(u, 0, b)[:, None] * (W - E) / b, axis=1)); return np.where((p[:, 0] < S[0] - .1) | (far > .85), -1.0, (k - most) * b)      # the hips stand below the arm too, and stay covered
    wear.Shell.__init__.__defaults__ = (low, 2); wear.pins.__defaults__ = (-99, .12); tidy = _TIDY
    def cut(s): s.cut(lambda v: q.hem - v[:, 2]); s.cut(sleeve); return tidy(s)
    wear.Shell.tidy = cut


_TIDY = wear.Shell.tidy


def _points(o): v = np.zeros(len(o.data.vertices) * 3, "f"); o.data.vertices.foreach_get("co", v); return v.reshape(-1, 3).astype(float)


def _over(q, t, waist, tuck=False):
    """What hangs over the waist stays outside the trousers; under a skirt the top is tucked in and only the drape stays outside. Every later garment stays outside the one below it."""
    big = [o for o in q.garments if o.name.split(".")[0].rstrip("0123456789") in ("tee", "kurta", "shirt", "hoodie", "drape", "scarf")]
    def push(o, t, away, low):
        v = _points(o)
        for i in np.nonzero(v[:, 2] < low)[0]:
            h, m, _, d = t.find_nearest(Vector(v[i])); k = (Vector(v[i]) - h).dot(m)
            if d < .8 and (k < away if away > 0 else k > away): v[i] += np.array(m) * (away - k)
        o.data.vertices.foreach_set("co", v.ravel()); o.data.update()
    for j, o in enumerate(big):
        push(o, t, -.04 if tuck and not o.name.startswith("drape") else .07, waist)
        for u in big[:j]: push(o, BVHTree.FromPolygons(_points(u).tolist(), [list(x.vertices) for x in u.data.polygons]), .05, 99 if o.name.startswith("drape") else waist)


def legs(q, w):
    J = lambda n: wear.J(q, n); waist, knee, ankle = J("spine-4")[2] + .15, J("l-knee")[2], J("l-ankle")[2]; rnd = np.random.RandomState(6)
    if w["legs"] == "skirt":
        i = q.b.verts("helper-skirt"); at = {x: k for k, x in enumerate(i)}; f = [[at[x] for x in q.b.faces[j]] for j in q.b.group["helper-skirt"][1]]; v, f = wear._fine(q.now[i], f, 1)
        for _ in range(12): v = wear._relax(v, f, .6)
        a = np.arctan2(v[:, 0], -v[:, 1]); k = smooth(waist, knee, v[:, 2]); d = np.stack([np.sin(a), -np.cos(a), 0 * a], 1)
        front = np.exp(-(a / .5) ** 2); v = v + d * (.05 + k * (.028 * np.sin(a * 17 + v[:, 2]) + .045 * front * np.sin(a * 34)))[:, None]; keep = [x for x in f if v[x][:, 2].max() < waist + .3 and v[x][:, 2].min() > ankle - .35]
        lo = v[np.unique(sum(keep, []))][:, 2].min(); z = v[:, 2]; v[:, 2] = z - (1 - smooth(ankle, knee, z)) * (lo - q.now[:N][:, 2].min() - .12); _over(q, BVHTree.FromPolygons(v.tolist(), keep), waist, tuck=True); o = mesh("legs", v, keep, None); q.legs = [("legs", o, {"c": w["legColour"], "k": "silk", "p": "hem", "c2": w.get("border", w["legColour"]), "at": float(v[np.unique(sum(keep, []))][:, 2].min() + .42)})]; return
    wide = w.get("wide", 0); S = wear.Shell; init = S.__init__.__defaults__; S.__init__.__defaults__ = (-99, 1)
    ease = lambda v: .02 + .06 * (1 - smooth(q.hem - .1, q.hem + .5, v[:, 2])) + .24 * wide * (1 - smooth(ankle, q.hem, v[:, 2])) + (.13 if w["legs"] == "jeans" else .08) * (1 - smooth(ankle, knee - .6, v[:, 2]))
    s = S(q, ease); S.__init__.__defaults__ = init; s.f = [x for x in s.f if np.abs(s.v[x][:, 0]).max() < (2.1 if s.v[x][:, 2].min() > knee + .8 else 4) and s.v[x][:, 2].max() < waist + .5]; s.cut(lambda v: v[:, 2] - waist); s.cut(lambda v: ankle + .05 - v[:, 2]); _TIDY(s)
    n = wear.normals(s.v, s.f); z = s.v[:, 2]; x = s.v[:, 0]; fold = .020 * (np.sin(z * 9 + x * 5) + .6 * np.sin(z * 17 - x * 4 + 1)) * (np.exp(-((z - knee) / .45) ** 2) * .6 + np.exp(-((z - ankle - .3) / .35) ** 2)); s.v = s.v + n * fold[:, None]; t = BVHTree.FromPolygons(s.v.tolist(), s.f)
    _over(q, t, waist)
    q.legs = [("legs", mesh("legs", s.v, s.f, None), {"c": w["legColour"], "k": "denim" if w["legs"] == "jeans" else "cotton"})]


def blob(name, P, radius, voxel, ease=4):
    """One closed skin round a cloud of points: hair and shoes."""
    m = bpy.data.meshes.new(name); m.vertices.add(len(P)); m.vertices.foreach_set("co", np.asarray(P, "f").ravel()); o = bpy.data.objects.new(name, m); bpy.context.scene.collection.objects.link(o)
    t = bpy.data.node_groups.new(name, "GeometryNodeTree"); t.interface.new_socket("G", in_out="INPUT", socket_type="NodeSocketGeometry"); t.interface.new_socket("G", in_out="OUTPUT", socket_type="NodeSocketGeometry"); n = t.nodes; i, u = n.new("NodeGroupInput"), n.new("NodeGroupOutput")
    a, b, c = n.new("GeometryNodeMeshToPoints"), n.new("GeometryNodePointsToVolume"), n.new("GeometryNodeVolumeToMesh"); a.inputs["Radius"].default_value = radius; b.resolution_mode = "VOXEL_SIZE"; b.inputs["Voxel Size"].default_value = voxel; b.inputs["Radius"].default_value = radius; c.inputs["Threshold"].default_value = .1
    for x, y in ((i.outputs[0], a.inputs[0]), (a.outputs[0], b.inputs[0]), (b.outputs[0], c.inputs[0]), (c.outputs[0], u.inputs[0])): t.links.new(x, y)
    g = o.modifiers.new("g", "NODES"); g.node_group = t; v, f = taken(o); bpy.data.objects.remove(o); f = [list(x) for x in f]; ok = np.isfinite(v).all(1); v[~ok] = 0
    for _ in range(ease): v = wear._relax(v, f, .5)
    return v, f


def taken(o, tris=None):
    """An object's points and triangles as they are now, at most `tris` of them."""
    d = None
    if tris:
        e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); e.calc_loop_triangles(); n = len(e.loop_triangles); r = tris / max(n, 1)
        if r < 1: d = o.modifiers.new("d", "DECIMATE"); d.ratio = r; d.use_collapse_triangulate = True
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); e.calc_loop_triangles(); v = np.zeros(len(e.vertices) * 3, "f"); e.vertices.foreach_get("co", v); f = np.zeros(len(e.loop_triangles) * 3, int); e.loop_triangles.foreach_get("vertices", f); v = v.reshape(-1, 3) @ np.array(o.matrix_world.to_3x3()).T + np.array(o.matrix_world.translation)
    if d: o.modifiers.remove(d)
    return v.astype(float), f.reshape(-1, 3)


def shoes(q, w):
    b = q.b; v = q.now[:N]; ank = wear.J(q, "l-ankle")[2]; gr = v[:, 2].min(); q.ground = gr - .17; q.shoes = []
    for sg in (1, -1):
        f = [b.faces[i] for i in b.group["body"][1]]; f = [x for x in f if v[x][:, 2].max() < ank + .22 and v[x][0, 0] * sg > 0]; at = sorted({i for x in f for i in x}); ix = {x: k for k, x in enumerate(at)}; p, _ = wear._fine(v[at], [[ix[i] for i in x] for x in f], 1)
        toe = p[:, 1] < p[:, 1].min() + .75; p = p.copy(); c = p[toe].mean(0); p[toe, 0] = c[0] + (p[toe, 0] - c[0]) * .93; flat = p[p[:, 2] < gr + .28].copy()
        P = np.concatenate([p, *[np.c_[flat[:, :2], np.full(len(flat), gr - k)] for k in (0, .05, .10)]]); s, g = blob("shoe", P, .12, .06, 5); s[:, 2] = np.maximum(s[:, 2], q.ground); o = mesh("shoe", s, g, None); q.shoes.append(("shoe", o, {"c": w["shoes"], "k": "leather", "p": "sole", "c2": w["sole"], "at": float(gr - .02)}))


# ---------- hair as one body with a grain ----------
def solidhair(q):
    P, D, A = [], [], []
    for o in bpy.context.scene.objects:
        if o.type != "CURVES" or not o.name.startswith(("hair", "tail")): continue
        p = np.zeros(len(o.data.points) * 3, "f"); o.data.attributes["position"].data.foreach_get("vector", p); m = o.data.curves[0].points_length; p = p.reshape(-1, m, 3).astype(float); k = min(len(p), 16000 if o.name.startswith("hair") else 1500); p = p[np.random.RandomState(1).choice(len(p), k, replace=False)]; P.append(p.reshape(-1, 3)); D.append(wear.unit(np.gradient(p, axis=1)).reshape(-1, 3)); A.append(np.tile(np.linspace(0, 1, m), k))
    if not P: return None
    P, D, A = map(np.concatenate, (P, D, A)); step = np.linalg.norm(np.diff(P, axis=0), axis=1); curly = q.p["hair"].get("curl", 0) > .045
    v, f = blob("hairbody", P, .034 if not curly else .042, .036, 2); return P, D, A, mesh("hairbody", v, f, None), 7000 if curly or len(v) > 60000 else 5600


def nearest(P, X, k=1):
    t = KDTree(len(P)); [t.insert(p, i) for i, p in enumerate(P)]; t.balance(); return np.array([[a[1] for a in t.find_n(x, k)] for x in X])


# ---------- the skin's picture ----------
def srgb(c): c = np.clip(c, 0, 1); return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)


def around(q, v, tri):
    """Where each corner of the triangles lies on the head's picture: a cylinder round the head, the face gets more room than the back."""
    a = np.arctan2(v[:, 0], -(v[:, 1] - q.cy0)) / math.pi; A = a[tri]; cross = np.ptp(A, axis=1) > 1; A = np.where(cross[:, None], np.sign(A.sum(1, keepdims=True)) * np.where(np.sign(A) == np.sign(A.sum(1, keepdims=True)), np.abs(A), 1), A); z = (v[:, 2][tri] + 1.9) / (q.top + .1 + 1.9)
    return np.stack([.5 + .5 * np.sign(A) * np.abs(A) * (1.6 - .6 * np.abs(A)), np.clip(z, 0, 1)], 2)


def painted(q, tri, uv, old, size=512):
    """Skin, lips, brows, stubble and beard of the head as one picture, from the same numbers as the big pictures."""
    p, F = q.p, q.flat[:N]; k = p["skin"]; at = lambda n: _attr(q, n); vals = np.stack([at(n) for n in ("flush", "shade", "scalp", "beard")], 1); vals = np.c_[vals, F]; o = np.zeros((size, size, 7)); on = np.zeros((size, size), bool); U = uv * size; deep = np.full((size, size), -9.0); vals = np.c_[vals, np.hypot(F[:, 0], F[:, 1] - q.cy0)]; o = np.zeros((size, size, 10))
    for t, u, ol in zip(tri, U, old):
        x0, y0 = np.maximum(np.floor(u.min(0)).astype(int) - 1, 0); x1, y1 = np.minimum(np.ceil(u.max(0)).astype(int) + 2, size)
        if x1 <= x0 or y1 <= y0: continue
        X, Y = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5); d = (u[1, 1] - u[2, 1]) * (u[0, 0] - u[2, 0]) + (u[2, 0] - u[1, 0]) * (u[0, 1] - u[2, 1])
        if abs(d) < 1e-9: continue
        a = ((u[1, 1] - u[2, 1]) * (X - u[2, 0]) + (u[2, 0] - u[1, 0]) * (Y - u[2, 1])) / d; b = ((u[2, 1] - u[0, 1]) * (X - u[2, 0]) + (u[0, 0] - u[2, 0]) * (Y - u[2, 1])) / d; c = 1 - a - b; e = 1.5 / math.sqrt(abs(d)) if abs(d) > 0 else 0; m = (a > -e) & (b > -e) & (c > -e); sure = (a >= 0) & (b >= 0) & (c >= 0); D = a * vals[t[0], 7] + b * vals[t[1], 7] + c * vals[t[2], 7]; dp = deep[y0:y1, x0:x1]; w = m & (sure | ~on[y0:y1, x0:x1]) & (D > dp); dp[w & sure] = D[w & sure]
        o[y0:y1, x0:x1][w] = np.concatenate([a[..., None] * vals[t[0]] + b[..., None] * vals[t[1]] + c[..., None] * vals[t[2]], a[..., None] * ol[0] + b[..., None] * ol[1] + c[..., None] * ol[2]], 2)[w]; on[y0:y1, x0:x1] |= sure
    im = bpy.data.images.load(os.path.join(H.DATA, "mpfb/data/textures/mpfb_lips.jpg")); w, h = im.size; px = np.zeros(w * h * 4, "f"); im.pixels.foreach_get(px); px = px.reshape(h, w, 4)[..., 0]; X, Y = o[..., 8], o[..., 9]; lips = px[np.clip((Y * h).astype(int), 0, h - 1), np.clip((X * w).astype(int), 0, w - 1)]
    c = np.array(look.rgb(k["tone"])); mix = lambda a, b, t: a + (np.asarray(b) - a) * np.clip(t, 0, 1)[..., None]; r = np.random.RandomState(4); cloud = sum(_noise(size, n, r) * s for n, s in ((9, .5), (27, .3), (80, .2))); flush, shade, scalp, beard = (o[..., i] for i in range(4)); hc = np.array(look.rgb(p["hair"].get("colour", "#120C0A")))
    col = np.broadcast_to(c, (size, size, 3)); col = mix(col, c * [.86, .78, .72], cloud * .22); col = mix(col, c * [1.02, .62, .56], flush * k.get("flush", .5)); col = mix(col, c * [.74, .60, .56], shade * .35)
    if p["hair"].get("kind") != "none": col = mix(col, hc, scalp * .92)
    if k.get("stubble"): col = mix(col, c * .30, beard * k["stubble"])
    col = mix(col, look.rgb(k.get("lipTone", "#A8534D")), lips * k.get("lips", .75)); ink = np.zeros((size, size)); tone = np.array(look.rgb(p.get("brows", {}).get("colour", "#120C0A")))
    tree = BVHTree.FromPolygons(q.flat.tolist(), tri.tolist()); T, UU = q.flat[tri], U
    def place(x):
        out = np.full((len(x), 2), np.nan)
        for i, y in enumerate(x):
            _, _, j, d = tree.find_nearest(Vector(y), .3)
            if j is None: continue
            a, b2, c2 = T[j]; v0, v1, v2 = b2 - a, c2 - a, y - a; d00, d01, d11, d20, d21 = v0 @ v0, v0 @ v1, v1 @ v1, v2 @ v0, v2 @ v1; de = d00 * d11 - d01 * d01 + 1e-12; s = (d11 * d20 - d01 * d21) / de; t = (d00 * d21 - d01 * d20) / de; out[i] = UU[j][0] * (1 - s - t) + UU[j][1] * s + UU[j][2] * t
        return out
    def draw(A, B, wide, dark):
        n = 14; ok = np.isfinite(A).all(1) & np.isfinite(B).all(1) & (np.linalg.norm(A - B, axis=1) < size * .12); A, B = A[ok], B[ok]
        for s in np.linspace(0, 1, n):
            q_ = A + (B - A) * s; i = np.floor(q_ - .5).astype(int); f = q_ - .5 - i
            for dx in (0, 1):
                for dy in (0, 1): w_ = np.abs(1 - dx - f[:, 0]) * np.abs(1 - dy - f[:, 1]) * dark * wide; np.add.at(ink, (np.clip(i[:, 1] + dy, 0, size - 1), np.clip(i[:, 0] + dx, 0, size - 1)), w_ * (1 - .5 * s) / n)
    q.cur = q.flat; q.fh = hair._facehair(q); s = q.fh[0]; b = s[1]; x = np.einsum("nij,ni->nj", q.flat[q.tris[b.tri]], b.ba).reshape(-1, s[2], 3); P = [place(x[:, j]) for j in range(s[2])]
    for j in range(s[2] - 1): draw(P[j], P[j + 1], size / 512, .85)
    brow = 1 - np.exp(-ink * 1.25); col = mix(col, tone, brow); w = p.get("beard")
    if w and hasattr(q, "stub"):
        ink[:] = 0; bi, d, L = q.stub; k_ = np.random.RandomState(2).permutation(len(L))[:26000]; x = np.einsum("nij,ni->nj", q.flat[q.tris[bi.tri]], bi.ba)[k_]; draw(place(x), place(x + d[k_] * L[k_, None]), size / 512, .55 * min(1, w.get("long", .06) / .03)); col = mix(col, look.rgb(w.get("colour", p["hair"].get("colour", "#120C0A"))), (1 - np.exp(-ink * 1.1)) * .93)
    return srgb(col), np.concatenate([on[..., None]] * 3, 2)


def _attr(q, n): a = np.zeros(N, "f"); q.bodyo.data.attributes[n].data.foreach_get("value", a); return a


def _noise(size, n, r):
    g = r.rand(n + 2, n + 2); x = np.linspace(0, n, size); i = x.astype(int); f = x - i; f = f * f * (3 - 2 * f); a = g[i][:, i] * (1 - f) + g[i][:, i + 1] * f; b = g[i + 1][:, i] * (1 - f) + g[i + 1][:, i + 1] * f; return a * (1 - f[:, None]) + b * f[:, None]


# ---------- together ----------
def seen(P, n, tree, rays=36, far=4.0):
    """How much of the open air each point sees, 0..1: soft shadow in folds and under the chin; 0 = nobody can ever see it."""
    r = np.random.RandomState(7); d = r.randn(rays, 3); d /= np.linalg.norm(d, axis=1)[:, None]; out = np.zeros(len(P))
    for i in range(len(P)):
        s = np.where(d @ n[i] < 0, -1, 1)[:, None] * d; k = s @ n[i]; x = Vector(P[i] + n[i] * .015); free = np.array([tree.ray_cast(x, Vector(y), far)[0] is None for y in s]); out[i] = (free * k).sum() / k.sum()
    return out


def main():
    a = sys.argv[sys.argv.index("--") + 1:]; p = json.load(open(a[0])); out = a[1]; w = json.load(open(os.path.join(HERE, "whole.json")))[p["id"]]; p["turn"], p["arms"], p["shoulders"] = [0, 0, 0], 0, 1.0
    base = H.Base(); np.random.seed(p.get("seed", 1)); look.scene(64, 64, 1); q = build.Person(p, base); body = look.body(q); q.bodyo = body; prepare(q, w); wear.dress(q, body); hair.grow(q, body); legs(q, w); shoes(q, w); b = base
    look.face(q, body, {}); q.cur = q.now; hair.lashes(q); W = np.zeros((b.n, len(BONES)))
    for k, name in enumerate(BONES):
        for i, x in WEI[name]: W[int(i), k] += x
    for i, x in WEI.get("Root", []): W[int(i), 0] += x
    W /= np.maximum(W.sum(1, keepdims=True), 1e-9); btree = BVHTree.FromPolygons(q.now[:N].tolist(), q.tris.tolist())
    def weights(v, f, ease=8, src=None):
        t, tri, ww, X = (btree, q.tris, W, q.now) if src is None else src; o = np.zeros((len(v), len(BONES)))
        for i, x in enumerate(v):
            h, _, j, _ = t.find_nearest(Vector(x)); A, B, C = X[tri[j]]; h = np.array(h); m = np.stack([B - A, C - A], 1); s, u = np.linalg.lstsq(m, h - A, rcond=None)[0]; o[i] = np.array([1 - s - u, s, u]) @ ww[tri[j]]
        e = np.unique(np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1), axis=0); dg = np.maximum(np.bincount(e.ravel(), minlength=len(v)), 1)[:, None]
        for _ in range(ease): s = np.zeros_like(o); np.add.at(s, e[:, 0], o[e[:, 1]]); np.add.at(s, e[:, 1], o[e[:, 0]]); o = o * .5 + s / dg * .5
        return o
    head = np.zeros(len(BONES)); head[BONES.index("head")] = 1; parts = []      # {name, v, f, w, mat, ex}
    def part(name, v, f, ww, mat, ex=None, **k): parts.append(dict(name=name, v=v, f=f, w=ww, mat=mat, ex=np.zeros((len(v), 4)) if ex is None else ex, **k))
    cols = {f"{x['piece']}{i}": x for i, x in enumerate(p["wear"])}
    for o in list(bpy.context.scene.objects):
        n = o.name.split(".")[0]
        if o.type != "MESH" or n in ("body", "hairbody", "legs", "shoe") or n.startswith(("eye", "cornea", "socket", "lash", "helper", "collider")) or "lens" in n: continue
        key = next((k for k in cols if n.startswith(k)), None); rest = n[len(key):] if key else ""; x = cols.get(key, {}); kind = x.get("piece", "")
        for m in list(o.modifiers):
            if m.type in ("SOLIDIFY", "COLLISION"): o.modifiers.remove(m)
        big = kind in ("tee", "kurta", "shirt", "hoodie", "drape", "scarf", "turban", "cap") and not rest or rest in ("hood", "bag", "cowl"); most = {"scarf": 3600, "turban": 3000, "drape": 2600, "cap": 900, "": 300}.get(kind if not rest else "", 2600) if big and not rest else {"hood": 1300, "bag": 500, "cowl": 2200, "collar": 700, "band": 520, "placket": 200, "peak": 400, "rim": 380, "arm": 110, "bridge": 60, "seam": 40, "b": 28, "button": 28, "cord": 90, "tip": 30, "cup": 260, "pad": 260, "ring": 120, "core": 90, "tie": 120}.get(rest, 160)
        if kind == "headphones" and rest == "band": most = 420
        if max(o.dimensions) < .13: most = min(most, 36)
        v, f = taken(o, most)
        if not len(f): continue
        mt = o.data.materials[0] if o.data.materials else None; pr = mt.node_tree.nodes.get("Principled BSDF") if mt else None; flat = (lambda c: "#" + "".join(f"{int(round(float(x_) * 255)):02X}" for x_ in srgb(np.array(c[:3]))))
        if big or rest in ("band", "collar", "placket", "trim") and kind != "headphones":
            c = x.get("colour", "#888888"); pat = x.get("pattern"); mat = {"c": c, "k": x.get("kind", "cotton")}
            if rest == "band" and x.get("bandColour"): mat["c"] = x["bandColour"]
            elif rest in ("collar", "placket") and kind == "kurta": mat["c"] = x.get("trim", c)
            elif pat: mat |= {"p": pat, "c2": x.get("second", "#FFFFFF"), "s": x.get("size", .5), "w": x.get("wide", .35) if pat == "stripes" else x.get("petal", .42)}
            if x.get("border"): mat |= {"p": "border", "c2": x["border"], "w": x.get("borderWide", .10)}
        elif rest == "peak": mat = {"c": x.get("peak", x.get("colour")), "k": "cotton"}
        else: mat = {"c": flat(pr.inputs["Base Color"].default_value) if pr and not pr.inputs["Base Color"].is_linked else "#222222", "k": "metal" if pr and pr.inputs["Metallic"].default_value > .5 else "shine" if pr and pr.inputs["Roughness"].default_value < .45 else "cotton"}
        ex = np.zeros((len(v), 4))
        if x.get("border") and "edge" in o.data.attributes: e = np.zeros(len(o.data.vertices), "f"); o.data.attributes["edge"].data.foreach_get("value", e); pv = np.zeros(len(e) * 3, "f"); o.data.vertices.foreach_get("co", pv); ex[:, 3] = e[nearest(pv.reshape(-1, 3), v)[:, 0]]
        onhead = kind in ("glasses", "earrings", "nosepin", "dot", "hearing", "turban", "cap") or kind == "headphones" and x.get("at", "ears") == "ears" or n.startswith("tail")
        if kind == "shirt" and big: ex[:, 2] = 0
        part(n, v, f, np.tile(head, (len(v), 1)) if onhead else weights(v, f, 14 if big else 3), mat)
        parts[-1]["ex"] = ex
    for n, o, mat in q.legs:
        v, f = taken(o, 2400 if w["legs"] == "skirt" else 2000)
        if w["legs"] == "skirt": i = b.verts("helper-skirt"); at = {y: k for k, y in enumerate(i)}; t = np.array([[at[z] for z in y] for j in b.group["helper-skirt"][1] for y in ([b.faces[j][:3], [b.faces[j][0], *b.faces[j][2:]]] if len(b.faces[j]) == 4 else [b.faces[j]])]); src = (BVHTree.FromPolygons(q.now[i].tolist(), t.tolist()), t, W[i], q.now[i]); ww = weights(v, f, 10, src)
        else: ww = weights(v, f, 6)
        part(n, v, f, ww, mat)
    for n, o, mat in q.shoes: v, f = taken(o, 560); part(n, v, f, weights(v, f, 3), mat)
    hb = solidhair(q)
    if hb:
        P, D, A, o, most = hb; v, f = taken(o, most); k = nearest(P[::3], v)[:, 0]; d = D[::3][k]; al = A[::3][k]; z = v[:, 2]; low = smooth(-1.0, -2.3, z)[:, None] * .8; ww = np.tile(head, (len(v), 1)) * (1 - low); ww[:, BONES.index("spine_03")] = low[:, 0]; st = p["hair"]
        part("hair", v, f, ww, {"c": st.get("colour", "#120C0A"), "k": "hair", **({"c2": st["ends"], "at": st.get("endsAt", .6)} if st.get("ends") else {})}, np.c_[d, al])
    # the skin: the head point by point (it moves), arms and hands lighter
    ft, fu = [], []
    for i in b.group["body"][1]:
        x, u = b.faces[i], b.uvs[i]
        for t in ((0, 1, 2), (0, 2, 3))[:len(x) - 2]: ft.append([x[j] for j in t]); fu.append([u[j] for j in t])
    ft, fu = np.array(ft), np.array(fu); neck = wear.J(q, "neck")[2]; hands = np.isin(np.arange(N), np.nonzero(W[:N, [i for i, x in enumerate(BONES) if x[:-2] in ("upperarm", "lowerarm", "hand", *FINGERS)]].sum(1) > .5)[0]); isarm = hands[ft].all(1); ishead = (q.now[ft][:, :, 2].min(1) > neck - 1.6) & ~hands[ft].any(1)
    for sg in (1, -1):
        s = isarm & (q.now[ft[:, 0], 0] * sg > 0); use = np.unique(ft[s]); at = np.zeros(N, int); at[use] = range(len(use)); o = mesh("arm", q.now[use], at[ft[s]], None); g = o.vertex_groups.new(name="far"); hv = W[use][:, [i for i, x in enumerate(BONES) if x[:-2] in ("hand", *FINGERS)]].sum(1)
        v, f = taken(o, 1700); part("arm", v, f, weights(v, f, 0), {"c": p["skin"]["tone"], "k": "skin"}, skin=1)
    hf, hu = ft[ishead], fu[ishead]; use = np.unique(hf); at = np.zeros(N, int); at[use] = range(len(use)); part("head", q.now[use], at[hf], W[use], {"c": p["skin"]["tone"], "k": "face"}, ids=use, uvf=hu)
    for i, t in q.mouthparts: v = q.cur[i] + (np.array([0, -.03, -p.get("teethDown", .06)]) if t.name == "helper-upper-teeth" else 0); at = {y: k for k, y in enumerate(i)}; g = "helper-upper-teeth" if "teeth" in t.name else "helper-tongue"; f = np.array([[at[z] for z in y] for j in b.group[g][1] for y in ([b.faces[j][:3], [b.faces[j][0], *b.faces[j][2:]]] if len(b.faces[j]) == 4 else [b.faces[j]])]); part("teeth" if "teeth" in t.name else "tongue", v, f, np.tile(head, (len(v), 1)), {"c": "#E9E0D2" if "teeth" in t.name else "#8A3A3C", "k": "teeth"}, ids=np.array(i))
    ln, rows = 48, [0, 2, 3, 4]; pick = [r * ln + c for r in rows for c in np.linspace(0, ln - 1, 14).astype(int)]; lf = np.array([t for r in range(len(rows) - 1) for c in range(13) for i in [r * 14 + c] for t in ((i, i + 1, i + 15), (i, i + 15, i + 14))])
    lashv = lambda: np.concatenate([(lambda o: (lambda z: (o.data.vertices.foreach_get("co", z), z.reshape(-1, 3)[pick])[1])(np.zeros(len(o.data.vertices) * 3, "f")))(bpy.data.objects[f"lash{s}2"]) for s in "lr"]).astype(float); l0 = lashv(); part("lash", l0, np.concatenate([lf, lf + len(pick)]), np.tile(head, (2 * len(pick), 1)), {"c": p.get("lashes", {}).get("colour", "#0B0706"), "k": "lash"}, lash=1)
    # what can be seen, and how much light reaches it
    V = np.concatenate([x["v"] for x in parts if x["name"] not in ("lash",)]); off = np.cumsum([0] + [len(x["v"]) for x in parts if x["name"] != "lash"]); tree = BVHTree.FromPolygons(V.tolist(), np.concatenate([x["f"] + o for x, o in zip([y for y in parts if y["name"] != "lash"], off)]).tolist())
    for x in parts:
        v, f = x["v"], x["f"]; n = np.zeros_like(v); m = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]); [np.add.at(n, f[:, i], m) for i in range(3)]; n = wear.unit(n); x["ao"] = np.ones(len(v)) if x["name"] == "lash" else np.nan_to_num(np.maximum(seen(v, n, tree), seen(v, -n, tree) if x["name"] not in ("arm", "head", "hair", "shoe") else 0))
        if x["name"] in ("teeth", "tongue", "lash"): x["ao"] = np.maximum(x["ao"], .55); continue
        hid = x["ao"] < (.04 if x["name"] == "head" else .012)
        if x["name"] == "head": hid &= ~((q.flat[x["ids"]][:, 2] < .1) & (np.abs(q.flat[x["ids"]][:, 0]) < .5) & (q.flat[x["ids"]][:, 1] < q.nose[1] + 1.0) & (q.flat[x["ids"]][:, 2] > -1.0))      # the mouth's own inside opens
        for _ in range(2 if x["name"] in ("arm", "head") or x["mat"]["k"] not in ("hair",) else 0):      # keep a margin: cloth moves
            k = f[~hid[f].all(1)]; hid[np.unique(k)] = False
        x["f"] = f = f[~hid[f].all(1)]
        if "uvf" in x: x["uvf"] = x["uvf"][~hid[at_f(ft[ishead], x["ids"])].all(1)]
        use = np.unique(f); at = np.zeros(len(v), int); at[use] = range(len(use)); x["f"] = at[f]
        for k in ("v", "w", "ex", "ao", "ids"):
            if k in x: x[k] = x[k][use]
    parts = [x for x in parts if len(x["f"])]
    # the head's picture and the points doubled along the seams of its map
    hd = next(x for x in parts if x["name"] == "head"); vt = np.array(b.vt); ref = hd["ids"][hd["f"]]; uvs = around(q, q.flat[:N], ref); img, _ = painted(q, ref, uvs, vt[hd["uvf"]]); size = img.shape[0]
    im = bpy.data.images.new("skin", size, size, alpha=False); im.pixels.foreach_set(np.dstack([img, np.ones(img.shape[:2])]).astype("f").ravel()); im.filepath_raw = os.path.join(out, p["id"] + "-skin.png"); im.file_format = "PNG"; im.save()
    flatuv = np.round(uvs.reshape(-1, 2), 5); _, code = np.unique(flatuv, axis=0, return_inverse=True); pair = np.stack([hd["f"].ravel(), code.ravel()], 1); u, first, inv = np.unique(pair, axis=0, return_index=True, return_inverse=True); inv = inv.ravel(); order = np.lexsort((u[:, 1], u[:, 0])); prime = np.r_[True, u[order][1:, 0] != u[order][:-1, 0]]; newid = np.zeros(len(u), int); src = u[order]; a1 = np.nonzero(prime)[0]; a2 = np.nonzero(~prime)[0]; perm = np.r_[a1, a2]; pos = np.zeros(len(u), int); pos[perm] = range(len(u)); newid[order] = pos; vi = src[perm][:, 0]; twin = np.r_[np.arange(len(a1)), np.searchsorted(src[a1][:, 0], src[a2][:, 0])]
    hd["uv"] = flatuv[first[order][perm]]; hd["f"] = newid[inv].reshape(-1, 3); hd["twin"] = twin
    for k in ("v", "w", "ex", "ao", "ids"): hd[k] = hd[k][vi]
    # the shapes of the face
    rows = {}; wide = p.get("rest", {}).get("eyeWide", 0)
    for name, e in SHAPES.items():
        if name.startswith("blink"): e = {**e, "eyeWide" + ("Left" if name[-1] == "L" else "Right"): -wide}
        look.face(q, body, e); hair.lashes(q); d = q.cur - q.now; rows[name] = [d[x["ids"]] if "ids" in x else lashv() - l0 if x["name"] == "lash" else np.zeros_like(x["v"]) for x in parts]
    J = lambda s: q.now[list(b.group[s][0])].mean(0); joint = np.array([J(RIG[n]["head"]["cube_name"]) for n in BONES]); tail = np.array([J(RIG[n]["tail"]["cube_name"]) for n in BONES]); eyes = [H.ball(q.now[b.verts(f"helper-{s}-eye")]) for s in "lr"]
    at0 = np.array([0, 0, q.ground]); T = lambda v: (lambda y: np.stack([y[:, 0], y[:, 2], -y[:, 1]], 1))(np.asarray(v) - at0); R = lambda v: np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1)
    for x in parts:
        x["ex"][:, :3] = R(x["ex"][:, :3])
        if "at" in x["mat"] and x["mat"]["k"] != "hair": x["mat"]["at"] -= q.ground
    info = {"id": p["id"], "body": p["body"], "parts": [{"n": x["name"], "from": 0, "v": len(x["v"]), "t": len(x["f"]), **x["mat"]} for x in parts], "eyes": [[*T([c])[0].round(4).tolist(), round(r, 4)] for c, r in eyes], "iris": p["eyes"].get("colour", "#33200F"), "tall": round(float(T(q.flat[:N])[:, 1].max()), 3), "size": size}
    np.savez(os.path.join(out, p["id"] + ".npz"), info=json.dumps(info), p=T(np.concatenate([x["v"] for x in parts])), f=np.concatenate([x["f"] + o for x, o in zip(parts, np.cumsum([0] + [len(x["v"]) for x in parts]))]), w=np.concatenate([x["w"] for x in parts]), ao=np.concatenate([x["ao"] for x in parts]), ex=np.concatenate([x["ex"] for x in parts]), joint=T(joint), tail=T(tail), uv=hd["uv"], twin=hd["twin"], **{"s_" + k: R(np.concatenate(r)) for k, r in rows.items()})
    if "--body" in a:      # a folder of its own: OUT/<id>.bin and OUT/checks.json
        import bodyfile, check, pack
        pack.bodies(out, out); d = bodyfile.read(os.path.join(out, {w_: i for i, w_ in pack.BUSTS.items()}.get(p["id"], p["id"]) + ".bin")); json.dump({"rows": check.body(d, img)}, open(os.path.join(out, "checks.json"), "w"))
    print("MADE", p["id"], {x["name"]: (len(x["v"]), len(x["f"])) for x in parts}, sum(len(x["v"]) for x in parts), sum(len(x["f"]) for x in parts))


def at_f(f, ids): at = np.zeros(N, int); at[ids] = range(len(ids)); return at[f]


if __name__ == "__main__": main()
