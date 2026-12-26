"""The 3D people's recipes (tools/people3d): grown-ups, dressed, described without guesses, and each checked after its last change. The check itself finds a broken face."""
import hashlib, importlib.util, json, re
from pathlib import Path
import pytest

np = pytest.importorskip("numpy")
D = Path(__file__).resolve().parents[2] / "tools/people3d"
RECIPES = sorted((D / "people").glob("*.json"))
spec = importlib.util.spec_from_file_location("people3d_check", D / "check.py"); C = importlib.util.module_from_spec(spec); spec.loader.exec_module(C)


def test_every_recipe_is_a_dressed_grown_up_and_was_checked():
    assert len(RECIPES) == 24
    for f in RECIPES:
        p = json.loads(f.read_text()); assert p["id"] == f.stem and 18 <= p["age"] <= 30 and p["headSize"] <= 1.15, f.stem
        assert {w["piece"] for w in p["wear"]} & {"tee", "kurta", "shirt", "hoodie"} and not re.search(r"hindu|muslim|sikh|christian|tamil|punjabi|hijab|north|south", p["says"].lower()), f.stem
        c = json.loads((D / "checks" / f.name).read_text()); assert c["recipe"] == hashlib.sha256(f.read_bytes()).hexdigest(), f"{f.stem}: draw it again, the recipe changed after the check"
        assert all(r["ok"] for r in c["rows"]) and {"eyesSame", "eyesOpen", "lidsOnEyes", "mouthShut", "even", "finite", "flat", "adult", "dressed"} <= {r["id"] for r in c["rows"]}, (f.stem, [r for r in c["rows"] if not r["ok"]])


def head():
    """A small stand-in for a head: two eyes with lids, two lips and a skin of one square on each side."""
    ball = np.array([[np.sin(a) * np.cos(b), -np.cos(a), np.sin(a) * np.sin(b)] for a in np.linspace(.2, 1.4, 5) for b in np.linspace(0, 6, 9)]) * .16; pts, eyes, lids = [], {}, {}
    def add(x): i = np.arange(sum(map(len, pts)), sum(map(len, pts)) + len(x)); pts.append(np.asarray(x, float)); return i
    for s, x in (("l", .3), ("r", -.3)):
        c = np.array([x, -.8, 0]); eyes[s] = add(ball + c); arc = lambda z: [c + np.array([u, -.14, z]) for u in np.linspace(-.05, .05, 5)]; lids[s] = {"up": add(arc(.09)), "low": add(arc(-.09))}
    up, low = add([[0, -.9, -.50]]), add([[0, -.9, -.52]]); skin = add([[.2, 0, 0], [.7, 0, 0], [.7, 0, .5], [.2, 0, .5], [-.2, 0, 0], [-.7, 0, 0], [-.7, 0, .5], [-.2, 0, .5]]); v = np.concatenate(pts); twin = np.full(len(v), -1); twin[skin] = np.r_[skin[4:], skin[:4]]
    talk, blink = v.copy(), v.copy(); talk[low] -= [0, 0, .1]
    for s in "lr": blink[lids[s]["up"], 2] = -.09
    return dict(rest=v, poses={"talk": talk, "blink": blink}, faces=np.array([skin[:4], skin[4:]]), eyes=eyes, lids=lids, lips={"up": up, "low": low}, twin=twin, head=skin, strands=[], frame={"top": .1}, person={"age": 22, "headSize": 1.1, "eyeSize": 1.4, "wear": [{"piece": "tee"}], "says": "Short hair and a blue top"}), skin


def bad(d): return {r["id"] for r in C.look(d) if not r["ok"]}


