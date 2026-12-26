"""A whole person as a file for other 3D programs, and a small film. Run by Blender without a window, with the body file of pack.py bodies:
  blender -b --factory-startup -P export.py -- BODY.bin OUT ID [--as glb,gltf,fbx,obj,film] [--move MOVES.json] [--wide 540] [--samples 16]
whole.py calls make() itself for the workshop. One skeleton of 52 bones, weights, the face shapes and the skin's picture go with it; clothes are plain colours, eyes are balls. OBJ has no bones and no shapes: it is the person standing (or in the middle of the movement).
gltf and obj are several files, so they come as one zip. film writes ID-film-0001.png ... for ffmpeg: with a movement as long as it says, without one a turn round the person."""
import json, math, os, struct, sys, tempfile, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
from mathutils import Matrix, Vector
import bodyfile
from pack import BONES

C = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.0]]); M = .1; FPS = 24      # the file: y up, 10 cm; Blender: z up, metres
rgb = lambda h: [(lambda c: c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4)(int(h[i:i + 2], 16) / 255) for i in (1, 3, 5)]
ROUGH = {"skin": .5, "face": .5, "hair": .45, "metal": .25, "shine": .3, "silk": .5, "leather": .45, "teeth": .25, "eye": .12}


def material(name, colour, kind="cotton", picture=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; p = m.node_tree.nodes["Principled BSDF"]; p.inputs["Base Color"].default_value = (*rgb(colour), 1); p.inputs["Roughness"].default_value = ROUGH.get(kind, .85); p.inputs["Metallic"].default_value = .9 if kind == "metal" else 0; m.diffuse_color = (*rgb(colour), 1)
    if kind in ("skin", "face"): p.inputs["Subsurface Weight"].default_value = .12; p.inputs["Subsurface Scale"].default_value = .005
    if picture: t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.image = picture; m.node_tree.links.new(t.outputs[0], p.inputs["Base Color"])
    return m


def eyeballs(d):
    """Two balls with white, iris and pupil: the app draws them itself, so they are not in the body file."""
    U, V = 20, 24; P, F, K = [], [], []
    for x, y, z, r in d["eyes"]:
        o = len(P) * 1; a = np.pi * np.r_[0, .055, .11, np.linspace(.165, 1, V - 2)]; P += [(x + r * 1.06 * math.sin(i) * math.cos(j), y + r * math.sin(i) * math.sin(j), z + r * math.cos(i)) for i in a for j in np.arange(U) * 2 * math.pi / U]
        for i in range(V):
            for j in range(U): q = [o + i * U + j, o + i * U + (j + 1) % U, o + (i + 1) * U + (j + 1) % U, o + (i + 1) * U + j]; F += [[q[0], q[2], q[1]], [q[0], q[3], q[2]]]; K += [2 if i < 1 else 1 if i < 3 else 0] * 2
    return np.array(P), np.array(F), np.array(K)


def build(d, folder):
    """The scene with one skeleton and one mesh. d: bodyfile.read()."""
    bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene; S.render.fps = FPS; S.unit_settings.system = "METRIC"; name = d["id"]; ending = "png" if d["picture"][:4] == b"\x89PNG" else "webp"; pic = os.path.join(folder, f"{name}-skin.{ending}"); open(pic, "wb").write(d["picture"])
    im = bpy.data.images.load(pic)
    if ending != "png": q = os.path.join(folder, f"{name}-skin.png"); im.pixels[0]; im.file_format = "PNG"; im.filepath_raw = q; im.save(); bpy.data.images.remove(im); im = bpy.data.images.load(q)      # every program opens a png
    im.name = f"{name}-skin"; mats, slot, v0, ex0 = [], [], 0, 0; f = d["f"]; t0 = 0
    for x in d["parts"]:
        mats.append(material(f"{name}-{x['n']}", x["c"], x["k"], im if x["k"] == "face" else None)); k = np.full(x["t"], len(mats) - 1); tri = f[t0:t0 + x["t"]]; special = x["k"] == "hair" or x.get("p") == "border"; e = d["ex"][ex0:ex0 + x["v"]] if special else None; ex0 += x["v"] if special else 0; two = None
        if x.get("p") == "border": two = e[tri - v0][:, :, 3].mean(1) > 1 - x.get("w", .1)
        elif x.get("p") in ("sole", "hem"): two = d["p"][tri][:, :, 1].mean(1) < x["at"]
        if two is not None and x.get("c2"): mats.append(material(f"{name}-{x['n']}-edge", x["c2"], x["k"])); k[two] = len(mats) - 1
        slot.append(k); v0 += x["v"]; t0 += x["t"]
    ep, ef, ek = eyeballs(d); b = len(mats); mats += [material(f"{name}-eye-white", "#EDE7E2", "eye"), material(f"{name}-iris", d["iris"], "eye"), material(f"{name}-pupil", "#050404", "eye")]; n = len(d["p"]); P = np.concatenate([d["p"], ep]); F = np.concatenate([f, ef + n]); K = np.concatenate([*slot, ek + b]); W = np.concatenate([d["W"], np.eye(52)[[BONES.index("head")] * len(ep)]])
    m = bpy.data.meshes.new(name); m.from_pydata((P @ C.T * M).tolist(), [], F.tolist()); [m.materials.append(x) for x in mats]; m.polygons.foreach_set("material_index", K); m.polygons.foreach_set("use_smooth", [True] * len(F)); uv = np.zeros((len(P), 2)); uv[d["face"]:d["face"] + d["uvs"]] = d["uv"]; m.uv_layers.new(name="skin").data.foreach_set("uv", uv[F.ravel()].ravel()); m.update(); o = bpy.data.objects.new(name, m); S.collection.objects.link(o)
    o.shape_key_add(name="Basis")
    for k, x in d["shape"].items(): s = o.shape_key_add(name=k); s.data.foreach_set("co", ((P + np.concatenate([x, np.zeros_like(ep)])) @ C.T * M).ravel()); s.value = 0
    A = bpy.data.armatures.new("bones"); r = bpy.data.objects.new("bones", A); S.collection.objects.link(r); bpy.context.view_layer.objects.active = r; bpy.ops.object.mode_set(mode="EDIT"); J, T = d["J"] @ C.T * M, d["T"] @ C.T * M
    for i, b_ in enumerate(BONES):
        e = A.edit_bones.new(b_); e.head = J[i]; e.tail = T[i] if np.linalg.norm(T[i] - J[i]) > .004 else J[i] + [0, 0, .02]
        if bodyfile.PARENT[i]: e.parent = A.edit_bones[bodyfile.PARENT[i]]
    bpy.ops.object.mode_set(mode="OBJECT"); o.parent = r; mod = o.modifiers.new("bones", "ARMATURE"); mod.object = r
    for i, b_ in enumerate(BONES):
        g = o.vertex_groups.new(name=b_)
        for v in np.nonzero(W[:, i] > .002)[0]: g.add([int(v)], float(W[v, i]), "REPLACE")
    return r, o


def pose(r, o, d, mv, name="move"):
    """Lays the movement on the skeleton: keys for every frame, taken from the turns and places of the joints."""
    n = len(mv["frames"]); rest = [np.array(r.data.bones[b].matrix_local) for b in BONES]; up = [None if p is None else BONES.index(p) for p in bodyfile.PARENT]; local = [np.linalg.inv(rest[u]) @ rest[i] if u is not None else rest[i] for i, u in enumerate(up)]; Q, L = np.zeros((52, n, 4)), np.zeros((52, n, 3))
    for t, f in enumerate(mv["frames"]):
        G = []
        for i in range(52):
            g = np.eye(4); g[:3, :3] = C @ np.array(f["R"][i]).reshape(3, 3) @ C.T @ rest[i][:3, :3]; g[:3, 3] = C @ np.array(f["X"][i]) * M; G.append(g); own = np.linalg.inv((G[up[i]] if up[i] is not None else np.eye(4)) @ local[i]) @ g; q = Matrix(own[:3, :3].tolist()).to_quaternion()
            Q[i, t] = q if t == 0 or np.dot(q, Q[i, t - 1]) >= 0 else [-x for x in q]; L[i, t] = own[:3, 3]
    a = bpy.data.actions.new(name)
    def curve(act, path, k, y, **g): c = act.fcurves.new(path, index=k, **g) if k is not None else act.fcurves.new(path); c.keyframe_points.add(n); c.keyframe_points.foreach_set("co", np.stack([np.arange(1, n + 1), y], 1).ravel()); c.keyframe_points.foreach_set("interpolation", [1] * n); c.update()      # noqa: E702
    for i, b in enumerate(BONES):
        r.pose.bones[b].rotation_mode = "QUATERNION"; [curve(a, f'pose.bones["{b}"].rotation_quaternion', k, Q[i, :, k], action_group=b) for k in range(4)]
        if i == 0: [curve(a, f'pose.bones["{b}"].location', k, L[i, :, k], action_group=b) for k in range(3)]
    ks = o.data.shape_keys; s = bpy.data.actions.new(name + "-face")
    for k in d["shape"]:
        y = np.array([f["face"].get(k, 0) for f in mv["frames"]])
        if y.any(): curve(s, f'key_blocks["{k}"].value', None, y)
    for x, act in ((r, a), (ks, s)): t = x.animation_data_create(); t.action = act; t.action_slot = act.slots[0] if len(act.slots) else None
    S = bpy.context.scene; S.frame_start, S.frame_end = 1, n; S.frame_set(1); return n


def pack(z, folder, names):
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f: [f.write(os.path.join(folder, x), x) for x in sorted(names)]


def files(r, o, out, ident, kinds, mv):
    """Blender's own writers. Returns the names."""
    made = []; bpy.ops.object.select_all(action="DESELECT"); [x.select_set(True) for x in (r, o)]; bpy.context.view_layer.objects.active = r; own = dict(use_selection=True, export_yup=True, export_apply=False, export_skins=True, export_morph=True, export_morph_normal=False, export_morph_tangent=False, export_animations=bool(mv), export_force_sampling=True, export_animation_mode="SCENE", export_optimize_animation_size=True, export_image_format="AUTO", export_cameras=False, export_lights=False)
    if "glb" in kinds: bpy.ops.export_scene.gltf(filepath=os.path.join(out, ident + ".glb"), export_format="GLB", **own); made.append(ident + ".glb")
    if "fbx" in kinds: bpy.ops.export_scene.fbx(filepath=os.path.join(out, ident + ".fbx"), use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False, bake_anim=bool(mv), bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False, path_mode="COPY", embed_textures=True); made.append(ident + ".fbx")
    for k in ("gltf", "obj"):
        if k not in kinds: continue
        with tempfile.TemporaryDirectory(dir=out) as t:
            q = os.path.join(t, f"{ident}.{k}"); S = bpy.context.scene; S.frame_set(1 + (mv or {}).get("still", 0) if k == "obj" else 1)
            if k == "gltf": bpy.ops.export_scene.gltf(filepath=q, export_format="GLTF_SEPARATE", **own)
            else: o.select_set(True); r.select_set(False); bpy.ops.wm.obj_export(filepath=q, export_selected_objects=True, apply_modifiers=True, export_materials=True, export_pbr_extensions=False, path_mode="COPY"); S.frame_set(1)
            pack(os.path.join(out, f"{ident}-{k}.zip"), t, os.listdir(t)); made.append(f"{ident}-{k}.zip")
    return made


def things(props, d, mv):
    """Chair, table and the like for a film, as plain boxes in the places the phone's page has them (assets/live/g_move.js)."""
    seat = d["J"][0][1] - .475 * np.linalg.norm(d["J"][BONES.index("calf_l")] - d["J"][BONES.index("thigh_l")]) * 2 - .62; back = d["J"][0][2]; hand = [BONES.index("middle_01_l"), BONES.index("middle_01_r")]; top = min(f["X"][i][1] for f in mv["frames"] for i in hand) - .32
    def box(at, size, colour, tilt=0):
        x, y, z = (s / 2 for s in size); v = [(a * x, b * y, c * z) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]; m = bpy.data.meshes.new("thing"); m.from_pydata([tuple(C @ np.array(p) * M) for p in v], [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]); m.materials.append(material("thing", colour, "wood")); o = bpy.data.objects.new("thing", m); o.location = C @ np.array(at) * M; o.rotation_euler = (tilt, 0, 0); b = o.modifiers.new("b", "BEVEL"); b.width = .004; bpy.context.scene.collection.objects.link(o); return o
    wood, dark = "#B98A5E", "#7A573A"; out = []
    if "chair" in props:
        out += [box([0, seat - .12, back + .35], [3.9, .28, 3.9], "#3D5FA8"), box([0, seat + 3.6, back - 1.75], [3.7, 2.6, .24], "#3D5FA8", .1)] + [box([x, (seat - .2) / 2, back + z], [.24, seat - .2, .24], wood) for x in (-1.65, 1.65) for z in (-1.35, 1.95)] + [box([x, seat + 1.8, back - 1.65], [.2, 4.2, .2], wood, .1) for x in (-1.65, 1.65)]
    if "table" in props: out += [box([0, top - .13, 5.15], [9.4, .26, 4.6], wood)] + [box([x, (top - .26) / 2, z], [.3, top - .26, .3], dark) for x in (-4.3, 4.3) for z in (3.3, 7.0)]
    if "laptop" in props: out += [box([0, top + .06, 4.75], [3.3, .12, 2.2], "#C9CCD4"), box([0, top + 1.12, 6.12], [3.3, 2.1, .10], "#C9CCD4", .22)]
    if "sheet" in props: out += [box([-.25, top + .02, 4.6], [2.1, .03, 2.9], "#FBF8F0")]
    if "board" in props: y = d["J"][5][1] - .3; out += [box([8.3, y, -1.2], [6.6, 4.9, .22], "#F4F3EE"), box([8.3, y + 2.55, -1.2], [6.8, .2, .34], dark), box([8.3, y - 2.55, -1.2], [6.8, .2, .34], dark)] + [box([8.3 + s, (y - 2.5) / 2, -1.2], [.22, y - 2.5, .22], dark) for s in (-2.6, 2.6)]
    for q, c in (("l", "#E0A63C"), ("r", "#C4452F")) if "sticks" in props else ():      # in the fist, across the palm, frame by frame, as hold1() of g_move.js lays them
        h, m, a = (BONES.index(b + q) for b in ("hand_", "middle_01_", "index_01_")); J = d["J"]; u = lambda v: v / np.linalg.norm(v); way = u(J[m] - J[h]); n = np.cross(way, J[a] - J[BONES.index("pinky_01_" + q)]); n = -n if n[1] > 0 else n; palm0 = u(n - way * (n @ way)); o = box([0, 0, 0], [.24, 4, .24], c); o.rotation_mode = "QUATERNION"; out.append(o); last = None
        for t, f in enumerate(mv["frames"]):
            H, mid = np.array(f["X"][h]), np.array(f["X"][m]); palm = np.array(f["R"][h]).reshape(3, 3) @ palm0; w = u(mid - H); y = np.cross(palm, w); y = u(y) * (1 if y[1] * .6 + y[2] >= 0 else -1); x = u(np.cross(y, [0, 1, 0] if abs(y[1]) < .9 else [1, 0, 0])); R = np.stack([x, y, np.cross(x, y)], 1); r = Matrix((C @ R @ C.T).tolist()).to_quaternion()
            if last is not None and r.dot(last) < 0: r.negate()
            last = r.copy(); o.location = C @ (mid - w * .12 + palm * .30 + y * 1.3) * M; o.rotation_quaternion = r; o.keyframe_insert("location", frame=t + 1); o.keyframe_insert("rotation_quaternion", frame=t + 1)
    return out


def film(r, o, d, mv, out, ident, wide=540, samples=16, device="cpu", fps=15, most=6):
    """Small frames for ffmpeg, on a quiet ground. Without a movement: once round the person in five seconds."""
    S = bpy.context.scene; S.render.engine = "CYCLES"; S.cycles.samples = samples; S.cycles.use_denoising = True; S.cycles.device = "GPU" if device != "cpu" else "CPU"; tall = wide * 4 // 3 // 2 * 2; S.render.resolution_x, S.render.resolution_y, S.render.resolution_percentage = wide // 2 * 2, tall, 100; S.render.image_settings.file_format = "PNG"; S.render.film_transparent = False; S.render.use_persistent_data = True; S.view_settings.view_transform = "AgX"; S.view_settings.look = "AgX - Medium High Contrast"
    if device != "cpu":
        p = bpy.context.preferences.addons["cycles"].preferences; p.compute_device_type = "METAL" if sys.platform == "darwin" else "OPTIX"; p.get_devices(); [setattr(x, "use", x.type != "CPU") for x in p.devices]
    w = bpy.data.worlds.new("w"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.55, .62, .74, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .55; S.world = w; h = d["tall"] * M
    v = [(x, y, 0) for x in (-6, 6) for y in (-4, 0)] ; rows = [(-4, 0), (1.6, 0), (2.3, .12), (2.8, .5), (3, 1.2), (3, 6)]; v = [(x, y, z) for y, z in rows for x in (-7, 7)]; g = bpy.data.meshes.new("ground"); g.from_pydata(v, [], [(i * 2, i * 2 + 1, i * 2 + 3, i * 2 + 2) for i in range(len(rows) - 1)]); g.polygons.foreach_set("use_smooth", [True] * len(g.polygons)); g.materials.append(material("ground", "#B9C6DA")); S.collection.objects.link(bpy.data.objects.new("ground", g))
    for at, size, power, col in (((-2.2, -3.2, 2.9), 1.6, 170, (1, .94, .87)), ((2.8, -2.6, 1.6), 2, 60, (.84, .9, 1)), ((1.6, 2.2, 2.6), 1, 120, (.75, .85, 1))): l = bpy.data.lights.new("l", "AREA"); l.size = size; l.energy = power; l.color = col; q = bpy.data.objects.new("l", l); q.location = at; q.rotation_euler = (Vector((0, 0, h * .55)) - Vector(at)).to_track_quat("-Z", "Y").to_euler(); S.collection.objects.link(q)
    c = bpy.data.cameras.new("c"); c.lens = 60; c.sensor_fit = "VERTICAL"; c.sensor_height = 36; cam = bpy.data.objects.new("c", c); S.collection.objects.link(cam); S.camera = cam; props = (mv or {}).get("props", []); [setattr(x, "visible_shadow", True) for x in things(props, d, mv)] if props else None; side = .42 if "board" in props else 0; far = h * (2.7 if "board" in props else 2.35); aim = Vector((side, 0, h * .53)); cam.location = aim + Vector((-.10 * far, -far, .10 * far)); cam.rotation_euler = (aim - cam.location).to_track_quat("-Z", "Y").to_euler()
    n = len(mv["frames"]) if mv else 5 * FPS; k = max(1, round(min(n, most * FPS) * fps / FPS)); made = []
    for i in range(k):
        t = i * FPS / fps
        if mv: S.frame_set(1 + int(t), subframe=t % 1)
        else: r.rotation_euler = (0, 0, 2 * math.pi * i / k)
        S.render.filepath = os.path.join(out, f"{ident}-film-{i + 1:04d}.png"); bpy.ops.render.render(write_still=True); made.append(S.render.filepath); print("frame", i + 1, k, flush=True)
    r.rotation_euler = (0, 0, 0); return made


def says(path):
    """Opens a finished GLB with nothing but its own rules and looks whether everything is in it: (good, bones, shapes, pictures, movements)."""
    raw = open(path, "rb").read(); n, kind = struct.unpack("<I4s", raw[12:20]); j = json.loads(raw[20:20 + n]) if raw[:4] == b"glTF" and kind == b"JSON" else {}; prim = [p for m in j.get("meshes", []) for p in m["primitives"]]
    v = (len((j.get("skins") or [{}])[0].get("joints", [])), max((len(p.get("targets", [])) for p in prim), default=0), len(j.get("images", [])), len(j.get("animations", []))); return (v[0] == 52 and v[1] == 12 and v[2] == 1 and all({"JOINTS_0", "WEIGHTS_0"} <= set(p["attributes"]) for p in prim), *v)


def make(body, out, ident, kinds, mv=None, wide=540, samples=16, device="cpu"):
    d = bodyfile.read(body)
    with tempfile.TemporaryDirectory(dir=out) as t:
        r, o = build(d, t)
        if mv: pose(r, o, d, mv)
        made = files(r, o, out, ident, kinds, mv); print("wrote", *made, flush=True)
        if "glb" in kinds: v = says(os.path.join(out, ident + ".glb")); json.dump({"rows": [{"id": "file3d", "ok": v[0], "value": v[1], "want": "52 bones, 12 face shapes, 1 picture", "hint": f"It has {v[1]} bones, {v[2]} face shapes and {v[3]} pictures: look at build() in export.py"}]}, open(os.path.join(out, "file3d.json"), "w"))
        if "film" in kinds: film(r, o, d, mv, out, ident, wide, samples, device)
    return made


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]; opt = lambda k, e: a[a.index(k) + 1] if k in a else e      # noqa: E731
    make(a[0], a[1], a[2], opt("--as", "glb").split(","), json.load(open(opt("--move", ""))) if "--move" in a else None, int(opt("--wide", "540")), int(opt("--samples", "16")), opt("--device", "cpu"))
