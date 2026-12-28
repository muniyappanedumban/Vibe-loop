"""The written list of the pictures, letters, sounds, 3D shapes and invented people that are in the app and on our pages, with where each comes from.
  python3 backend/scripts/shipped_assets.py            writes backend/app/data/shipped_assets.json
  python3 backend/scripts/shipped_assets.py --check    says what is out of date and ends with 1
  --root DIR, --out FILE                               another copy of the repository, another place for the list
Run it from anywhere after a file in FOLDERS is added, drawn again or taken away. Only Python's own library. The server files a rights record for each line by itself (rights.file_shipped) and never approves one.
It stops with a plain sentence when a file has no owner here, when a person has no age from 18 to 30, no spoken description or no check of the present recipe, or when a recipe names a photo or an address."""
import ast, fnmatch, hashlib, json, re, struct, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.person_words import says as words  # noqa: E402

RULE = ("No photo of a real person is used or shipped. Faces are never collected from search pages, websites or social media. "
        "Pictures found online may be looked at to learn light, shape and method; nobody's face and no picture is copied.")
OUT = "backend/app/data/shipped_assets.json"; REGISTER = "docs/registers/ART_LICENCES.md"
FOLDERS = ("backend/app/assets", "backend/app/static", "mobile/assets", "admin/public", "admin/src", "landing/public", "landing/src", "web/public", "web/src")
KINDS = {".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif", ".ttf", ".otf", ".woff", ".woff2", ".wav", ".mp3", ".ogg", ".m4a", ".mp4", ".glb", ".gltf", ".fbx", ".obj", ".blend"}
LIVE, BODIES, PEOPLE, MADE = "backend/app/assets/live/a/", "backend/app/assets/live/p/", "backend/app/assets/people/", "tools/people3d/"
OURS = dict(holder="LoopVib", source="own", licence="LoopVib's own")
OPEN = dict(source="open_license", licence="SIL OFL 1.1", licenceUrl="https://openfontlicense.org")
WAITS = dict(holder="Not written down yet", source="licensed", licence="unknown", note="Where these come from is not written anywhere. Whoever made them writes it into backend/scripts/shipped_assets.py; until then nobody can approve them.")
# id, kind, title, the files, facts. The first line that fits a file has it. A line with licence "unknown" can't be approved until its maker writes the origin here.
FAMILIES = [
    ("own-stickers", "sticker", "Drawn stickers and icons", ["backend/app/assets/stickers/*.png"], dict(OURS, evidence=REGISTER)),
    ("own-guides", "image", "Drawn pictures of the shop guides", ["backend/app/assets/guides/*.png"], dict(OURS, evidence="mobile/scripts/guide-art.mjs")),
    ("festival-pictures", "image", "Festival drawings", ["backend/app/assets/live/fest/*", "backend/app/assets/festback/*", "mobile/assets/festival/*"], dict(OURS, evidence="backend/app/assets/live/g_fest.js draws them")),
    ("festival-things", "image", "Six festival things drawn in 3D", [LIVE + "t_*"], dict(OURS, evidence="tools/people3d/things.py: plain shapes written as code, drawn by us in Blender")),
    ("live-things", "image", "Things and food on the live pages", [LIVE + "o_*", LIVE + "f_*"], dict(OURS, evidence="backend/scripts/shipped_assets.py: the same files, byte for byte (26 Dec 2026), as in the owner's package loopvib-engines, stage/a; its THIRD-PARTY.md says they were made for LoopVib")),
    ("live-places", "image", "Places on the live pages", [LIVE + "s_*", LIVE + "land.webp"], dict(OURS, evidence="backend/scripts/shipped_assets.py: the same files, byte for byte (26 Dec 2026), as in the owner's package loopvib-engines, stage/a; its THIRD-PARTY.md says they were made for LoopVib")),
    ("site-backgrounds", "image", "Six backgrounds of the website", ["landing/public/ring/b_*.webp"], dict(OURS, evidence="The same files, byte for byte (26 Dec 2026), as in the owner's package loopvib-engines 2, ui/public/a; its THIRD-PARTY.md lists what comes from others and says everything else was made for LoopVib")),
    ("me3d-people", "model3d", "My 3D person: the page and our 36 moving 3D people", ["backend/app/assets/me3d/people/*.glb", "backend/app/assets/me3d/a/*.webp", "backend/app/assets/me3d/app.js"], dict(OURS, evidence="backend/app/assets/me3d/CREDITS.md: the owner's page (27 Dec 2026) and the 36 bodies of his package avatar-studio, our own work on MakeHuman data (CC0); three.js and meshoptimizer (MIT) inside app.js; portraits drawn by the page itself")),
    ("neutral-head", "model3d", "Neutral head, the start of every 3D head", ["backend/app/assets/eye/head.json"], dict(holder="Google", source="open_license", licence="Apache-2.0", licenceUrl="https://www.apache.org/licenses/LICENSE-2.0", evidence="THIRD_PARTY_NOTICES: MediaPipe canonical face model")),
    ("own-avatar-wear", "image", "Clothes and backgrounds of My own avatar", ["backend/app/data/avatar_wear.json"], dict(OURS, evidence="backend/app/data/avatar_wear.json: numbers and colours, drawn by our own code")),
    ("app-icons", "image", "LoopVib logo and app icons", ["mobile/assets/icon*.png", "mobile/assets/android-icon*.png", "mobile/assets/favicon.png", "mobile/assets/splash-icon.png", "mobile/assets/start-ring.png", "mobile/assets/notification-icon.png", "*/public/favicon.*", "*/public/apple-touch-icon.png", "landing/public/loopvib-*", "backend/app/static/*.png"], dict(OURS, evidence="scripts/brand/make_logo.py")),
    ("share-picture", "image", "Picture of the website when its link is shared", ["landing/public/og-image.png"], dict(OURS, evidence="landing/scripts/og-image.mjs")),
    ("look-sample", "image", "Small picture on which the camera shows its looks", ["mobile/assets/look-sample.jpg"], dict(OURS, licence="Own work on a CC0 body (MakeHuman)", evidence="Our invented 3D person tools/people3d/people/meera.json (live/a/p_meera.webp) before our own room live/a/s_room_day.webp, put together and made small on 27 Dec 2026. No real person")),
    ("film-grain", "texture", "Grain over a photo", ["mobile/assets/grain.png"], dict(WAITS, note="Came with the commit a4b17bdd1 (26 Dec 2026). It does not say how the grain was made.")),
    ("game-sounds", "sound", "Short game sounds", [f"mobile/assets/sounds/{n}.wav" for n in ("dice", "hit", "move", "out", "point", "win")], dict(OURS, evidence="Commit 3fdbc33a3: six short sounds made for the app")),
    ("order-ring", "other", "The ring of a new order", ["mobile/assets/sounds/ring.wav"], dict(WAITS, note="Came with the commit e9d6d8afa (16 Dec 2026). It does not say who made the sound; its format differs from our six game sounds.")),
    ("web-fonts", "font", "Manrope and Plus Jakarta Sans on our pages", ["*/src/fonts/*.woff2"], dict(OPEN, holder="The Manrope and Plus Jakarta Sans project authors", evidence="*/src/fonts/OFL-manrope.txt and OFL-plusjakartasans.txt")),
    ("own-screens", "image", "Pictures of our own app", ["admin/public/designs/*", "landing/public/screens/*", "web/public/help/*"], dict(OURS, evidence="Taken from our own app")),
    ("family-logos", "image", "Logos of the owner's other apps and of Dharmapuri", ["landing/public/brands/*"], dict(WAITS, note="Came with the first website, commit 0e614ef9b (26 Nov 2026). The site names Nxa Ride as an app of the same team; who drew the two pictures is not written.")),
    ("admin-template", "image", "Pictures left from the page template of the admin panel", ["admin/src/assets/*"], dict(WAITS, note="Came with the first commit of the admin panel, 002016b3c (16 Nov 2026), which does not say from where. No page uses them, so they can be deleted.")),
]
OLD = ("live-people-old", "image", "People on the live pages without a recipe", dict(WAITS, note="To be replaced by invented people from tools/people3d. Never offered to anybody."))
# A person is described by what can be seen, never by a state, a region or a religion.
NOT_SAID = re.compile(r"\b(indian|punjabi|tamil|telugu|bengali|marathi|gujarati|malayali|kannada|assamese|kashmiri|naga|rajasthani|bihari|goan|north|south|east|west|hindu|muslim|islam\w*|sikh|christian|buddhist|jain|parsi|caste|tribal|african|asian|caucasian|european)\b", re.I)


