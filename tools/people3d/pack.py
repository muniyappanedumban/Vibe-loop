"""Makes the finished files from the big renders: python3 pack.py engines RENDERS OUT REST | busts RENDERS OUT | listed FOLDER [VERSION] | sheet OUT.png COLUMNS files...
Colours are shrunk with their see-through part taken into account, so no dark or light edge appears."""
import json, os, sys
import numpy as np
from PIL import Image as I

# id in the app (backend/app/user_app.py) -> recipe
BUSTS = dict(longHair="meera", cropHair="kabir", highBun="nila", plumEnds="zoya", bigCurls="arjun", blackGlasses="dev", headphones="tara", partedFringe="ishaan", roundGlasses="riya", turban="gurbaaz", headscarf="ayesha", moustache="raghav",
             **{k: k for k in ("sideBraid", "bangs", "backCap", "ponytail", "buzzCut", "pixie", "topKnot", "halfUp", "twoBuns", "hearingAid", "stole", "shortCoils")})
POSES = {"arjun": ["blink", "talk"], "ayesha": ["blink", "talk"], "dev": ["talk"], "gurbaaz": ["laugh"], "ishaan": ["blink", "talk"], "kabir": ["back", "blink", "laugh", "side", "talk"], "meera": ["back", "blink", "laugh", "side", "talk"], "nila": ["blink", "side", "talk"], "raghav": [], "riya": ["talk"], "tara": [], "zoya": []}
SPARE = {"p_arjun-talk", "p_ishaan-blink", "p_ishaan-talk", "p_kabir-back", "p_kabir-talk", "p_nila-talk", "p_riya-talk"}      # wanted later: no engine asks for them yet


def small(im, size, box=None):
    a = np.asarray(im.convert("RGBA")).astype("f"); a[..., :3] *= a[..., 3:] / 255; p = [I.fromarray(a[..., k]).resize(size, I.LANCZOS, box) for k in range(4)]; al = np.clip(np.asarray(p[3]), 0, 255); al = np.where(al < 1.5, 0, al)
    c = np.dstack([np.clip(np.asarray(x) * 255 / np.maximum(al, 1), 0, 255) * (al > 0) for x in p[:3]]); return I.fromarray(np.dstack([c, al]).round().astype("u1"), "RGBA")


def put(im, f, q, most=None):
    while True:
        im.save(f, "WEBP", quality=q, method=6, alpha_quality=88)
        if not most or os.path.getsize(f) <= most or q < 40: return
        q -= 4


def box(im, side=1.0):
    """The square for a bust: the whole head with a little air above it, down to the chest."""
    a = np.asarray(im)[..., 3] > 25; h, w = a.shape; top = np.nonzero(a.any(1))[0][0]; low = h * .82; size = min(w, max(low - top + h * .035, w * .80)); y = max(0, top - h * .035); head = np.nonzero(a[top:int(h * .5)].any(0))[0]; mid = (head[0] + head[-1]) / 2; x = min(max(0, mid - size / 2), w - size); return (x, y, x + size, y + size)


def engines(src, out, rest):
    for d in (out, rest): os.makedirs(d, exist_ok=True)
    for who, poses in POSES.items():
        for n in ["", *poses]: f = f"p_{who}" + (f"-{n}" if n else ""); put(small(I.open(f"{src}/{who}{'-' + n if n else ''}.png"), (450, 600)), f"{rest if f in SPARE else out}/{f}.webp", 82, 30000)
    for who in ("ayesha", "dev", "gurbaaz"):
        for k, q in (("n", 88), ("d", 82)): put(small(I.open(f"{src}/{who}-{k}.png"), (450, 600)), f"{out}/{k}_{who}.webp", q)
    for who in ("kabir", "nila"):
        s = I.new("RGBA", (1200, 960))
        for j in range(14): s.paste(small(I.open(f"{src}/{who}-lamps-{j:02d}.png"), (240, 320)), (j % 5 * 240, j // 5 * 320))
        put(s, f"{out}/l_{who}.webp", 80, 52000)


def busts(src, out):
    os.makedirs(out, exist_ok=True)
    for i, who in BUSTS.items(): im = I.open(f"{src}/{who}.png").convert("RGBA"); put(small(im, (512, 512), box(im)), f"{out}/{i}.webp", 88, 39000)


def listed(folder, version="1"):
    """assets.json beside CREDITS.md: one line for every picture of a person. A picture that goes away keeps its line, with retired: true."""
    f = os.path.join(folder, "assets.json"); old = {r["id"]: r for r in json.load(open(f))["assets"]} if os.path.exists(f) else {}; back = {a: b for a, b in BUSTS.items()}
    here = [x[:-5] for x in sorted(os.listdir(folder)) if x.endswith(".webp") and (x[:-5] in BUSTS or x[:2] in ("p_", "n_", "d_", "l_"))]
    for i in here: old[i] = {"id": i, "source": f"tools/people3d/people/{back.get(i) or i[2:].split('-')[0]}.json, drawn by us in Blender from the MakeHuman base mesh and shape files", "licence": "own work; base files CC0 1.0", "commercial": True, "credit": False, "version": version, "retired": False}
    for i, r in old.items(): r["retired"] = i not in here
    open(f, "w").write('{"assets": [\n' + ",\n".join(" " + json.dumps(old[i]) for i in sorted(old)) + "\n]}\n")


def sheet(out, cols, *files):
    c = int(cols); L = [I.open(f).convert("RGBA") for f in files]; w = 1900 // c; h = max(round(i.height * w / i.width) for i in L); s = I.new("RGB", (w * c, h * ((len(L) + c - 1) // c)), (52, 84, 128))
    for k, i in enumerate(L): i = i.resize((w, round(i.height * w / i.width))); s.paste(i, (k % c * w, k // c * h), i)
    s.save(out)


if __name__ == "__main__": {"engines": engines, "busts": busts, "listed": listed, "sheet": sheet}[sys.argv[1]](*sys.argv[2:])
