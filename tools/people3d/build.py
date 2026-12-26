"""Builds one person from a parameter file and renders the wanted pictures. Run by Blender without a window:
  blender -b --factory-startup -P build.py -- people/meera.json OUT [poses, comma separated] [--size 450x600] [--samples 96] [--blend] [--wear ID of wears.json]
Face, hair, clothes, light and movement live apart: human.py, hair.py, wear.py, look.py, and the pose list here."""
import datetime, hashlib, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
import human as H, look, hair, wear, check

# face shapes of the engines' pictures; everything else of a person stays where it is, so the pictures fit on each other
POSES = {"": {}, "blink": {"eyeBlink": 1.0}, "talk": {"jawOpen": .30, "mouthFunnel": .22, "mouthUpperUp": .12}, "laugh": {"lift": .5, "mouthSmile": .35, "jawOpen": .34, "mouthUpperUp": .45, "cheekSquint": .25, "eyeSquint": .25, "eyeBlink": .08, "browInnerUp": .2}}
ORBIT = {"side": 62, "back": 180}


class Person:
    def __init__(s, p, base):
        s.p, s.b = p, base; s.h = H.Human(base, p); s.turn = p.get("turn", [6, 2, 0]); v = s.h.shape(arms=0, turn=(0, 0, 0))
        s.o = np.zeros(3); eyes = [v[base.verts(f"helper-{q}-eye")] for q in "lr"]
        s.o = np.mean([(e.max(0) + e.min(0)) / 2 for e in eyes], 0)            # the point between the eyes is the centre of everything
        s.flat = s.at(v); s.now = s.verts({})
        # the head's own matrix: where a point of the unturned head goes
        i = np.nonzero(base.w["head"] > .999)[0]; a, c = s.at(s.h.shape(arms=0))[i], s.now[i]; ca, cc = a.mean(0), c.mean(0)
        u, _, w = np.linalg.svd((a - ca).T @ (c - cc)); s.R = (u @ w).T; s.t = cc - s.R @ ca

    def at(s, v): return H.blend(v - s.o)
    def verts(s, expr, arms=None):
        if expr.get("eyeBlink", 0) > .9: expr = {**expr, "eyeWide": -s.p.get("rest", {}).get("eyeWide", 0)}             # shut is shut, however wide the eyes are else
        return s.at(s.h.shape(expr, turn=s.turn, arms=arms))
    def tohead(s, q): return (q - s.t) @ s.R
    def fromhead(s, q): return q @ s.R.T + s.t


def checked(q, path, shown):
    """Runs the check of the made person and writes checks/<id>.json beside the recipes."""
    b = q.b; n = 13380; at = lambda e: q.at(q.h.shape(e, arms=0)); lash = lambda s, k: b.verts(f"helper-{s}-eyelashes-{k}"); F = q.flat; mid = np.nonzero((np.abs(F[:n, 0]) < .035) & (np.abs(F[:n, 2] - q.lipz) < .16) & (F[:n, 1] < q.nose[1] + .16))[0]
    jaw = np.abs(b.target("jawOpen")[mid, 1]); from mathutils.kdtree import KDTree; k = KDTree(n); [k.insert(x, i) for i, x in enumerate(b.v[:n])]; k.balance(); near = [k.find((-x[0], x[1], x[2])) for x in b.v[:n]]
    d = dict(rest=F, poses={k_: at(e) for k_, e in POSES.items() if k_}, faces=np.array([(f + [f[-1]])[:4] for f in (b.faces[i] for i in b.group["body"][1])]), eyes={s: b.verts(f"helper-{s}-eye") for s in "lr"}, lids={s: {"up": lash(s, 2), "low": lash(s, 1)} for s in "lr"},
        lips={"up": mid[jaw < .25 * jaw.max()], "low": mid[jaw > .75 * jaw.max()]}, twin=np.array([i if dd < .01 else -1 for _, i, dd in near]), head=np.nonzero(b.w["head"][:n] > .999)[0], strands=[np.array([0.0])], person=q.p, frame=shown)
    rows = check.look(d); f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "checks", q.p["id"] + ".json"); os.makedirs(os.path.dirname(f), exist_ok=True)
    json.dump({"recipe": hashlib.sha256(open(path, "rb").read()).hexdigest(), "date": datetime.date.today().isoformat(), "rows": rows}, open(f, "w"), indent=1)
    for r in rows:
        if not r["ok"]: print("CHECK", q.p["id"], r["id"], r["value"], r["want"], "-", r["hint"])


CLOTHES = ("tee", "kurta", "shirt", "hoodie", "blazer", "drape")


def dressed(p, worn):
    """The clothes of one set of wears.json; what sits on the head, the ears and the eyes stays their own."""
    s = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "wears.json")))["sets"][worn]; return [*s[p["body"]], *(w for w in p.get("wear", []) if w["piece"] not in CLOTHES)]


def main():
    a = sys.argv[sys.argv.index("--") + 1:]; opt = {k: a[a.index(k) + 1] for k in ("--size", "--samples", "--wear") if k in a}
    p = json.load(open(a[0])); worn = opt.get("--wear")
    if worn: p["wear"] = dressed(p, worn)
    out = a[1]; poses = (dict.fromkeys(a[2].split(",")) if len(a) > 2 and not a[2].startswith("--") else [""]); w, h = map(int, opt.get("--size", "900x1200").split("x"))
    t0 = time.time(); base = H.Base(); np.random.seed(p.get("seed", 1)); S = look.scene(w, h, int(opt.get("--samples", 96)))
    q = Person(p, base); body = look.body(q); wear.dress(q, body); hair.grow(q, body); look.light(q); q.face = "--face" in a; q.shown = None
    print("built", round(time.time() - t0, 1))
    if "--blend" in a: look.rig(q, body, POSES); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, p["id"] + ".blend"))
    for n in poses:
        n = n.strip("-"); kind = n.split(":")[0]; t0 = time.time(); q.expr = POSES.get(kind, {}); look.face(q, body, q.expr); hair.face(q, body); look.camera(q, ORBIT.get(kind, 0) * (-1 if q.turn[0] > 0 else 1))
        f = os.path.join(out, p["id"] + ("-" + n if n else "") + (f"-wear-{worn}" if worn else ""))
        if kind == "maps": look.maps(q, S, f)
        elif kind == "lamps": look.lamps(q, S, f)
        else: S.render.filepath = f + ".png"; bpy.ops.render.render(write_still=True)
        if kind == "" and q.shown is None: im = bpy.data.images.load(f + ".png"); px = np.zeros(w * h * 4, "f"); im.pixels.foreach_get(px); al = px.reshape(h, w, 4)[::-1, :, 3] > .1; q.shown = {"top": float(np.nonzero(al.any(1))[0][0] / h)}; bpy.data.images.remove(im)
        print("drew", n or "plain", round(time.time() - t0, 1))

    if not worn: checked(q, a[0], q.shown)      # other clothes don't change the face that was checked


if __name__ == "__main__": main()