class Stop(Exception): pass


def sha(b: bytes) -> str: return hashlib.sha256(b).hexdigest()


def names_of(f: Path) -> dict:
    """The name table of a font: 0 whose it is, 1 name, 13 licence, 14 its address."""
    b = f.read_bytes(); n = struct.unpack(">H", b[4:6])[0]; at = next((struct.unpack(">I", b[20 + 16 * i:24 + 16 * i])[0] for i in range(n) if b[12 + 16 * i:16 + 16 * i] == b"name"), None)
    if at is None: raise Stop(f"{f.name}: this font does not say its name")
    _, count, start = struct.unpack(">HHH", b[at:at + 6]); out = {}
    for i in range(count):
        p, _e, _l, k, ln, of = struct.unpack(">6H", b[at + 6 + 12 * i:at + 18 + 12 * i]); x = b[at + start + of:at + start + of + ln]; out.setdefault(k, x.decode("utf-16-be" if p in (0, 3) else "latin1", "replace").strip())
    return out


def clean_recipe(name: str, x, path: str = "") -> None:
    """No photo goes in: no address and no file in any value. Names of face shapes are written like paths, so keys under "face" have their own rule."""
    if isinstance(x, dict):
        for k, v in x.items():
            if path == "face" and not re.fullmatch(r"[a-z]+/[A-Za-z0-9*_-]+|[A-Za-z0-9*_-]+", k): raise Stop(f"{name}: {k} is no name of a face shape")
            clean_recipe(name, v, k)
    elif isinstance(x, list):
        for v in x: clean_recipe(name, v, path)
    elif isinstance(x, str) and ("://" in x or ".." in x or x.startswith(("/", "~")) or re.search(r"\.(png|jpe?g|webp|heic|gif|mp4|mov|obj|glb|gltf|fbx|blend)$", x, re.I)): raise Stop(f"{name}: a recipe names no file and no address, but it has {x}")


