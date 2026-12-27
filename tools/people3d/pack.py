"""Makes the finished files from the big renders: python3 pack.py engines RENDERS OUT REST | busts RENDERS OUT | bodies MADE OUT | faces RENDERS OUT | wears RENDERS OUT [PLAIN] | things RENDERS OUT | checked BODIES | listed FOLDER [VERSION] | sheet OUT.png COLUMNS files...
Colours are shrunk with their see-through part taken into account, so no dark or light edge appears."""
import json, os, sys
import numpy as np
try: from PIL import Image as I
except ImportError: I = None      # inside Blender: bodies() works without it, the skin stays a png

# id in the app (backend/app/user_app.py) -> recipe
BUSTS = dict(longHair="meera", cropHair="kabir", highBun="nila", plumEnds="zoya", bigCurls="arjun", blackGlasses="dev", headphones="tara", partedFringe="ishaan", roundGlasses="riya", turban="gurbaaz", headscarf="ayesha", moustache="raghav",
             **{k: k for k in ("sideBraid", "bangs", "backCap", "ponytail", "buzzCut", "pixie", "topKnot", "halfUp", "twoBuns", "hearingAid", "stole", "shortCoils",
                             "longSleek", "curlsGlasses", "sharpBob", "longCream", "bounceCurls", "lowKnot", "pinkFringe", "longCentre", "brownWaves", "squareGlasses", "pinkDrape", "blueBun", "violetScarf", "amberShirt", "greenCurls", "sideSweep", "tallQuiff", "rustShirt", "shortFringe", "brownCurls", "forestShirt", "blueTips", "whiteShirt", "blueTurban")})
NAMES = dict(sideBraid="Kavya", bangs="Mira", backCap="Rohan", ponytail="Diya", buzzCut="Aman", pixie="Isha", topKnot="Vikram", halfUp="Anika", twoBuns="Pari", hearingAid="Neel", stole="Kiran", shortCoils="Asha",
             longSleek="Malar", curlsGlasses="Kavitha", sharpBob="Nandini", longCream="Aparna", bounceCurls="Divya", lowKnot="Chitra", pinkFringe="Imli", longCentre="Pema", brownWaves="Sana", squareGlasses="Jiya", pinkDrape="Rukmini", blueBun="Simran", violetScarf="Noor", amberShirt="Vetri", greenCurls="Surya", sideSweep="Rohit", tallQuiff="Faiz", rustShirt="Aditya", shortFringe="Tenzin", brownCurls="Joel", forestShirt="Bikram", blueTips="Yash", whiteShirt="Zuala", blueTurban="Harman")      # the others are called what their recipe is called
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


def faces(src, out):
    """Talk, blink and laugh for films, clips and stickers (backend/app/avatar_use.py), cut like the plain picture that is there already, and people.json with who it is."""
    for i, who in BUSTS.items():
        b = box(I.open(f"{src}/{who}.png").convert("RGBA"))
        for n in ("talk", "blink", "laugh"): put(small(I.open(f"{src}/{who}-{n}.png"), (512, 512), b), f"{out}/{i}-{n}.webp", 74, 26000)
    here = os.path.dirname(os.path.abspath(__file__)); rows = [{"id": i, "person": who, "name": NAMES.get(who, who.capitalize()), "alt": json.load(open(f"{here}/people/{who}.json"))["says"]} for i, who in BUSTS.items()]
    open(f"{out}/people.json", "w").write("[\n" + ",\n".join(" " + json.dumps(r) for r in rows) + "\n]\n")


def things(src, out):
    """The six festival things of things.py for the pages: 256 square, see-through."""
    for f in sorted(x for x in os.listdir(src) if x.endswith(".png")): put(small(I.open(f"{src}/{f}"), (256, 256)), f"{out}/t_{f[:-4]}.webp", 82, 14000)


