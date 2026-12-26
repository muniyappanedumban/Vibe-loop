"""Six small things for festival pages, drawn by us from plain shapes: clay pot, clay lamp, drum, kite, paper star, flower basket. No sign of a faith and no flag. Run by Blender without a window:
  blender -b --factory-startup -P things.py -- OUT [names, comma separated] [--size 512] [--samples 96]
python3 pack.py things RENDERS OUT makes the small see-through files the app shows (backend/app/assets/live/fest/3d)."""
import math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Matrix, Vector
import look
from look import Mat, mesh, rgb

TAU = 2 * math.pi


def stuff(name, colour, rough=.6, metal=0, coat=0, shade=0, bump=0, size=6, back=None, glow=0):
    q = Mat(name); c = rgb(colour); q.set(Base_Color=q.mix(q.math("MULTIPLY", q.noise(size, 4), shade), c, [x * .45 for x in c]) if shade else (*c, 1), Roughness=rough, Metallic=metal, Coat_Weight=coat)
    if bump: q.bump(q.noise(size * 5, 4), bump)
    if back: g = q.n("NewGeometry"); q.set(Base_Color=q.mix(g.outputs["Backfacing"], c, rgb(back)))
    if glow: q.set(Emission_Color=(*c, 1), Emission_Strength=glow)
    return q.m


def solid(o, thick=0, sub=2, edge=0):
    if thick: t = o.modifiers.new("t", "SOLIDIFY"); t.thickness = thick; t.offset = 0
    if edge: b = o.modifiers.new("b", "BEVEL"); b.width = edge; b.segments = 3
    if sub: s = o.modifiers.new("s", "SUBSURF"); s.levels = s.render_levels = sub
    return o


def turned(name, line, m, n=72, wave=None, thick=0, sub=2):
    """A shape made on a wheel: line is (radius, height) from below to the top."""
    v = [(r * math.cos(TAU * j / n) * (k := wave(j / n, i) if wave else 1), r * math.sin(TAU * j / n) * k, z) for i, (r, z) in enumerate(line) for j in range(n)]
    return solid(mesh(name, v, [[i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j] for i in range(len(line) - 1) for j in range(n)], m), thick, sub)


def rope(name, pts, r, m, closed=False, n=10):
    P = [Vector(p) for p in pts]; v, f = [], []; k = len(P)
    for i, p in enumerate(P):
        t = ((P[(i + 1) % k] - P[i - 1]) if closed else P[min(i + 1, k - 1)] - P[max(i - 1, 0)]).normalized(); a = t.cross(Vector((.13, .21, .97))).normalized(); b = t.cross(a); v += [tuple(p + (a * math.cos(TAU * j / n) + b * math.sin(TAU * j / n)) * r) for j in range(n)]
    for i in range(k if closed else k - 1): f += [[i * n + j, i * n + (j + 1) % n, (i + 1) % k * n + (j + 1) % n, (i + 1) % k * n + j] for j in range(n)]
    if not closed: f += [list(range(n))[::-1], [(k - 1) * n + j for j in range(n)]]
    return solid(mesh(name, v, f, m), sub=1)


def ball(name, at, r, m, seg=24):
    V = seg // 2; r = r if isinstance(r, tuple) else (r, r, r); v = [(at[0] + r[0] * math.sin(math.pi * i / V) * math.cos(TAU * j / seg), at[1] + r[1] * math.sin(math.pi * i / V) * math.sin(TAU * j / seg), at[2] + r[2] * math.cos(math.pi * i / V)) for i in range(V + 1) for j in range(seg)]
    return mesh(name, v, [[i * seg + j, (i + 1) * seg + j, (i + 1) * seg + (j + 1) % seg, i * seg + (j + 1) % seg] for i in range(V) for j in range(seg)], m)