def busts(root: Path) -> dict:
    """id in the avatar maker -> recipe, from the table in pack.py (read, not run)."""
    f = root / MADE / "pack.py"
    if not f.exists(): return {}
    for n in ast.parse(f.read_text("utf-8")).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "BUSTS": return eval(compile(ast.Expression(n.value), "pack.py", "eval"), {"__builtins__": {}, "dict": dict})
    return {}


def person(root: Path, pid: str, rid: str, files: list[str], row) -> dict:
    f = root / MADE / "people" / f"{rid}.json"; raw = f.read_bytes(); p = json.loads(raw); clean_recipe(rid, p); age, says = p.get("age"), str(p.get("says") or "").strip()
    if type(age) is not int or not 18 <= age <= 30: raise Stop(f"{rid}: write an age from 18 to 30 into its recipe")
    if not 10 <= len(says) <= 140: raise Stop(f"{rid}: write what can be seen into says, 10 to 140 letters")
    if m := NOT_SAID.search(says): raise Stop(f"{rid}: says names a state, a region, an origin or a religion ({m.group(0)}). Say only what can be seen")
    c = root / MADE / "checks" / f"{rid}.json"
    if not c.exists(): raise Stop(f"{rid}: it was never checked. Draw it again with tools/people3d/build.py")
    k = json.loads(c.read_text("utf-8"))
    if k.get("recipe") != sha(raw): raise Stop(f"{rid}: the recipe changed after the check. Draw it again with tools/people3d/build.py")
    checks = [{"key": r["id"], "ok": r["ok"] is True, "says": words(r["id"], r["ok"] is True), **({} if r["ok"] is True else {"todo": r["hint"]})} for r in k["rows"]]
    if (b := root / BODIES / f"{pid}.bin").exists():      # the whole person: skin picture, bones and every movement (tools/people3d/pack.py checked)
        c = root / MADE / "checks" / f"{rid}-body.json"; k2 = json.loads(c.read_text("utf-8")) if c.exists() else {}
        if k2.get("body") != sha(b.read_bytes()): raise Stop(f"{rid}: the whole body was not checked after its last change. Run python3 tools/people3d/pack.py checked {BODIES}")
        checks += [{"key": r["id"], "ok": r["ok"] is True, "says": words(r["id"], r["ok"] is True), **({} if r["ok"] is True else {"todo": r["hint"][:200]})} for r in k2["rows"]]
    # one record for each id of the avatar maker, because that is what is offered there
    return row(pid, "avatar", says[:160], files, dict(OURS, licence="Own work on a CC0 body (MakeHuman)", evidence=f"{MADE}people/{rid}.json, backend/app/assets/people/CREDITS.md"), age=age, says=says, recipe={"file": f"{MADE}people/{rid}.json", "sha256": sha(raw)}, checks=checks, checked=k.get("date"))


