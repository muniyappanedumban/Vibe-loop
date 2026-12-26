"""The program of the 3D workshop (deploy/rji-engines/people3d_cli.py) with a stand-in for Blender: setting up copies only, and the contract with people3d.py holds. No database."""
import json, os, stat, subprocess, sys
from pathlib import Path
import pytest

CLI = Path(__file__).resolve().parents[2] / "deploy/rji-engines/people3d_cli.py"
BUILD = 'import bpy\nPOSES = {"": {}, "blink": {"eyeBlink": 1.0}}\nORBIT = {"side": 62}\n'
FAKE = '''#!{py}
import json, os, sys
a = sys.argv; i = a.index("--"); me = os.path.basename(a[a.index("-P")+1])
if me == "whole.py": open(a[i+2] + "/longHair.bin", "wb").write(b"LVB1"); json.dump({{"rows": [{{"id": "bones", "ok": True, "value": 1, "want": "x", "hint": ""}}]}}, open(a[i+2] + "/checks.json", "w")); print("MADE meera", flush=True); sys.exit(0)
if me == "export.py":
    out, who, kinds = a[i+2], a[i+3], a[i+5].split(","); json.dump(a[i+1:], open(os.path.join(os.path.dirname(a[0]), "export"), "w"))
    for k in kinds:
        if k == "film": [open(f"{{out}}/{{who}}-film-{{n:04d}}.png", "wb").write(b"x") for n in (1, 2)]; print("wrote", flush=True); print("frame 1 2", flush=True); print("frame 2 2", flush=True)
        else: open(f"{{out}}/{{who}}-{{k}}.zip" if k in ("gltf", "obj") else f"{{out}}/{{who}}.{{k}}", "wb").write(b"PK")
    json.dump({{"rows": [{{"id": "file3d", "ok": True, "value": 52, "want": "x", "hint": ""}}]}}, open(out + "/file3d.json", "w")); sys.exit(0)
person, out, poses = a[i+1:i+4]; me = json.load(open(person)); s = os.path.dirname(a[a.index("-P")+1]); print("built 0.1", flush=True)
if me.get("bad"): sys.exit("no memory")
json.dump([a, dict(os.environ)], open(os.path.join(os.path.dirname(a[0]), "args"), "w"))
for p in [q.strip("-") for q in poses.split(",")]: open(os.path.join(out, me["id"] + ("-" + p if p else "") + ".png"), "wb").write(b"\\x89PNG"); print("drew", p or "plain", 1, flush=True)
if "--blend" in a: open(os.path.join(out, me["id"] + ".blend"), "wb").write(b"BLENDER")
os.makedirs(s + "/checks"); json.dump({{"rows": [{{"id": "even", "ok": True, "value": 0, "want": "x", "hint": "h"}}, {{"id": "eyesShut", "ok": False, "value": 1, "want": "below 0.12", "hint": "Lower eyeWide"}}]}}, open(s + "/checks/" + me["id"] + ".json", "w"))
'''

@pytest.fixture
def shop(tmp_path):
    s = tmp_path / "people3d"; (s / "people").mkdir(parents=True); (s / "build.py").write_text(BUILD); (s / "look.py").write_text("def rig(q): pass\n"); (tmp_path / "files").mkdir(); b = tmp_path / "blender"; b.write_text(FAKE.format(py=sys.executable)); b.chmod(b.stat().st_mode | stat.S_IXUSR)
    for i, k in (("meera", {}), ("dev", {"bad": True})): (s / "people" / f"{i}.json").write_text(json.dumps({"id": i, **k}))
    args = ["--setup", "--data", tmp_path / "data", "--scripts", s, "--files", tmp_path / "files", "--blender", b, "--bin", tmp_path / "bin/rji-people3d"]; return tmp_path, args

def run(*a): return subprocess.run([str(x) for x in a], capture_output=True, text=True, timeout=60)
def draw(root, person="meera", *more):
    out = root / "out"; out.mkdir(exist_ok=True); return out, run(root / "bin/rji-people3d", "--data", root / "data", "--person", person, "--threads", 2, "--out", out, *more)

def test_setup_copies_and_lists(shop):
    root, args = shop; assert run(sys.executable, CLI, *args).returncode == 0; v = json.loads((root / "data/list.json").read_text())
    assert v["kinds"] == ["png", "blend"] and v["poses"] == ["plain", "blink", "side"] and [p["id"] for p in v["people"]] == ["dev", "meera"] and v["moves"] == []
    (root / "people3d/look.py").write_text("x = 1\n"); run(sys.executable, CLI, *args); assert json.loads((root / "data/list.json").read_text())["kinds"] == ["png"]
    (root / "blender").unlink(); r = run(sys.executable, CLI, *args); assert r.returncode and "Not there: Blender" in r.stderr and (root / "data/list.json").exists()