def wears(src, out, plain=None):
    """The clothes of wears.json (build.py --wear) as one see-through picture for each person, to lie over all four faces: only what changed, with a hole where a mouth, an eye or a jaw moves. SRC holds the plain pictures and the poses too, or PLAIN does."""
    from PIL import ImageFilter as X
    soft = lambda m, grow, blur: np.asarray(I.fromarray((m * 255).astype("u1")).filter(X.MaxFilter(grow)).filter(X.GaussianBlur(blur))).astype("f") / 255; plain = plain or src; ids = {w: i for i, w in BUSTS.items()}
    far = lambda a, b: (np.abs(a[..., :3] * a[..., 3:] - b[..., :3] * b[..., 3:]).max(2) + np.abs(a[..., 3] - b[..., 3])); arr = lambda f: np.asarray(I.open(f).convert("RGBA")).astype("f") / 255; low = {}
    for f in sorted(x for x in os.listdir(src) if "-wear-" in x and x.endswith(".png")):
        who, wear = f[:-4].split("-wear-"); a, p = arr(f"{src}/{f}"), arr(f"{plain}/{who}.png"); moves = np.max([far(arr(f"{plain}/{who}-{n}.png"), p) for n in ("talk", "blink", "laugh")], 0)
        same = np.asarray(I.fromarray(((far(a, p) > .06) * 255).astype("u1")).filter(X.MedianFilter(5))) > 0; face = np.asarray(I.fromarray(((moves > .05) * 255).astype("u1")).filter(X.MedianFilter(5))) > 0; thick = np.asarray(I.fromarray((same * 255).astype("u1")).filter(X.GaussianBlur(9))) > 110; same &= np.asarray(I.fromarray((thick * 255).astype("u1")).filter(X.MaxFilter(15))) > 0; k = soft(same, 7, 2) * (1 - soft(face, 9, 3));      # single hairs that fell otherwise are no clothes
        poke = float(((p[..., 3] - a[..., 3]) > .5).mean())
        a[..., 3] *= k; b = box(I.open(f"{plain}/{who}.png").convert("RGBA")); g = f"{out}/{ids[who]}-wear-{wear}.webp"; put(small(I.fromarray((a * 255).round().astype("u1"), "RGBA"), (512, 512), b), g, 80, 26000); low[g] = poke; print(os.path.basename(g), os.path.getsize(g), "old clothes seen beside the new:", round(poke * 100, 2), "%")
    return low


