"""The program of the 3D workshop (deploy/rji-engines/people3d_cli.py) with a stand-in for Blender: setting up copies only, and the contract with people3d.py holds. No database."""
import json, os, stat, subprocess, sys
from pathlib import Path
import pytest

CLI = Path(__file__).resolve().parents[2] / "deploy/rji-engines/people3d_cli.py"
BUILD = 'import bpy\nPOSES = {"": {}, "blink": {"eyeBlink": 1.0}}\nORBIT = {"side": 62}\n'
FAKE = '''#!{py}
import json, os, sys
a = sys.argv; i = a.index("--"); person, out, poses = a[i+1:i+4]; me = json.load(open(person)); s = os.path.dirname(a[a.index("-P")+1]); print("built 0.1", flush=True)
if me.get("bad"): sys.exit("no memory")
json.dump([a, dict(os.environ)], open(os.path.join(os.path.dirname(a[0]), "args"), "w"))
for p in poses.split(","): open(os.path.join(out, me["id"] + ("-" + p if p else "") + ".png"), "wb").write(b"\\x89PNG"); print("drew", p or "plain", 1, flush=True)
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