def bloom(at, r, m, up=(0, 0, 1), rnd=random):
    """A full round flower: rings of small ruffled petals."""
    turn = Vector((0, 0, 1)).rotation_difference(Vector(up)).to_matrix(); v, f = [], []
    for ring, (n, reach, lift) in enumerate(((13, 1, .10), (12, .82, .34), (10, .62, .52), (8, .42, .66), (5, .22, .74))):
        for j in range(n):
            a = TAU * (j + .5 * (ring % 2)) / n + rnd.uniform(-.06, .06); w = 3.1 / n; b = len(v); d = rnd.uniform(-.05, .05)
            for s, wide in ((.12, .5), (.6, 1.0), (1, .86)):
                for e in (-1, 0, 1): q = a + e * w * wide * (.6 + .4 / max(reach, .3)) * .62; x = Vector((math.cos(q) * reach * s, math.sin(q) * reach * s, lift + d + .16 * s * s - .12 * (s == 1) * (e == 0))) * r; v.append(tuple(Vector(at) + turn @ x))
            f += [[b + i * 3 + k, b + i * 3 + k + 1, b + i * 3 + k + 4, b + i * 3 + k + 3] for i in range(2) for k in range(2)]
    solid(mesh("bloom", v, f, m), thick=r * .05, sub=2)


# ---------- the six things, each about two units high around the middle ----------
def pot():
    clay = stuff("clay", "#B4552C", .72, shade=.45, bump=.10, size=2.2); white = stuff("white", "#F6EBD8", .7); turned("pot", [(0, -.92), (.34, -.93), (.62, -.80), (.88, -.48), (.97, -.10), (.90, .24), (.68, .50), (.52, .62), (.50, .74), (.60, .86), (.70, .92), (.66, .96), (.52, .88), (.42, .74), (.42, .60)], clay)
    wide = lambda z: .965 - .46 * max(0, z + .10) ** 1.7
    for z in (.30, -.34): rope("line", [(math.cos(a) * (wide(z) if z > 0 else .915), math.sin(a) * (wide(z) if z > 0 else .915), z) for a in (TAU * i / 90 for i in range(90))], .022, white, True)
    rope("wave", [(math.cos(a) * .955, math.sin(a) * .955, -.02 + .13 * math.sin(a * 12)) for a in (TAU * i / 220 for i in range(220))], .020, white, True)
    grain = stuff("rice", "#FFF7E6", .55, shade=.1); rnd = random.Random(4)      # the rice that boils over
    for _ in range(150): a, r = rnd.uniform(0, TAU), .56 * math.sqrt(rnd.random()); ball("g", (math.cos(a) * r, math.sin(a) * r, .90 + .24 * (1 - (r / .56) ** 2) + rnd.uniform(-.02, .03)), (.085, .06, .05), grain, 12)
    ball("mound", (0, 0, .84), (.57, .57, .24), grain); leaf = stuff("leaf", "#3F8F3A", .5, shade=.3)
    for a, h in ((2.2, .9), (2.75, .72), (.95, .84), (.40, .66)):
        c, s = math.cos(a), math.sin(a) * .5 + .3; R = [(.50 + t * h * .55, .82 + t * h * 1.05 - t * t * h * .62, .10 * math.sin(math.pi * min(1, .12 + t)) ** .8) for t in (i / 12 for i in range(13))]; v = [(c * x + -s * e * w, s * x + c * e * w, z + abs(e) * .02) for x, z, w in R for e in (-1, 0, 1)]; solid(mesh("leaf", v, [[i * 3 + k, i * 3 + k + 1, i * 3 + k + 4, i * 3 + k + 3] for i in range(12) for k in (0, 1)], leaf), thick=.012)


