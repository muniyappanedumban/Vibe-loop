"""Skin, eyes, light, camera and the maps (surface direction, depth, lamps) of the people."""
import math, os, sys
import bpy, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import human as H


def rgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]; return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c]


def device(C, want):
    """What draws: PEOPLE3D_DEVICE empty = this Mac's graphics part (Metal); cpu = the processor alone; gpu = the first graphics part that is there."""
    if want == "cpu": C.device = "CPU"; C.denoising_use_gpu = False; return
    P = bpy.context.preferences.addons["cycles"].preferences
    for kind in (("METAL",) if want != "gpu" else ("METAL",) if sys.platform == "darwin" else ("OPTIX", "CUDA", "HIP", "ONEAPI")):
        try: P.compute_device_type = kind
        except TypeError: continue                                              # this Blender doesn't know that kind
        P.get_devices(); own = [d for d in P.devices if d.type == kind]
        if own:
            for d in P.devices: d.use = d.type == kind
            C.device = "GPU"; C.denoising_use_gpu = True; return
    raise SystemExit("No graphics part found: set PEOPLE3D_DEVICE=cpu")


def scene(w, h, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene; S.render.engine = "CYCLES"; C = S.cycles
    device(C, os.environ.get("PEOPLE3D_DEVICE", ""))
    C.samples = samples; C.use_adaptive_sampling = True; C.adaptive_threshold = .015; C.use_denoising = True; C.denoiser = "OPENIMAGEDENOISE"
    C.max_bounces = 8; C.transparent_max_bounces = 24; C.glossy_bounces = 4; C.diffuse_bounces = 3; C.transmission_bounces = 6; C.caustics_reflective = C.caustics_refractive = False
    S.render.film_transparent = True; S.render.resolution_x, S.render.resolution_y = w, h; S.render.image_settings.file_format = "PNG"; S.render.image_settings.color_mode = "RGBA"
    S.view_settings.view_transform = "AgX"; S.view_settings.look = "AgX - Medium High Contrast"; S.render.use_persistent_data = True
    W = bpy.data.worlds.new("w"); W.use_nodes = True; S.world = W; W.node_tree.nodes["Background"].inputs[0].default_value = (.55, .62, .8, 1); W.node_tree.nodes["Background"].inputs[1].default_value = .28
    return S


class Mat:
    """A few letters less for a node material."""
    def __init__(s, name):
        s.m = bpy.data.materials.new(name); s.m.use_nodes = True; s.t = s.m.node_tree; s.p = s.t.nodes["Principled BSDF"]
    def n(s, kind, **k):
        q = s.t.nodes.new("ShaderNode" + kind)
        for a, v in k.items(): setattr(q, a, v)
        return q
    def link(s, a, b): s.t.links.new(a, b); return s
    def math(s, op, a, b=0, clamp=False):
        q = s.n("Math", operation=op, use_clamp=clamp)
        for i, x in enumerate((a, b)):
            if hasattr(x, "links"): s.link(x, q.inputs[i])
            else: q.inputs[i].default_value = x
        return q.outputs[0]
    def mix(s, f, a, b, kind="MIX"):
        q = s.n("Mix", data_type="RGBA", blend_type=kind)
        for i, x in ((0, f), (6, a), (7, b)):
            if hasattr(x, "links"): s.link(x, q.inputs[i])
            else: q.inputs[i].default_value = x if i == 0 else (*x[:3], 1)
        return q.outputs[2]
    def set(s, **k):
        for a, v in k.items():
            i = s.p.inputs[a.replace("_", " ")]
            if hasattr(v, "links"): s.link(v, i)
            else: i.default_value = v
        return s
    def bump(s, h, k, d=.02):
        q = s.n("Bump"); q.inputs["Strength"].default_value = k; q.inputs["Distance"].default_value = d; s.link(h, q.inputs["Height"]); s.link(q.outputs[0], s.p.inputs["Normal"]); return s
    def noise(s, scale, detail=3, co=None):
        q = s.n("TexNoise"); q.inputs["Scale"].default_value = scale; q.inputs["Detail"].default_value = detail
        s.link(co or s.n("TexCoord").outputs["Object"], q.inputs["Vector"]); return q.outputs["Fac"]


def mesh(name, v, f, mat=None, uv=None, sub=0, smooth=True):
    m = bpy.data.meshes.new(name); m.from_pydata(np.asarray(v).tolist(), [], [list(x) for x in f]); o = bpy.data.objects.new(name, m); bpy.context.scene.collection.objects.link(o)
    if smooth: m.polygons.foreach_set("use_smooth", [True] * len(m.polygons))
    if mat: m.materials.append(mat)
    if uv is not None: m.uv_layers.new(name="uv").data.foreach_set("uv", np.asarray(uv).ravel())
    if sub: q = o.modifiers.new("s", "SUBSURF"); q.levels = 1; q.render_levels = sub
    return o


def skin(p):
    q = Mat("skin"); k = p["skin"]; c = rgb(k["tone"]); lum = sum(c) / 3
    red = [c[0] * 1.02, c[1] * .62, c[2] * .56]; deep = [c[0] * .74, c[1] * .60, c[2] * .56]
    at = lambda n: q.n("Attribute", attribute_name=n).outputs["Fac"]
    col = q.mix(q.math("MULTIPLY", q.noise(2.2, 2), .22), c, [c[0] * .86, c[1] * .78, c[2] * .72]); col = q.mix(q.math("MULTIPLY", at("flush"), k.get("flush", .5)), col, red); col = q.mix(q.math("MULTIPLY", at("shade"), .35), col, deep); col = q.mix(q.math("MULTIPLY", at("scalp"), .92), col, rgb(p["hair"].get("colour", "#120C0A")) if p["hair"].get("kind") != "none" else c)
    if k.get("stubble"): col = q.mix(q.math("MULTIPLY", at("beard"), k["stubble"]), col, [x * .30 for x in c])
    im = q.n("TexImage"); im.image = bpy.data.images.load(os.path.join(H.DATA, "mpfb/data/textures/mpfb_lips.jpg")); im.image.colorspace_settings.name = "Non-Color"
    lips = q.math("MULTIPLY", im.outputs["Color"], k.get("lips", .75)); lc = rgb(k.get("lipTone", "#A8534D")); col = q.mix(lips, col, lc)
    q.set(Base_Color=col, Subsurface_Weight=.22, Subsurface_Scale=.07, Roughness=q.math("ADD", q.math("SUBTRACT", .50, q.math("MULTIPLY", lips, .18)), q.math("MULTIPLY", q.math("SUBTRACT", q.noise(9, 4), .5), .30)), Coat_Weight=.04, Coat_Roughness=.35, Specular_IOR_Level=.42)
    q.p.inputs["Subsurface Radius"].default_value = (1, .38, .22); q.bump(q.noise(75, 3), .05, .01); return q.m


def uvmask(b, name, n):
    """One value per point of the skin from a mask picture of the base set."""
    im = bpy.data.images.load(os.path.join(H.DATA, f"mpfb/data/textures/mpfb_{name}.jpg")); w, h = im.size; px = np.zeros(w * h * 4, "f"); im.pixels.foreach_get(px); px = px.reshape(h, w, 4)[..., 0]; o = np.zeros(n); bpy.data.images.remove(im)
    for i in b.group["body"][1]:
        for v, t in zip(b.faces[i], b.uvs[i]):
            if v < n: x, y = b.vt[t]; o[v] = max(o[v], px[min(h - 1, int(y * h)), min(w - 1, int(x * w))])
    return o


def body(q):
    b, p = q.b, q.p; v = q.now; g = ("body",); fi = [i for n in g for i in b.group[n][1]]; f = [b.faces[i] for i in fi]; uv = [b.vt[j] for i in fi for j in b.uvs[i]]
    n = 13380; o = mesh("body", v[:n], f, skin(p), uv, 2); o.name = "body"; F = q.flat; E = q.flat[b.verts("helper-l-eye")]; ex = (E[:, 0].max() + E[:, 0].min()) / 2; r = (E[:, 0].max() - E[:, 0].min()) / 2; q.ex, q.r = ex, r
    q.eyey = (E[:, 1].max() + E[:, 1].min()) / 2; X, Y, Z = np.abs(F[:n, 0]), F[:n, 1], F[:n, 2]; ball = lambda c, s: np.exp(-(((X - c[0]) / s[0]) ** 2 + ((Y - c[1]) / s[1]) ** 2 + ((Z - c[2]) / s[2]) ** 2))
    J = lambda s: q.flat[list(b.group["joint-" + s][0])].mean(0); q.mouth = J("mouth"); q.jaw = J("jaw"); nose = F[:n][np.argmin(np.where((X < .1) & (Z < -.08) & (Z > q.mouth[2] + .06), Y, 9))]; q.nose = nose
    ears = uvmask(b, "ears", n) > .5; q.ears = ears; q.earz = F[:n][ears][:, 2].mean(); q.eary = F[:n][ears][:, 1].mean(); q.top = F[:n, 2].max()
    flush = .9 * ball((ex * 1.25, nose[1] + .45, nose[2] + .02), (.26, .6, .20)) + .75 * ball((0, nose[1], nose[2]), (.16, .25, .15)) + .5 * ears + .35 * ball((0, q.mouth[1] - .1, q.mouth[2] - .45), (.2, .4, .15))
    shade = .8 * ball((ex, q.eyey - .1, r * .75), (r * 1.6, .5, r * .7))
    mz = F[int(np.argmax(np.linalg.norm(b.target("mouthSmileLeft")[:n], axis=1)))][2] - .02; q.lipz = mz; t = H.smooth(.26, .64, X) ** 1.7; back = np.clip((Y + .3) / (q.eary - .1), 0, 1); top, low = mz + .02 + t * (q.earz + .02 - mz), mz - .40 + back * (q.earz - .42 - mz + .40)
    beard = (1 - H.smooth(-.07, .05, Z - top)) * H.smooth(-.16, .0, Z - low) * (1 - H.smooth(-.28, -.12, Y - q.eary)) * (b.w["head"][:n] > .3)
    up = (1 - H.smooth(.24, .34, X)) * H.smooth(.055, .085, Z - mz) * (1 - H.smooth(.13, .17, Z - mz)) * (Y < .1); lipz = ((X / .30) ** 2 + ((Z - mz + .01) / .10) ** 2); beard = np.clip(beard * H.smooth(.9, 1.5, lipz) + up * p.get("beard", {}).get("top", 1), 0, 1); beard = up if p.get("beard", {}).get("only") == "top" else beard * (1 - ears); q.beard = beard
    import hair; q.cy = q_cy(q); scalp = H.smooth(-.01, .07, hair.hairline(q, p["hair"], F[:n])) * (1 - ears) * (b.w["head"][:n] > .3) * ((Z > 0) | (Y > q.eary + .12))
    for k, a in (("flush", flush), ("shade", shade), ("beard", beard), ("scalp", scalp)): o.data.attributes.new(k, "FLOAT", "POINT").data.foreach_set("value", np.clip(a, 0, 1))
    q.tris = np.array([[a, c, d] for x in f for a, c, d in ([x[:3], [x[0], x[2], x[3]]] if len(x) == 4 else [x])]); teeth(q); eyes(q); return o


def q_cy(q): y = q.flat[:13380][q.b.w["head"][:13380] > .99][:, 1]; return (y.max() + y.min()) / 2 + .08


def teeth(q):
    m = Mat("teeth"); m.set(Base_Color=(.90, .87, .82, 1), Emission_Color=(.9, .85, .8, 1), Emission_Strength=.22, Roughness=.22, Subsurface_Weight=.1, Subsurface_Scale=.03); t = Mat("tongue"); t.set(Base_Color=(.42, .12, .12, 1), Roughness=.4); q.mouthparts = []
    for g, mm in (("helper-upper-teeth", m), ("helper-tongue", t)):
        i = q.b.verts(g); at = {x: k for k, x in enumerate(i)}; q.mouthparts.append((i, mesh(g, q.now[i], [[at[x] for x in q.b.faces[f]] for f in q.b.group[g][1]], mm.m, sub=2)))


def eyes(q):
    e = q.p["eyes"]; m = Mat("eye"); iris = rgb(e.get("colour", "#4A2A16")); co = m.n("TexCoord").outputs["Object"]; sep = m.n("SeparateXYZ"); m.link(co, sep.inputs[0])
    rad = m.math("SQRT", m.math("ADD", m.math("MULTIPLY", sep.outputs[0], sep.outputs[0]), m.math("MULTIPLY", sep.outputs[2], sep.outputs[2])))      # distance from the line of sight; the ball has radius 1
    I = e.get("iris", .50); ang = m.math("ARCTAN2", sep.outputs[0], sep.outputs[2]); cc = m.n("CombineXYZ"); m.link(m.math("MULTIPLY", ang, 5), cc.inputs[0]); m.link(rad, cc.inputs[1]); fib = m.noise(3.2, 4, cc.outputs[0])
    st = lambda a, b: m.math("DIVIDE", m.math("SUBTRACT", rad, a), b - a, True)
    low = m.math("MULTIPLY", m.math("ADD", sep.outputs[2], -.0), -1.6, True)                                                # the lower half of the iris catches the light
    c = m.mix(m.math("MULTIPLY", fib, .9), [x * .45 for x in iris], [min(1, x * 1.7 + .01) for x in iris]); c = m.mix(low, c, [min(1, x * 2.7 + .02) for x in iris]); c = m.mix(m.math("MULTIPLY", st(I * .72, I * .98), .85), c, [x * .12 for x in iris])
    c = m.mix(st(I * .43, I * .36), c, (.004, .003, .003)); white = m.mix(st(.75, 1.0), (.88, .86, .84), (.70, .52, .47)); c = m.mix(st(I * .95, I * 1.06), c, white)
    m.set(Base_Color=c, Roughness=.5, Specular_IOR_Level=0, Subsurface_Weight=.05, Subsurface_Scale=.02)
    g = Mat("cornea"); tr = g.n("BsdfTransparent"); gl = g.n("BsdfAnisotropic"); gl.inputs["Roughness"].default_value = .03; fr = g.n("Fresnel"); fr.inputs[0].default_value = 1.36; mx = g.n("MixShader")
    g.link(fr.outputs[0], mx.inputs[0]).link(tr.outputs[0], mx.inputs[1]).link(gl.outputs[0], mx.inputs[2]).link(mx.outputs[0], g.t.nodes["Material Output"].inputs[0])
    q.eyeobj = []; U, V = 64, 48; vv = []
    for i in range(V + 1):
        a = math.pi * i / V
        for j in range(U): b = 2 * math.pi * j / U; vv.append((math.sin(a) * math.cos(b), -math.cos(a), math.sin(a) * math.sin(b)))
    vv = np.array(vv); f = [[i * U + j, i * U + (j + 1) % U, (i + 1) * U + (j + 1) % U, (i + 1) * U + j] for i in range(V) for j in range(U)]; rr = np.hypot(vv[:, 0], vv[:, 2]); fwd = vv[:, 1] < 0
    ball = vv.copy(); k = fwd & (rr < I); ball[k, 1] = -math.sqrt(1 - I * I) + (1 - (rr[k] / I) ** 2) * .05; sh = vv * 1.012; sh[fwd, 1] -= .11 * (1 - H.smooth(0, I * 1.25, rr[fwd]))
    w = Mat("white"); w.set(Base_Color=(.80, .74, .71, 1), Roughness=.5); q.sockets = [mesh("socket" + s, vv, f, w.m) for s in "lr"]                          # fills the corners of the eye
    for s in "lr": q.eyeobj.append((s, mesh("eye" + s, ball, f, m.m, sub=1), mesh("cornea" + s, sh, f, g.m, sub=1)))


def face(q, o, expr):
    """Moves the face into an expression: skin, mouth parts, eyes. Nothing else changes."""
    v = q.verts(expr); q.cur = v; o.data.vertices.foreach_set("co", v[:13380].ravel()); o.data.update()
    for i, t in q.mouthparts: t.hide_render = not (expr.get("jawOpen") or q.p.get("rest", {}).get("jawOpen"))
    for i, t in q.mouthparts: t.data.vertices.foreach_set("co", (v[i] + (q.R @ np.array([0, -.03, -q.p.get("teethDown", .06)]) if t.name == "helper-upper-teeth" else 0)).ravel()); t.data.update()
    look = Vector(q.p["eyes"].get("look", [0, -11, .15]))
    for s, a, c in q.eyeobj:
        e = q.now[q.b.verts(f"helper-{s}-eye")]; m, r = H.ball(e); m = Vector(m); r *= 1.0
        d = (look - m).normalized(); face_ = Vector(q.R @ np.array([0, -1, 0])); d = (d * .8 + face_ * .2).normalized(); turn = Vector((0, -1, 0)).rotation_difference(d)
        k = q.sockets["lr".index(s)]; k.rotation_mode = "QUATERNION"; k.rotation_quaternion = Vector((0, -1, 0)).rotation_difference(face_); k.location = m - face_ * r * .32; k.scale = (r * 1.46, r * .95, r * .80)
        for x in (a, c): x.rotation_mode = "QUATERNION"; x.rotation_quaternion = turn; x.location = m; x.scale = (r * 1.09, r * 1.01, r)
    for x in [o for _, a, c in q.eyeobj for o in (a, c)] + q.sockets: x.hide_render = expr.get("eyeBlink", 0) > .9            # shut lids: nothing of the ball can shine through
    bpy.context.view_layer.update()


def tree(o, sub=True):
    d = bpy.context.evaluated_depsgraph_get(); return BVHTree.FromObject(o, d)


def camera(q, orbit=0):
    S = bpy.context.scene
    if not S.camera: c = bpy.data.cameras.new("c"); o = bpy.data.objects.new("c", c); S.collection.objects.link(o); S.camera = o; c.lens = 85; c.sensor_fit = "VERTICAL"; c.sensor_height = 36
    f = q.p.get("shot", {}); o = S.camera; a = math.radians(orbit); piv = Vector((0, .55, 0)); d = f.get("far", 10.6); aim = Vector((f.get("x", 0), 0, f.get("z", -.42) if not q.face else -.12)); S.camera.data.lens = 215 if q.face else 85
    if q.empty is None: q.empty = bpy.data.objects.new("turn", None); S.collection.objects.link(q.empty); q.empty.location = piv; [setattr(l, "parent", q.empty) for l in q.lamps]; o.parent = q.empty
    o.location = Vector((0, -d, .12)) - piv; t = aim - piv; o.rotation_euler = (t - o.location).to_track_quat("-Z", "Y").to_euler(); q.empty.rotation_euler = (0, 0, a); bpy.context.view_layer.update()


def lamp(q, name, at, size, power, col, to=(0, 0, -.2), glossy=True):
    l = bpy.data.lights.new(name, "AREA"); l.shape = "RECTANGLE"; l.size, l.size_y = size; l.energy = power; l.color = col; o = bpy.data.objects.new(name, l); bpy.context.scene.collection.objects.link(o)
    o.location = Vector(at) - Vector((0, .55, 0)); o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler(); o.visible_glossy = glossy; q.lamps.append(o); return o


def light(q):
    q.lamps = []; q.empty = None; L = q.p.get("light", {}); k = L.get("power", 1)
    lamp(q, "key", (-2.9, -7.0, 3.0), (4.2, 4.2), 820 * k, (1, .93, .85)); lamp(q, "fill", (5.5, -6, .6), (5, 5), 330 * k, L.get("fill", (.80, .87, 1)), glossy=False)
    lamp(q, "rim", (4.6, 4.2, 3.4), (1.6, 4), 900 * L.get("rimPower", 1), L.get("rim", (.42, .62, 1))); lamp(q, "rim2", (-4.8, 4, 2.0), (1.4, 4), 430 * L.get("rimPower", 1), L.get("rim2", (1, .45, .40)))


def _pass(S, f, names):
    """Renders and gives the named passes as arrays (rows from the top)."""
    V = bpy.context.view_layer; V.use_pass_normal = V.use_pass_z = True; S.use_nodes = True; t = S.node_tree; t.nodes.clear(); r = t.nodes.new("CompositorNodeRLayers"); o = t.nodes.new("CompositorNodeOutputFile"); o.base_path = os.path.dirname(f); o.format.file_format = "OPEN_EXR"; o.format.color_depth = "32"; o.format.color_mode = "RGBA"; o.file_slots.clear(); out = {}
    for n in names: o.file_slots.new("_" + n + "_"); t.links.new(r.outputs[n], o.inputs[-1])
    c = t.nodes.new("CompositorNodeComposite"); t.links.new(r.outputs["Image"], c.inputs[0]); S.render.filepath = f + "-alpha.png"; bpy.ops.render.render(write_still=True); w, h = S.render.resolution_x, S.render.resolution_y
    for n in names:
        g = os.path.join(os.path.dirname(f), f"_{n}_{S.frame_current:04d}.exr"); im = bpy.data.images.load(g); im.colorspace_settings.name = "Non-Color"; x = np.zeros(w * h * 4, "f"); im.pixels.foreach_get(x); out[n] = x.reshape(h, w, 4)[::-1]; bpy.data.images.remove(im); os.remove(g)
    S.use_nodes = False; os.remove(f + "-alpha.png"); return out


def _write(a, f):
    h, w = a.shape[:2]; im = bpy.data.images.new("o", w, h, alpha=True, float_buffer=False); im.colorspace_settings.name = "Non-Color"; im.alpha_mode = "STRAIGHT"; im.pixels.foreach_set(a[::-1].astype("f").ravel()); im.filepath_raw = f; im.file_format = "PNG"; im.save(); bpy.data.images.remove(im)


def maps(q, S, f):
    """n: which way the surface looks (x right, y up, z to the viewer, 0..1 each). d: nearer is lighter, the nose tip at .90."""
    p = _pass(S, f, ["Normal", "Depth", "Alpha"]); al = p["Alpha"][..., 0]; on = al > .02; N = p["Normal"][..., :3] @ np.array(S.camera.matrix_world.to_3x3()); N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-6); N[..., 2] = np.maximum(N[..., 2], .02); z = p["Depth"][..., 0]
    near = np.percentile(z[on], .3); d = np.clip(.90 - .36 * (z - near), .18, .92); _write(np.dstack([np.where(on[..., None], N * .5 + .5, 0), al]), f.replace("-maps", "") + "-n.png"); _write(np.dstack([np.where(on, d, 0)] * 3 + [al]), f.replace("-maps", "") + "-d.png")