def test_a_drawing_follows_the_contract(shop):
    root, args = shop; run(sys.executable, CLI, *args); out, r = draw(root, "meera", "--as", "png,blend", "--poses", "blink", "--side", 400, "--move", ""); assert r.returncode == 0, r.stderr
    v = json.loads((out / "result.json").read_text()); assert v["files"] == ["meera-blink.png", "meera.blend"] and all((out / f).is_file() for f in v["files"]) and json.loads((out / "progress.json").read_text()) == {"n": 3, "of": 3}
    assert v["checks"][0] == {"key": "even", "ok": True, "says": "even: 0, wanted x", "todo": ""} and v["checks"][1]["todo"] == "Lower eyeWide"; a, env = json.loads((root / "args").read_text())
    assert "300x400" in a and "--offline-mode" in a and "--disable-autoexec" in a and env["PEOPLE3D_DEVICE"] == "cpu" and env["PEOPLE3D_DATA"] == str(root / "files"); assert not (root / "data/scripts/checks").exists()

@pytest.mark.parametrize("who,more", [("stranger", []), ("../x", []), ("meera", ["--as", "glb"]), ("meera", ["--poses", "fly"]), ("meera", ["--move", "walk"]), ("dev", [])])
def test_what_cannot_be_made_ends_with_an_error(shop, who, more):
    root, args = shop; run(sys.executable, CLI, *args); out, r = draw(root, who, *more); assert r.returncode and not (out / "result.json").exists()


# ---------- from head to toe ----------
REAL = Path(__file__).resolve().parents[2] / "tools/people3d"
@pytest.fixture
def whole(shop):
    """The same shop with the scripts for whole people, and a stand-in for node and ffmpeg on the path."""
    root, args = shop; s = root / "people3d"; [(s / f).write_text("x = 1\n") for f in ("whole.py", "export.py", "bodyfile.py")]; (s / "moves.py").write_text((REAL / "moves.py").read_text()); fit = root / "backend/app/assets/eye"; fit.mkdir(parents=True); (root / "a/b").mkdir(parents=True); s.rename(root / "a/people3d"); args[args.index("--scripts") + 1] = root / "a/people3d"
    (fit / "body_fit.mjs").write_text((REAL.parents[1] / "backend/app/assets/eye/body_fit.mjs").read_text()); tools = root / "tools"; tools.mkdir()
    for n, code in (("node", 'import sys; sys.stdin.read(); print(\'{"props": ["chair"], "frames": []}\')'), ("ffmpeg", 'import sys; open(sys.argv[-1], "wb").write(b"mp4")')): (tools / n).write_text(f"#!{sys.executable}\n{code}\n"); (tools / n).chmod(0o755)
    return root, args, {**os.environ, "PATH": f"{tools}:/usr/bin:/bin"}

def test_whole_people_as_files_with_a_movement(whole):
    root, args, env = whole; r = subprocess.run([sys.executable, str(CLI), *map(str, args)], capture_output=True, text=True, env=env); assert r.returncode == 0, r.stderr; v = json.loads((root / "data/list.json").read_text())
    assert v["kinds"] == ["png", "blend", "glb", "gltf", "fbx", "obj", "mp4"] and len(v["moves"]) >= 30 and {"wave", "handOnHeart", "workAtATable"} <= set(v["moves"]) and all(m.isalnum() and len(m) <= 21 for m in v["moves"])
    out, r = draw(root, "meera", "--as", "glb,gltf,fbx,obj,mp4", "--move", "sit"); assert r.returncode == 0, r.stderr; d = json.loads((out / "result.json").read_text())
    assert d["files"] == ["meera.glb", "meera-gltf.zip", "meera.fbx", "meera-obj.zip", "meera.mp4"] and sorted(f.name for f in out.iterdir()) == sorted([*d["files"], "progress.json", "result.json"]) and {c["key"] for c in d["checks"]} == {"bones", "file3d"} and "chair" in d["note"]
    assert json.loads((out / "progress.json").read_text()) == {"n": 12, "of": 12} and "--move" in json.loads((root / "export").read_text())
    out, r = draw(root, "meera", "--as", "png,glb"); assert r.returncode == 0 and json.loads((out / "result.json").read_text())["files"] == ["meera.png", "meera.glb"] and "--move" not in json.loads((root / "export").read_text())
    r = draw(root, "meera", "--as", "png", "--move", "sit")[1]; assert r.returncode and "A movement needs a 3D file" in r.stderr

def test_without_node_and_ffmpeg_there_are_no_movements_and_no_films(whole):
    root, args, env = whole; r = subprocess.run([sys.executable, str(CLI), *map(str, args)], capture_output=True, text=True, env={**env, "PATH": str(root)}); assert r.returncode == 0, r.stderr; v = json.loads((root / "data/list.json").read_text()); assert v["kinds"] == ["png", "blend", "glb", "gltf", "fbx", "obj"] and v["moves"] == [] and "no films" in r.stdout
