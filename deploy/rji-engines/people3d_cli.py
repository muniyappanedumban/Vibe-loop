#!/usr/bin/env python3
"""The 3D workshop's program: draws one of our own invented people with Blender and tools/people3d. The server calls it (backend/app/people3d.py); it fetches nothing.
  rji-people3d --data DIR --person ID --as png,blend,glb --poses plain,blink --move wave --side 900 --samples 96 --device cpu|gpu --threads N --out DIR
  rji-people3d --setup --data DIR --scripts tools/people3d --files FILES --blender BLENDER --bin FILE     copies the scripts, writes DIR/list.json and the small starter FILE
DIR holds scripts/ (a copy of tools/people3d), place.json (where Blender and its files are) and list.json (what can be drawn). Only the standard library is used."""
import argparse, ast, hashlib, json, os, re, shlex, shutil, subprocess, sys, tempfile

ID = re.compile(r"[a-z][A-Za-z0-9_]{1,30}")

WHOLE = ("glb", "gltf", "fbx", "obj", "mp4"); FIT = "body_fit.mjs"

def kinds(scripts, ffmpeg=""):
    """What these scripts can write today. A Blender file needs the part of look.py that keeps the movable face; the other 3D files need whole.py and export.py, a film also ffmpeg."""
    f = os.path.join(scripts, "look.py"); there = all(os.path.isfile(os.path.join(scripts, x)) for x in ("whole.py", "export.py", "bodyfile.py"))
    return ["png"] + (["blend"] if os.path.isfile(f) and re.search(r"^def rig\(", open(f, encoding="utf-8").read(), re.M) else []) + ([k for k in WHOLE if k != "mp4" or ffmpeg] if there else [])


def moves(scripts, node=""):
    """{id: name} of the movements: their numbers are in body_fit.mjs, which node works out."""
    if not node or not all(os.path.isfile(os.path.join(scripts, x)) for x in ("moves.py", FIT)): return {}
    sys.dont_write_bytecode = True; sys.path.insert(0, scripts); import moves as m; return m.names(os.path.join(scripts, FIT))


def poses(scripts):
    """The names in POSES and ORBIT of build.py, read without running it."""
    out = ["plain"]
    for n in ast.parse(open(os.path.join(scripts, "build.py"), encoding="utf-8").read()).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("POSES", "ORBIT") and isinstance(n.value, ast.Dict): out += [k.value for k in n.value.keys if k.value]
    return out


def listed(scripts, node="", ffmpeg=""):
    d = os.path.join(scripts, "people"); who = [f[:-5] for f in sorted(os.listdir(d)) if f.endswith(".json") and ID.fullmatch(f[:-5])]
    return {"kinds": kinds(scripts, ffmpeg), "poses": poses(scripts), "moves": list(moves(scripts, node)), "people": [{"id": i, "sha256": hashlib.sha256(open(os.path.join(d, i + ".json"), "rb").read()).hexdigest()} for i in who]}


def setup(g):
    for p, what in ((g.scripts, "tools/people3d"), (g.files, "the folder with the free body files"), (g.blender, "Blender")):
        if not p or not os.path.exists(p): sys.exit(f"Not there: {what}. Nothing was changed.")
    if not os.access(g.blender, os.X_OK) or os.path.isdir(g.blender): sys.exit("This Blender can't be started. Nothing was changed.")
    node, ffmpeg = shutil.which("node") or "", shutil.which("ffmpeg") or ""; os.makedirs(g.data, exist_ok=True); new = os.path.join(g.data, "scripts.new"); old = os.path.join(g.data, "scripts"); shutil.rmtree(new, ignore_errors=True)
    shutil.copytree(g.scripts, new, ignore=shutil.ignore_patterns("__pycache__", ".*")); fit = os.path.join(g.scripts, "../../backend/app/assets/eye", FIT)
    if os.path.isfile(fit): shutil.copyfile(fit, os.path.join(new, FIT))      # the movements
    what = listed(new, node, ffmpeg); shutil.rmtree(old, ignore_errors=True); os.replace(new, old)
    for name, v in (("place.json", {"blender": os.path.abspath(g.blender), "files": os.path.abspath(g.files), "node": node, "ffmpeg": ffmpeg}), ("list.json", what)): json.dump(v, open(os.path.join(g.data, name), "w"), indent=1)
    os.makedirs(os.path.dirname(os.path.abspath(g.bin)), exist_ok=True); me = os.path.abspath(g.bin) + ".py"; shutil.copyfile(os.path.abspath(__file__), me)
    with open(g.bin, "w") as f: f.write(f"#!/bin/sh\nexec python3 {shlex.quote(me)} \"$@\"\n")
    os.chmod(g.bin, 0o755); print(f"{len(what['people'])} people, poses: {', '.join(what['poses'])}\nFiles: {', '.join(what['kinds'])}{'' if ffmpeg else ' (no films: ffmpeg is not here)'}; movements: {len(what['moves']) or 'none, node is not here'}\nWrite these two into the admin panel, Studio Tools, Avatars, Workshop:\n  The program: {os.path.abspath(g.bin)}\n  Its folder:  {os.path.abspath(g.data)}")


def say(out, name, v):
    t = os.path.join(out, name + ".tmp"); json.dump(v, open(t, "w")); os.replace(t, os.path.join(out, name))