def lamp():
    clay = stuff("clay", "#A94A26", .68, shade=.4, bump=.08, size=2.4); beak = lambda t, i: 1 + (.42 if i > 1 else .12) * math.exp(-((min(abs(t - .72), 1 - abs(t - .72))) / .055) ** 2) if i < 9 else 1
    turned("bowl", [(0, -.55), (.40, -.55), (.62, -.42), (.86, -.12), (.98, .14), (.96, .18), (.88, .14), (.72, -.08), (.50, -.22), (0, -.26)], clay, wave=beak); turned("oil", [(0, .02), (.80, .02)], stuff("oil", "#E0A53A", .08, coat=1), wave=lambda t, i: 1 + .3 * math.exp(-((min(abs(t - .72), 1 - abs(t - .72))) / .05) ** 2), sub=0)
    a = TAU * .72; c, s = math.cos(a), math.sin(a); at = lambda r, z: (c * r, s * r, z); rope("wick", [at(.45, .03), at(.8, .07), at(1.08, .17), at(1.20, .28)], .045, stuff("wick", "#F2E6CC", .9)); rnd = random.Random(2)
    for (k, col, g, w) in ((1, "#FF6A0A", 1.1, .20), (.70, "#FFA51E", 1.5, .14), (.40, "#FFE27A", 2.2, .08)): turned("flame", [(0, 0), (w * .75, .10 * k), (w, .26 * k), (w * .72, .52 * k), (w * .30, .80 * k), (0, 1.02 * k)], stuff("f" + col[1:], col, .5, glow=g), n=24).location = Vector(at(1.20, .25 + .03 * (1 - k))) + Vector((0, -.34, .20)) * (1 - k)
    dots = stuff("dots", "#F6EBD8", .7)
    for i in range(26):
        t = i / 26; d = min(abs(t - .72), 1 - abs(t - .72)); z = -.06; r = .885 * (1 + .40 * math.exp(-(d / .055) ** 2)); ball("d", (math.cos(TAU * t) * r, math.sin(TAU * t) * r, z), .035, dots, 12)
    p = [stuff("m1", "#F59E1B", .6, shade=.3, size=9), stuff("m2", "#FFC72E", .6, shade=.25, size=9)]
    for i, (x, y) in enumerate(((-1.02, -.62), (.98, -.52), (-.62, -.98))): bloom((x, y, -.52), .24, p[i % 2], (x * .2, y * .4, 1), rnd)


def drum():
    wood = stuff("wood", "#8C3B22", .42, coat=.5, shade=.5, size=1.6); skin = stuff("skin", "#F1E2C4", .7, shade=.15, size=3); dark = stuff("dark", "#3A2A20", .7); cord = stuff("cord", "#F3E8D2", .8); red = stuff("red", "#C2262E", .6); n = 14; H = .88; R = lambda z: .92 - .30 * (abs(z) / H) ** 1.8      # lies on its side, along x
    parts = [turned("shell", [(R(z), z) for z in (-H + 2 * H * i / 14 for i in range(15))], wood)]
    for s in (1, -1): parts += [turned("rim", [(R(H) + .02, s * (H - .10)), (R(H) + .07, s * (H - .04)), (R(H) + .06, s * (H + .03)), (R(H) - .02, s * (H + .05))], red), turned("skin", [(R(H) - .01, s * (H + .045)), (.30, s * (H + .06)), (0, s * (H + .06))], skin), turned("spot", [(.27, s * (H + .065)), (.20, s * (H + .085)), (0, s * (H + .09))], dark)]
    z = [(-1) ** i * (H - .06) for i in range(2 * n)]
    for i in range(2 * n): a, b = TAU * i / (2 * n), TAU * (i + 1) / (2 * n); parts.append(rope("cord", [((R(q := z[i] + (z[(i + 1) % (2 * n)] - z[i]) * t) + .035) * math.cos(a + (b - a) * t), (R(q) + .035) * math.sin(a + (b - a) * t), q) for t in (k / 12 for k in range(13))], .020, cord))
    for o in parts: o.matrix_world = Matrix.Rotation(-.30, 4, "Z") @ Matrix.Rotation(math.radians(74), 4, "Y") @ o.matrix_world
    for s in (1, -1):      # two sticks laid in front
        a, b = Vector((-.95, -1.05, -.82)), Vector((.95, -1.12, -.70)); a, b = (a, b) if s > 0 else (Vector((-.72, -1.30, -.70)), Vector((1.05, -.98, -.86))); rope("stick", [a.lerp(b, k / 8) for k in range(9)], .045, stuff("stick", "#D7A25A", .5, shade=.2)); ball("tip", b if s > 0 else a, .085, stuff("tip", "#C2262E", .5))