BONES = ["pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "head"] + [b + "_" + q for q in "lr" for b in ["clavicle", "upperarm", "lowerarm", "hand", *[f"{f}_0{k}" for f in ("thumb", "index", "middle", "ring", "pinky") for k in (1, 2, 3)]]] + [b + "_" + q for q in "lr" for b in ("thigh", "calf", "foot", "ball")]      # the order of whole.py and body_fit.mjs


def bodies(src, out):
    """One small file for each whole person (whole.py): bytes LVB1, length of the list, the list, then plain number rows in the order of `rows`, then the picture of the skin. Packed with gzip.
    A shape of the face keeps only the points it moves. assets/eye/body_fit.mjs reads it."""
    import gzip, io, struct
    os.makedirs(out, exist_ok=True)
    for f in sorted(x for x in os.listdir(src) if x.endswith(".npz")):
        z = np.load(f"{src}/{f}"); info = json.loads(str(z["info"])); off = np.cumsum([0] + [x["v"] for x in info["parts"]]); k = [(json.dumps({a: b for a, b in x.items() if a not in ("n", "from", "v", "t")}) + ("\n" + x["n"] if x["n"] in ("legs", "shoe") else ""), i) for i, x in enumerate(info["parts"])]; order = sorted(range(len(k)), key=lambda i: (min(j for a, j in k if a == k[i][0]), i)); tr = np.cumsum([0] + [x["t"] for x in info["parts"]])
        mid = z["joint"][0] * [0, 0, 1]; info["eyes"] = [[e[0], e[1], round(e[2] - mid[2], 4), e[3]] for e in info["eyes"]]
        perm = np.concatenate([np.arange(off[i], off[i + 1]) for i in order]); inv = np.zeros(len(perm), int); inv[perm] = range(len(perm)); P, F, W, ao, ex = z["p"][perm] - mid, [], z["w"][perm], z["ao"][perm], z["ex"][perm]; parts = []
        for i in order:
            x = info["parts"][i]; F.append(inv[z["f"][tr[i]:tr[i + 1]]]); m = json.loads(k[i][0].split("\n")[0])
            if parts and parts[-1]["_"] == k[i][0]: parts[-1]["v"] += x["v"]; parts[-1]["t"] += x["t"]
            else: parts.append({"n": x["n"], "v": x["v"], "t": x["t"], **m, "_": k[i][0]})
        # sleeves follow the arm, not the fingers; the arm under a sleeve goes, so it can never come through the cloth when the elbow bends
        J, B_ = z["joint"] - mid, dict((b, i) for i, b in enumerate(BONES)); far = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "whole.json")))[info["id"]]["sleeve"]; v0 = 0
        for q, x in enumerate(parts):
            s = slice(v0, v0 + x["v"]); v0 += x["v"]
            if x["k"] not in ("skin", "face", "hair", "teeth", "lash"):
                for e in "lr": ix = [i for b, i in B_.items() if b.endswith("_" + e) and b.startswith(("hand", "thumb", "index", "middle", "ring", "pinky"))]; W[s, B_["lowerarm_" + e]] += W[s][:, ix].sum(1); W[np.ix_(range(s.start, s.stop), ix)] = 0
            if x["n"].startswith("tee") and any(o["n"].startswith("shirt") for o in parts):      # under an open shirt only what shows is kept
                arm_ = W[s][:, [i for b, i in B_.items() if b[:-2] in ("upperarm", "lowerarm")]].sum(1); f = np.concatenate(F); mine = (f[:, 0] >= s.start) & (f[:, 0] < s.stop); hide = np.zeros(len(P), bool); hide[s] = (ao[s] < .12) | (arm_ > .25); drop = mine & hide[f].all(1); F = [f[~drop]]; x["t"] -= int(drop.sum())
            if x["n"].startswith(("tee", "kurta", "shirt", "hoodie", "drape")): ix = [B_["thigh_l"], B_["thigh_r"]]; W[s, 0] += W[s][:, ix].sum(1) * .6; W[np.ix_(range(s.start, s.stop), ix)] *= .4      # a hem hangs from the hips, it is not pulled along by each leg
            if x["n"].startswith("dot"): P[s] += [0, 0, .022]      # clear of the skin at this fineness
            if x["k"] == "skin":
                y = P[s].copy(); k = np.zeros(len(y)); mid_ = y.copy()
                for e, sg in (("l", 1), ("r", -1)): S, E, H = (J[B_[b + e]] for b in ("upperarm_", "lowerarm_", "hand_")); a_, b_ = np.linalg.norm(E - S), np.linalg.norm(H - E); m = y[:, 0] * sg > 0; t_ = (y - S) @ (E - S) / a_ / a_; k = np.where(m, np.where(t_ < 1, t_, 1 + np.maximum((y - E) @ (H - E) / b_ / b_, 0)), k); near = np.where((t_ < 1)[:, None], S + t_[:, None] * (E - S), E + np.maximum((y - E) @ (H - E) / b_ / b_, 0)[:, None] * (H - E)); mid_ = np.where(m[:, None], near, mid_)
                thin = .42 * np.clip((far + .01 - k) / .09, 0, 1); P[s] = y + (mid_ - y) * thin[:, None]      # what is left of the arm inside a sleeve is thinner, so a bent wrist does not come through the cuff
                gone = k < far - (.16 if far > 1.7 else .03 if .65 < far < 1 else .13); f = np.concatenate(F); mine = (f[:, 0] >= s.start) & (f[:, 0] < s.stop); hide = np.zeros(len(P), bool); hide[s] = gone; drop = mine & hide[f].all(1); F = [f[~drop]]; x["t"] -= int(drop.sum())
        F = np.concatenate(F)
        for x in parts: del x["_"]
        top = np.argsort(-W, 1)[:, :3]; ww = np.take_along_axis(W, top, 1); ww = ww / ww.sum(1, keepdims=True); w8 = np.round(ww * 255).astype(int); w8[:, 0] += 255 - w8.sum(1); head = next(x for x in parts if x["k"] == "face"); h0 = sum(x["v"] for x in parts[:parts.index(head)]); special = [x["k"] == "hair" or x.get("p") == "border" for x in parts for _ in range(x["v"])]; ex = np.clip(np.round(ex[np.array(special)] * 127), -127, 127)
        S = []; blob = []
        for n in [x[2:] for x in z.files if x.startswith("s_")]:
            d = z["s_" + n][perm]; i = np.nonzero(np.abs(d).max(1) > .0035)[0]; m = float(np.abs(d).max()) or 1; S.append({"n": n, "c": len(i), "m": round(m, 5)}); blob += [i.astype("<u2"), np.round(d[i] / m * 127).astype("i1")]
        im = io.BytesIO(open(f"{src}/{info['id']}-skin.png", "rb").read())
        if I: x = I.open(im).convert("RGB"); im = io.BytesIO(); x.save(im, "WEBP", quality=86, method=6)
        rows = [np.round(P * 1800).astype("<i2"), top.astype("u1"), w8[:, :2].astype("u1"), np.clip(np.round(ao * 255), 0, 255).astype("u1"), F.astype("<u2"), np.round(z["uv"] * 65535).astype("<u2"), z["twin"].astype("<u2"), ex.astype("i1"), *blob]; assert np.abs(P).max() * 1800 < 32767
        info |= {"v": 1, "n": len(P), "t": len(F), "parts": parts, "face": h0, "uvs": len(z["uv"]), "ex": len(ex), "shapes": S, "joint": (z["joint"] - mid).round(4).tolist(), "tail": (z["tail"] - mid).round(4).tolist(), "skin": len(im.getvalue())}; info["id"] = {w: i for i, w in BUSTS.items()}.get(info["id"], info["id"]); j = json.dumps(info, separators=(",", ":")).encode(); j += b" " * (-(8 + len(j)) % 4); out_ = io.BytesIO(); out_.write(b"LVB1" + struct.pack("<I", len(j)) + j)
        for a in rows: b = a.tobytes(); out_.write(b + b"\0" * (-len(b) % 4))
        out_.write(im.getvalue()); raw = out_.getvalue(); g = gzip.compress(raw, 9, mtime=0); open(f"{out}/{info['id']}.bin", "wb").write(g); print(info["id"], len(P), len(F), len(raw), len(g), len(parts))