def lamps(q, S, f):
    """The person lit from 14 sides, one lamp each: 12 round the head from the front to the viewer's right, then from above and from below."""
    for l in q.lamps: l.hide_render = True
    bg = S.world.node_tree.nodes["Background"].inputs[1]; old = bg.default_value; bg.default_value = 0; S.view_settings.view_transform = "Standard"; S.view_settings.look = "None"
    for j in range(14):
        a = j * math.pi / 6; v = (0, -.28, .96) if j == 12 else (0, -.28, -.96) if j == 13 else (math.sin(a) * .985, -math.cos(a) * .985, .12); o = lamp(q, "side", [x * 8 + y for x, y in zip(v, (0, .3, -.3))], (3, 3), 1500, (1, .97, .94), (0, .3, -.3)); o.parent = None; o.location = Vector([x * 8 + y for x, y in zip(v, (0, .3, -.3))]); S.render.filepath = f"{f}-{j:02d}.png"; bpy.ops.render.render(write_still=True); q.lamps.remove(o); bpy.data.objects.remove(o)
    for l in q.lamps: l.hide_render = False
    bg.default_value = old; S.view_settings.view_transform = "AgX"; S.view_settings.look = "AgX - Medium High Contrast"


KEYS = {"blinkLeft": {"eyeBlinkLeft": 1}, "blinkRight": {"eyeBlinkRight": 1}, "jaw": {"jawOpen": 1}, "smile": {"lift": .5, "mouthSmile": .3}, "browsUp": {"browInnerUp": 1, "browOuterUp": 1}, "browsDown": {"browDown": 1}, "eyesWide": {"eyeWide": 1}}