def kite():
    A, B, C, D = (0, 0, 1.02), (.80, 0, .20), (0, 0, -.72), (-.80, 0, .20); cols = ("#E5407F", "#FFC22E", "#19A7A0", "#5B4FD6"); n = 8; M = Vector((0, 0, .20)); full = lambda x, z: -.13 * (1 - min(1, abs(x) / .8 + abs(z - .2) / (.82 if z > .2 else .92)))
    for i, (a, b) in enumerate(((A, B), (B, C), (C, D), (D, A))):
        a, b = Vector(a), Vector(b); v = [(p := M + (a - M) * (r / n) * (1 - t / n) + (b - M) * (r / n) * (t / n)) and (p.x, full(p.x, p.z) + .10 * p.x ** 2, p.z) for r in range(n + 1) for t in range(n + 1)]; solid(mesh("paper", v, [[r * (n + 1) + t, r * (n + 1) + t + 1, (r + 1) * (n + 1) + t + 1, (r + 1) * (n + 1) + t] for r in range(n) for t in range(n)], stuff("p" + str(i), cols[i], .55, shade=.12)), thick=.012, sub=1)
    stick = stuff("stick", "#B98246", .5); rope("up", [(0, full(0, z) - .025, z) for z in (-.74 + 1.79 * i / 16 for i in range(17))], .020, stick); rope("bow", [(x, full(x, .2) + .10 * x * x - .028, .2) for x in (-.81 + 1.62 * i / 20 for i in range(21))], .018, stick)
    line = [Vector((.10 * math.sin(t * 5.4) + .30 * t, -.10 - .05 * math.sin(t * 4), -.72 - .56 * t)) for t in (i / 30 for i in range(31))]; rope("tail", line, .012, stuff("line", "#F4EFE6", .7))
    for k, i in enumerate((7, 15, 23, 30)):
        c = line[i]; m = stuff("b" + str(k), cols[k], .55)
        for s in (1, -1): x = [(0, 0, .02), (s * .20, -.02, .10), (s * .20, .02, -.09), (0, 0, -.02)]; solid(mesh("bow", [tuple(c + Vector(q)) for q in x], [[0, 1, 2, 3]], m), thick=.03, sub=1)
        ball("knot", c, .045, m, 12)
    for o in bpy.context.scene.objects: o.matrix_world = Matrix.Rotation(math.radians(-16), 4, "Y") @ Matrix.Rotation(math.radians(20), 4, "Z") @ Matrix.Translation((-.05, 0, .12)) @ o.matrix_world


def star():
    gold, red = stuff("gold", "#FFC02E", .45, shade=.12), stuff("orange", "#F0582E", .5, shade=.12); n = 7; a = [(math.sin(math.pi * i / n) * r, 0, math.cos(math.pi * i / n) * r) for i in range(2 * n) for r in ((1.0 if i % 2 == 0 else .50),)]      # seven points, folded paper
    for m, side in ((gold, 0), (red, 1)):
        v, f = [], []
        for i in range(0, 2 * n, 2): j = (i + 1) if side else (i - 1) % (2 * n); b = len(v); v += [(0, -.34, 0), a[i], a[j]]; f.append([b, b + 1, b + 2] if side else [b, b + 2, b + 1])
        solid(mesh("fold", v, f, m), thick=.012, sub=0)
    v = [(0, .30, 0), *a]; solid(mesh("behind", v, [[0, i % (2 * n) + 1, (i + 1) % (2 * n) + 1] for i in range(2 * n)], red), sub=0); rope("loop", [(.0 + .09 * math.sin(t), 0, 1.06 - .09 * math.cos(t)) for t in (TAU * i / 20 for i in range(20))], .014, stuff("thread", "#F4EFE6", .7), True)
    for o in bpy.context.scene.objects: o.matrix_world = Matrix.Rotation(math.radians(10), 4, "Y") @ Matrix.Rotation(math.radians(-22), 4, "Z") @ o.matrix_world