def draw(g):
    can = json.load(open(os.path.join(g.data, "list.json"))); place = json.load(open(os.path.join(g.data, "place.json"))); to, want = g.as_.split(","), list(dict.fromkeys(g.poses.split(","))); whole = [k for k in WHOLE if k in to]; bust = [k for k in to if k not in WHOLE]
    if not ID.fullmatch(g.person) or g.person not in {p["id"] for p in can["people"]}: sys.exit("This person is not in the list")
    if set(to) - set(can["kinds"]) or set(want) - set(can["poses"]) or g.move and g.move not in can["moves"]: sys.exit("This can't be made")
    if g.move and not whole: sys.exit("A movement needs a 3D file (GLB, GLTF, FBX, OBJ) or a film: pictures and Blender files show the poses")
    want = ["plain"] + [p for p in want if p != "plain"] if "png" in to else ["plain"]; asked = set(g.poses.split(","))      # the plain picture always comes first: the frame is checked on it
    work = tempfile.mkdtemp(dir=g.out); s = os.path.join(work, "scripts"); shutil.copytree(os.path.join(g.data, "scripts"), s); shutil.rmtree(os.path.join(s, "checks"), ignore_errors=True); recipe = os.path.join(s, "people", g.person + ".json"); FRAMES = 10
    of = (len(want) + 1 if bust else 0) + (2 if whole else 0) + (FRAMES if "mp4" in to else 0); n = 0; say(g.out, "progress.json", {"n": 0, "of": of})
    def blender(script, *a):
        nonlocal n
        cmd = [place["blender"], "-b", "--factory-startup", "--disable-autoexec", "--offline-mode", "--python-exit-code", "1", "-t", str(g.threads), "-P", os.path.join(s, script), "--", *a]
        run = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, errors="replace", env={**os.environ, "PEOPLE3D_DATA": place["files"], "PEOPLE3D_DEVICE": g.device, "PYTHONDONTWRITEBYTECODE": "1"}); base = n
        for line in run.stdout:
            print(line, end="", flush=True)
            if line.startswith(("built ", "drew ", "MADE ", "wrote ")): n += 1; base = n; say(g.out, "progress.json", {"n": n, "of": of})
            elif m := re.fullmatch(r"frame (\d+) (\d+)\s*", line): n = base + FRAMES * int(m[1]) // int(m[2]); say(g.out, "progress.json", {"n": n, "of": of})
        if run.wait(): sys.exit(run.returncode)
    names, rows, note = [], [], ""
    def checks(f): return json.load(open(f))["rows"] if os.path.isfile(f) else []
    if bust:
        blender("build.py", recipe, g.out, ",".join("" if p == "plain" else p for p in want) or "-", "--size", f"{g.side * 3 // 4}x{g.side}", "--samples", str(g.samples), *(["--blend"] if "blend" in to else []))
        names += [g.person + ("" if p == "plain" else "-" + p) + ".png" for p in want if p in asked] if "png" in to else []; names += [g.person + ".blend"] if "blend" in to else []; rows += checks(os.path.join(s, "checks", g.person + ".json"))
    if whole:      # from head to toe: made once, then moved, then written by Blender
        d = os.path.join(work, "whole"); os.mkdir(d); blender("whole.py", recipe, d, "--body"); body = next(os.path.join(d, f) for f in os.listdir(d) if f.endswith(".bin")); rows += checks(os.path.join(d, "checks.json")); more = []
        if g.move:
            sys.dont_write_bytecode = True; sys.path.insert(0, s); import moves as mv; r = mv.rows(place["node"], os.path.join(s, FIT), body, mv.names(os.path.join(s, FIT))[g.move]); more = ["--move", os.path.join(d, "move.json")]; json.dump(r, open(more[1], "w"))
            if r["props"]: note = f"This movement needs: {', '.join(r['props'])}. The film has them, the 3D files don't."
        blender("export.py", body, d, g.person, "--as", ",".join("film" if k == "mp4" else k for k in whole), "--samples", str(min(g.samples, 24)), "--device", g.device, *more); rows += checks(os.path.join(d, "file3d.json"))
        for k in whole:
            f = f"{g.person}-{k}.zip" if k in ("gltf", "obj") else f"{g.person}.{k}"
            if k == "mp4" and subprocess.run([place["ffmpeg"], "-v", "error", "-y", "-framerate", "15", "-i", os.path.join(d, g.person + "-film-%04d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-movflags", "+faststart", os.path.join(d, f)], stdin=subprocess.DEVNULL).returncode: sys.exit("The frames could not be joined to a film")
            if os.path.isfile(os.path.join(d, f)): os.replace(os.path.join(d, f), os.path.join(g.out, f))
            names.append(f)
    if gone := [x for x in names if not os.path.isfile(os.path.join(g.out, x))]: sys.exit("Not made: " + ", ".join(gone))
    say(g.out, "progress.json", {"n": of, "of": of})
    say(g.out, "result.json", {"files": names, "checks": [{"key": r["id"], "ok": r["ok"], "says": f"{r['id']}: {r['value']}, wanted {r['want']}", "todo": "" if r["ok"] else r["hint"]} for r in rows], "note": note if rows else "The scripts gave no checks."}); shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--setup", action="store_true"); a.add_argument("--as", dest="as_", default="png")
    for k, v in (("data", None), ("scripts", ""), ("files", ""), ("blender", ""), ("bin", ""), ("person", ""), ("poses", "plain"), ("move", ""), ("device", "cpu"), ("out", "")): a.add_argument("--" + k, default=v, required=v is None)
    for k, v in (("side", 900), ("samples", 96), ("threads", 0)): a.add_argument("--" + k, type=int, default=v)
    g = a.parse_args(); setup(g) if g.setup else draw(g)