def checked(folder, fit=None):
    """checks/<person>-body.json for every body file of the app: its skin picture, its bones, and every movement (moves.py, needs node). Run it after bodies() and after a change of the movements."""
    import datetime, hashlib, io, bodyfile, check, moves
    here = os.path.dirname(os.path.abspath(__file__)); files = sorted(f for f in os.listdir(folder) if f.endswith(".bin")); got = moves.broken([f"{folder}/{f}" for f in files], fit or os.path.join(here, "../../backend/app/assets/eye", moves.FIT))
    for f in files:
        raw = open(f"{folder}/{f}", "rb").read(); d = bodyfile.read(f"{folder}/{f}"); m = got[d["id"]]; bad = sorted(k for k, w in m.items() if w); who = BUSTS.get(d["id"], d["id"])
        rows = check.body(d, np.asarray(I.open(io.BytesIO(d["picture"])).convert("RGB")) / 255) + [{"id": "movements", "ok": not bad, "value": len(m) - len(bad), "want": f"all {len(m)}", "hint": "Look at " + "; ".join(f"{k}: {m[k][0]}" for k in bad[:3])}]
        json.dump({"body": hashlib.sha256(raw).hexdigest(), "date": datetime.date.today().isoformat(), "rows": rows}, open(os.path.join(here, "checks", who + "-body.json"), "w"), indent=1); print(who, "good" if all(r["ok"] for r in rows) else [r for r in rows if not r["ok"]])


def listed(folder, version="1"):
    """assets.json beside CREDITS.md: one line for every picture of a person. A picture that goes away keeps its line, with retired: true."""
    f = os.path.join(folder, "assets.json"); old = {r["id"]: r for r in json.load(open(f))["assets"]} if os.path.exists(f) else {}
    here = [x.rsplit(".", 1)[0] for x in sorted(os.listdir(folder)) if x.endswith(".webp") and (x[:-5].split("-")[0] in BUSTS or x[:2] in ("p_", "n_", "d_", "l_")) or x.endswith(".bin")]; whole = any(x.endswith(".bin") for x in os.listdir(folder))
    for i in here: old[i] = {"id": i, "source": f"tools/people3d/people/{BUSTS.get(i.split('-')[0]) or i[2:].split('-')[0]}.json{' and whole.json, made' if whole else ', drawn'} by us in Blender from the MakeHuman base mesh{', skeleton, weights' if whole else ''} and shape files", "licence": "own work; base files CC0 1.0", "commercial": True, "credit": False, "version": version, "retired": False}
    for i, r in old.items(): r["retired"] = i not in here
    open(f, "w").write('{"assets": [\n' + ",\n".join(" " + json.dumps(old[i]) for i in sorted(old)) + "\n]}\n")


def sheet(out, cols, *files):
    c = int(cols); L = [I.open(f).convert("RGBA") for f in files]; w = 1900 // c; h = max(round(i.height * w / i.width) for i in L); s = I.new("RGB", (w * c, h * ((len(L) + c - 1) // c)), (52, 84, 128))
    for k, i in enumerate(L): i = i.resize((w, round(i.height * w / i.width))); s.paste(i, (k % c * w, k // c * h), i)
    s.save(out)


if __name__ == "__main__": {"engines": engines, "busts": busts, "faces": faces, "checked": checked, "bodies": bodies, "things": things, "wears": wears, "listed": listed, "sheet": sheet}[sys.argv[1]](*sys.argv[2:])