def basket():
    cane = [stuff("cane1", "#B9813F", .6, shade=.4, size=3), stuff("cane2", "#D5A35C", .6, shade=.3, size=3)]; n = 44; R = lambda z: .62 + .26 * ((z + .85) / .85) ** .8
    for i in range(11):
        z = -.82 + i * .078; rope("weave", [(math.cos(a) * (R(z) + .030 * math.cos(n / 2 * a + math.pi * (i % 2))), math.sin(a) * (R(z) + .030 * math.cos(n / 2 * a + math.pi * (i % 2))), z) for a in (TAU * k / 220 for k in range(220))], .042, cane[i % 2], True, 8)
    for j in range(n): a = TAU * j / n; rope("rib", [(math.cos(a) * R(z), math.sin(a) * R(z), z) for z in (-.84, -.5, -.2, .02)], .020, cane[0], n=6)
    for s in (.045, -.045): rope("rim", [(math.cos(a) * (.90 + .02 * math.sin(a * 26 + 60 * s)), math.sin(a) * (.90 + .02 * math.sin(a * 26 + 60 * s)), .04 + s * math.cos(a * 26)) for a in (TAU * k / 260 for k in range(260))], .048, cane[1], True)
    turned("floor", [(0, -.84), (.62, -.84), (.66, -.78)], cane[0]); rope("handle", [(math.cos(t) * .90, 0, .04 + math.sin(t) * .98) for t in (math.pi * k / 40 for k in range(41))], .050, cane[1]); rnd = random.Random(7)
    m = [stuff("f" + str(i), c, .6, shade=.28, size=9) for i, c in enumerate(("#F59E1B", "#FFCB30", "#E5407F", "#FFF3E2", "#D8322F"))]; turned("green", [(.88, .0), (.6, .14), (0, .2)], stuff("green", "#2F7A3A", .7, shade=.4))
    for ring, (k, r) in enumerate(((13, .72), (8, .42), (3, .14))):
        for j in range(k): a = TAU * (j + .37 * ring) / k; c, s = math.cos(a), math.sin(a); bloom((c * r, s * r, .10 + .34 * (1 - r * r)), .245, m[(j * 2 + ring) % 5], (c * r * 1.1, s * r * 1.1 - .15, 1), rnd)


THINGS = dict(pot=pot, lamp=lamp, drum=drum, kite=kite, star=star, basket=basket)


def shot(S, name):
    """The camera goes as near as the thing allows; three soft lamps and no ground."""
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); P = [o.matrix_world @ Vector(c) for o in S.objects if o.type == "MESH" for c in o.evaluated_get(dg).bound_box]; view = Matrix.Rotation(math.radians({"pot": 74, "lamp": 58, "drum": 70, "basket": 58}.get(name, 90)), 4, "X"); Q = [view.inverted() @ p for p in P]
    lo, hi = [[f(q[k] for q in Q) for k in (0, 1, 2)] for f in (min, max)]; c = bpy.data.cameras.new("c"); c.type = "ORTHO"; c.ortho_scale = max(hi[0] - lo[0], hi[1] - lo[1]) * 1.05; o = bpy.data.objects.new("c", c); S.collection.objects.link(o); S.camera = o; o.matrix_world = view @ Matrix.Translation(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, hi[2] + 6)); c.clip_end = 60
    for at, size, power, col in (((-3.4, -4.6, 4.8), 3.4, 420, (1, .94, .86)), ((4.6, -4.0, 1.2), 4, 150, (.84, .90, 1)), ((2.6, 4.0, 3.6), 2, 330, (.75, .85, 1)), ((-3.6, 3.4, 1.0), 2, 160, (1, .7, .5))):
        d = bpy.data.lights.new("l", "AREA"); d.size = size; d.energy = power; d.color = col; x = bpy.data.objects.new("l", d); S.collection.objects.link(x); x.location = at; x.rotation_euler = (-Vector(at)).to_track_quat("-Z", "Y").to_euler()


def main():
    a = sys.argv[sys.argv.index("--") + 1:]; opt = {k: int(a[a.index(k) + 1]) for k in ("--size", "--samples") if k in a}; n = opt.get("--size", 512)
    for name in (a[1].split(",") if len(a) > 1 and not a[1].startswith("--") else THINGS): S = look.scene(n, n, opt.get("--samples", 96)); THINGS[name](); shot(S, name); S.render.filepath = os.path.join(a[0], name + ".png"); bpy.ops.render.render(write_still=True); print("drew", name)


if __name__ == "__main__": main()