def test_the_check_passes_a_good_head_and_names_each_fault():
    d, skin = head(); assert bad(d) == set()
    d, _ = head(); d["poses"]["blink"] = d["rest"].copy(); assert bad(d) == {"eyesShut"}
    d, _ = head(); d["rest"][d["lips"]["low"]] -= [0, 0, .1]; assert "mouthShut" in bad(d)
    d, skin = head(); d["rest"][skin[1]] += [.2, 0, 0]; d["poses"] = {}; assert bad(d) == {"even"}
    d, skin = head(); d["faces"][0] = skin[0]; assert bad(d) == {"flat"}
    d, _ = head(); d["person"].update(age=16, wear=[]); assert bad(d) == {"adult", "dressed"}
    d, _ = head(); d["frame"] = {"top": 0}; assert bad(d) == {"frame"}


# ---------- from head to toe ----------
def stands():
    """Two bones, one over the other, and a point on each; a picture of one skin colour."""
    d = dict(W=np.eye(2), p=np.array([[0, .5, 0], [0, 4.5, 0.]]), J=np.array([[0, 0, 0], [0, 4., 0]]), T=np.array([[0, 1, 0], [0, 5., 0]])); return d, np.full((512, 512, 3), .6)


def test_the_check_of_a_whole_person_names_each_fault():
    say = lambda d, im: {r["id"]: r["hint"] for r in C.body(d, im) if not r["ok"]}      # noqa: E731
    d, im = stands(); assert say(d, im) == {}
    im[:, 0] = .1; assert "around()" in say(d, im)["skinPicture"]; im[:] = .6; im[:40, :40] = 1; assert "too light" in say(d, im)["skinPicture"]; im[:40, :40] = 0; assert "painted()" in say(d, im)["skinPicture"]; assert "512" in say(d, im[:200])["skinPicture"]
    d, im = stands(); d["W"] = d["W"][::-1]; assert "far away" in say(d, im)["bones"]; d, im = stands(); d["W"] = d["W"] * .8; assert "bones" in say(d, im)


def test_every_whole_person_of_the_app_was_checked_and_all_movements_work():
    import sys
    sys.path.insert(0, str(D)); import bodyfile, moves, pack
    app = D.parents[1] / "backend/app"; ids = moves.names(app / "assets/eye/body_fit.mjs"); from app.user_app import AVATAR_MOVES; assert list(ids.values()) == AVATAR_MOVES
    for f in (app / "assets/live/p").glob("*.bin"):
        c = json.loads((D / f"checks/{pack.BUSTS[f.stem]}-body.json").read_text()); assert c["body"] == hashlib.sha256(f.read_bytes()).hexdigest(), f"{f.stem}: python3 tools/people3d/pack.py checked backend/app/assets/live/p"; assert {r["id"]: r["ok"] for r in c["rows"]} == {"skinPicture": True, "bones": True, "movements": True}
    b = bodyfile.read(app / "assets/live/p/longHair.bin"); assert b["W"].shape == (b["n"], 52) and np.abs(b["W"].sum(1) - 1).max() < 1e-6 and len(b["shape"]) == 12 and bodyfile.PARENT[0] is None and all(p in pack.BONES for p in bodyfile.PARENT[1:]) and b["f"].max() < b["n"]


def test_every_set_of_clothes_can_be_drawn_and_chosen():
    """wears.json: the ids are clothes of the avatar maker, the people have a recipe, and each piece is one that wear.py knows how to cut."""
    w = json.loads((D / "wears.json").read_text()); known = {c["id"] for c in json.loads((D.parents[1] / "backend/app/data/avatar_wear.json").read_text())["clothes"]}; cut = set(re.findall(r"(\w+)=\w+", re.search(r"^PIECES = dict\((.*)\)$", (D / "wear.py").read_text(), re.M)[1]))
    assert set(w["sets"]) <= known and len([s for s in w["sets"].values() if s["for"] == "festival"]) >= 5 and all(s["for"] in w["who"] and {p["piece"] for b in ("female", "male") for p in s[b]} <= cut for s in w["sets"].values())
    assert len(w["who"]["festival"]) >= 6 and all((D / "people" / f"{i}.json").exists() for l in w["who"].values() for i in l)