def rig(q, o, poses):
    """For a file that is moved by hand (--blend): face shapes as sliders on the skin, and five bones: chest, neck with head, both arms. The pictures don't need it."""
    b = q.b; n = 13380; o.shape_key_add(name="Basis"); base = q.now[:n]
    for k, e in {**KEYS, **{a: x for a, x in poses.items() if a}}.items(): s = o.shape_key_add(name=k); s.value = 0; s.data.foreach_set("co", q.verts(e)[:n].astype("f").ravel())
    J = lambda s: q.now[list(b.group["joint-" + s][0])].mean(0); A = bpy.data.armatures.new("bones"); r = bpy.data.objects.new("bones", A); bpy.context.scene.collection.objects.link(r); bpy.context.view_layer.objects.active = r; bpy.ops.object.mode_set(mode="EDIT")
    neck, head = J("neck"), J("head"); up = np.array([0, 0, 1.0])
    for name, a, z, par in (("chest", neck - up * 2, neck, None), ("head", neck, head + up * 1.2, "chest"), ("arm.L", J("l-shoulder"), J("l-elbow"), "chest"), ("arm.R", J("r-shoulder"), J("r-elbow"), "chest")):
        e = A.edit_bones.new(name); e.head, e.tail = a.tolist(), z.tolist(); e.parent = A.edit_bones.get(par) if par else None
    bpy.ops.object.mode_set(mode="OBJECT"); w = {"head": b.w["head"][:n], "arm.L": b.w["L"][:n], "arm.R": b.w["R"][:n]}; w["chest"] = np.clip(1 - sum(w.values()), 0, 1)
    for k, x in w.items():
        g = o.vertex_groups.new(name=k)
        for i in np.nonzero(x > .001)[0]: g.add([int(i)], float(x[i]), "REPLACE")
    m = o.modifiers.new("bones", "ARMATURE"); m.object = r; o.modifiers.move(len(o.modifiers) - 1, 0); bpy.context.view_layer.update()
    for x in list(bpy.context.scene.collection.objects):                         # hair, eyes, teeth, brows and what is worn on the head go with the head; garments stay with the chest
        if x in (o, r) or x.type in ("LIGHT", "CAMERA", "EMPTY") or x.parent: continue
        co = np.array([v[:] for v in x.bound_box]); mid = np.array(x.matrix_world @ Vector(co.mean(0))); m = x.matrix_world.copy(); x.parent = r; x.parent_type = "BONE"; x.parent_bone = "chest" if x in getattr(q, "garments", []) or mid[2] < neck[2] else "head"; x.matrix_world = m