def build(root: Path) -> dict:
    here = [p.relative_to(root).as_posix() for d in FOLDERS if (root / d).is_dir() for p in sorted((root / d).rglob("*")) if p.is_file() and p.suffix.lower() in KINDS and "node_modules" not in p.parts]
    here += [x for f in FAMILIES for x in f[3] if "*" not in x and x.endswith(".json") and (root / x).exists()]
    left, out, art = dict.fromkeys(here), [], (root / REGISTER).read_text("utf-8")

    def row(i, kind, title, files, facts, **more):
        fs = [{"file": x, "sha256": sha(b := (root / x).read_bytes()), "bytes": len(b)} for x in sorted(files)]
        for x in files: left.pop(x, None)
        r = {"id": i, "type": kind, "title": title, "holder": "", "source": "", "licence": "", "licenceUrl": "", "credit": "", "evidence": "", "note": "", **facts, **more, "sha256": sha("".join(x["file"] + x["sha256"] for x in fs).encode()), "files": fs}
        if not r["licence"] or not r["holder"]: raise Stop(f"{i}: write whose it is and its licence")
        for k, most in (("id", 60), ("title", 160), ("holder", 160), ("licence", 80), ("licenceUrl", 300), ("credit", 300), ("evidence", 300)):
            if len(r[k]) > most: raise Stop(f"{i}: {k} is longer than {most} letters")
        return r

    def registered(x):
        if not any(fnmatch.fnmatch(x, p) for p in re.findall(r"backend/app/assets/[\w./*-]+", art)): raise Stop(f"{x}: write it into {REGISTER} first")

    book = root / "backend/app/assets/fonts/OFL.txt"; ofl = book.read_text(encoding="utf-8").splitlines() if book.is_file() and "SIL Open Font License" in book.read_text(encoding="utf-8") else []
    for x in [x for x in here if x.startswith("backend/app/assets/fonts/") and x.endswith((".ttf", ".otf"))]:
        n = names_of(root / x)
        told = next((l for l in ofl if f"({Path(x).stem.split('-')[0]}-*.ttf" in l), None)      # a font we cut smaller and gave our own name lost its licence line; the licence file beside it names its makers and the files
        if "Open Font License" not in n.get(13, "") and not told: raise Stop(f"{x}: the font does not name the SIL Open Font License. Write its licence down first")
        if "/style-" in x or "/emoji" in x: registered(x)
        out.append(row("font-" + Path(x).stem.lower(), "font", n.get(1) or Path(x).stem, [x], dict(OPEN, holder=(told or n.get(0, ""))[:160], licenceUrl=n.get(14) or OPEN["licenceUrl"], evidence="backend/app/assets/fonts/OFL.txt" if told else f"The name table inside {x}")))
    pictures = lambda rid: [x for x in here if x.startswith(LIVE) and re.fullmatch(rf"[pndl]_{re.escape(rid)}(-[a-z0-9-]+)?\.webp", x[len(LIVE):])]      # noqa: E731
    made = {p.stem for p in (root / MADE / "people").glob("*.json") if not p.name.startswith("w_")} if (root / MADE / "people").is_dir() else set(); ids = busts(root)
    for pid, rid in [*ids.items(), *((r, r) for r in sorted(made - set(ids.values())))]:
        files = [x for x in here if re.fullmatch(rf"{re.escape(PEOPLE + pid)}(-(talk|blink|laugh|wear-[A-Za-z0-9]+))?\.webp", x)] + (pictures(rid) if rid in made else [])
        site, own = f"landing/public/ring/p_{rid}.webp", f"{LIVE}p_{rid}.webp"
        if site in here and own in files:      # the website's first page shows the same person as the app, not an older 3D picture of the same name
            if (root / site).read_bytes() != (root / own).read_bytes(): raise Stop(f"{site}: not our 3D person; copy {own} over it")
            files.append(site)
        if not files: continue      # a recipe without a picture is not shipped
        if rid not in made: raise Stop(f"{pid}: its recipe {MADE}people/{rid}.json is missing")
        out.append(person(root, pid, rid, files, row))
    if lost := [x for x in left if x.startswith(PEOPLE)]: raise Stop(f"{lost[0]}: this person has no recipe in {MADE}people")
    for i, kind, title, pats, facts in FAMILIES:
        fs = [x for x in left if any(fnmatch.fnmatch(x, p) for p in pats)]
        if i == "own-stickers":
            for x in fs: registered(x)
        if fs: out.append(row(i, kind, title, fs, facts))      # a family whose files are not here (yet) is left out
    if old := [x for x in left if re.match(re.escape(LIVE) + r"[pndl]_", x)]: out.append(row(OLD[0], OLD[1], OLD[2], old, OLD[3]))
    if left: raise Stop(f"{next(iter(left))}: say in FAMILIES of backend/scripts/shipped_assets.py whose this is ({len(left)} such files)")
    out.sort(key=lambda r: (r["type"], r["id"])); return {"v": sha(json.dumps(out, sort_keys=True).encode())[:16], "rule": RULE, "assets": out}


def text(d: dict) -> str: return json.dumps({k: d[k] for k in ("v", "rule")}, ensure_ascii=False)[:-1] + ', "assets": [\n' + ",\n".join(json.dumps(r, ensure_ascii=False) for r in d["assets"]) + "\n]}\n"


def main(a: list[str]) -> int:
    root = Path(a[a.index("--root") + 1]).resolve() if "--root" in a else Path(__file__).resolve().parents[2]; out = Path(a[a.index("--out") + 1]) if "--out" in a else root / OUT
    try: t = text(build(root))
    except Stop as e: print("STOPPED:", e); return 1
    if "--check" in a:
        ok = out.exists() and out.read_text("utf-8") == t; print("The list is up to date." if ok else f"Out of date: run python3 backend/scripts/shipped_assets.py ({out.name})"); return 0 if ok else 1
    out.write_text(t, "utf-8"); print(f"{len(json.loads(t)['assets'])} records written to {out}"); return 0


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
