#!/usr/bin/env python3
"""The 3D workshop's program: draws one of our own invented people with Blender and tools/people3d. The server calls it (backend/app/people3d.py); it fetches nothing.
  rji-people3d --data DIR --person ID --as png,blend --poses plain,blink --move "" --side 900 --samples 96 --device cpu|gpu --threads N --out DIR
  rji-people3d --setup --data DIR --scripts tools/people3d --files FILES --blender BLENDER --bin FILE     copies the scripts, writes DIR/list.json and the small starter FILE
DIR holds scripts/ (a copy of tools/people3d), place.json (where Blender and its files are) and list.json (what can be drawn). Only the standard library is used."""
import argparse, ast, hashlib, json, os, re, shlex, shutil, subprocess, sys, tempfile

ID = re.compile(r"[a-z][A-Za-z0-9_]{1,30}")

def kinds(scripts):
    """What these scripts can write today. A Blender file needs the part of look.py that keeps the movable face; other 3D files and films come when the scripts can."""
    f = os.path.join(scripts, "look.py"); return ["png"] + (["blend"] if os.path.isfile(f) and re.search(r"^def rig\(", open(f, encoding="utf-8").read(), re.M) else [])


def poses(scripts):
    """The names in POSES and ORBIT of build.py, read without running it."""
    out = ["plain"]
    for n in ast.parse(open(os.path.join(scripts, "build.py"), encoding="utf-8").read()).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("POSES", "ORBIT") and isinstance(n.value, ast.Dict): out += [k.value for k in n.value.keys if k.value]
    return out


def listed(scripts):
    d = os.path.join(scripts, "people"); who = [f[:-5] for f in sorted(os.listdir(d)) if f.endswith(".json") and ID.fullmatch(f[:-5])]
    return {"kinds": kinds(scripts), "poses": poses(scripts), "moves": [], "people": [{"id": i, "sha256": hashlib.sha256(open(os.path.join(d, i + ".json"), "rb").read()).hexdigest()} for i in who]}


def setup(g):
    for p, what in ((g.scripts, "tools/people3d"), (g.files, "the folder with the free body files"), (g.blender, "Blender")):
        if not p or not os.path.exists(p): sys.exit(f"Not there: {what}. Nothing was changed.")
    if not os.access(g.blender, os.X_OK) or os.path.isdir(g.blender): sys.exit("This Blender can't be started. Nothing was changed.")
    what = listed(g.scripts); os.makedirs(g.data, exist_ok=True); new = os.path.join(g.data, "scripts.new"); old = os.path.join(g.data, "scripts"); shutil.rmtree(new, ignore_errors=True)
    shutil.copytree(g.scripts, new, ignore=shutil.ignore_patterns("__pycache__", ".*")); shutil.rmtree(old, ignore_errors=True); os.replace(new, old)
    for name, v in (("place.json", {"blender": os.path.abspath(g.blender), "files": os.path.abspath(g.files)}), ("list.json", what)): json.dump(v, open(os.path.join(g.data, name), "w"), indent=1)
    os.makedirs(os.path.dirname(os.path.abspath(g.bin)), exist_ok=True); me = os.path.abspath(g.bin) + ".py"; shutil.copyfile(os.path.abspath(__file__), me)
    with open(g.bin, "w") as f: f.write(f"#!/bin/sh\nexec python3 {shlex.quote(me)} \"$@\"\n")
    os.chmod(g.bin, 0o755); print(f"{len(what['people'])} people, poses: {', '.join(what['poses'])}\nWrite these two into the admin panel, Studio Tools, Avatars, Workshop:\n  The program: {os.path.abspath(g.bin)}\n  Its folder:  {os.path.abspath(g.data)}")


def say(out, name, v):
    t = os.path.join(out, name + ".tmp"); json.dump(v, open(t, "w")); os.replace(t, os.path.join(out, name))


def draw(g):
    can = json.load(open(os.path.join(g.data, "list.json"))); place = json.load(open(os.path.join(g.data, "place.json"))); to, want = g.as_.split(","), list(dict.fromkeys(g.poses.split(",")))
    if not ID.fullmatch(g.person) or g.person not in {p["id"] for p in can["people"]}: sys.exit("This person is not in the list")
    if g.move or set(to) - set(can["kinds"]) or set(want) - set(can["poses"]): sys.exit("This can't be made")
    want = ["plain"] + [p for p in want if p != "plain"] if "png" in to else ["plain"]; asked = set(g.poses.split(","))      # the plain picture always comes first: the frame is checked on it
    work = tempfile.mkdtemp(dir=g.out); s = os.path.join(work, "scripts"); shutil.copytree(os.path.join(g.data, "scripts"), s); shutil.rmtree(os.path.join(s, "checks"), ignore_errors=True); say(g.out, "progress.json", {"n": 0, "of": len(want) + 1})
    cmd = [place["blender"], "-b", "--factory-startup", "--disable-autoexec", "--offline-mode", "--python-exit-code", "1", "-t", str(g.threads), "-P", os.path.join(s, "build.py"), "--", os.path.join(s, "people", g.person + ".json"), g.out,
           ",".join("" if p == "plain" else p for p in want) or "-", "--size", f"{g.side * 3 // 4}x{g.side}", "--samples", str(g.samples), *(["--blend"] if "blend" in to else [])]
    run = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, errors="replace", env={**os.environ, "PEOPLE3D_DATA": place["files"], "PEOPLE3D_DEVICE": g.device, "PYTHONDONTWRITEBYTECODE": "1"}); n = 0
    for line in run.stdout:
        print(line, end="", flush=True)
        if line.startswith(("built ", "drew ")): n += 1; say(g.out, "progress.json", {"n": n, "of": len(want) + 1})
    if run.wait(): sys.exit(run.returncode)
    names = [g.person + ("" if p == "plain" else "-" + p) + ".png" for p in want if p in asked] if "png" in to else []; names += [g.person + ".blend"] if "blend" in to else []
    if gone := [x for x in names if not os.path.isfile(os.path.join(g.out, x))]: sys.exit("Not made: " + ", ".join(gone))
    f = os.path.join(s, "checks", g.person + ".json"); rows = json.load(open(f))["rows"] if os.path.isfile(f) else []
    say(g.out, "result.json", {"files": names, "checks": [{"key": r["id"], "ok": r["ok"], "says": f"{r['id']}: {r['value']}, wanted {r['want']}", "todo": "" if r["ok"] else r["hint"]} for r in rows], "note": "" if rows else "The scripts gave no checks."}); shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--setup", action="store_true"); a.add_argument("--as", dest="as_", default="png")
    for k, v in (("data", None), ("scripts", ""), ("files", ""), ("blender", ""), ("bin", ""), ("person", ""), ("poses", "plain"), ("move", ""), ("device", "cpu"), ("out", "")): a.add_argument("--" + k, default=v, required=v is None)
    for k, v in (("side", 900), ("samples", 96), ("threads", 0)): a.add_argument("--" + k, type=int, default=v)
    g = a.parse_args(); setup(g) if g.setup else draw(g)
