#!/usr/bin/env python3
"""R152 part A: the master list of every feature, made from the code (no database, nothing guessed from a document).

    cd backend && DATABASE_URL=postgresql+psycopg://x@127.0.0.1:1/vibeloop_test_none python ../scripts/gen_feature_inventory.py [report folder]

Writes backend/app/data/feature_inventory.json (read by the registry: id -> name, purpose, category, place, screen, status).
With a report folder it also writes R152_INVENTORY.md and R152_INVENTORY.json there, with every column of spec section 3.
What a person has to judge (category, place, purpose, overlaps, risks) is in feature_inventory_notes.py beside this file."""
import ast, collections, json, os, re, sys, warnings
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, "backend"), HERE]
warnings.filterwarnings("ignore")
APP = os.path.join(ROOT, "backend", "app")

def read(p):
    with open(p, encoding="utf-8") as f: return f.read()

def files(base, exts):
    for d, dirs, names in os.walk(os.path.join(ROOT, base)):
        dirs[:] = [x for x in dirs if x not in ("node_modules", "__pycache__", "dist", "build")]
        for n in sorted(names):
            if n.endswith(exts) and ".test." not in n: yield os.path.relpath(os.path.join(d, n), ROOT)

# ---------------- server code: which address reads which switch and which tables ----------------
METHODS = {"get", "post", "put", "patch", "delete", "websocket"}

def scan_server(ids, plain):
    """For each switch id: addresses, tables and files. Follows helper functions of the same file."""
    trees, tables = {}, {}
    for p in files("backend/app", (".py",)):
        if "/data/" in p or "/i18n_packs/" in p: continue
        trees[p] = t = ast.parse(read(os.path.join(ROOT, p)))
        for c in ast.walk(t):
            if isinstance(c, ast.ClassDef):
                for s in c.body:
                    if isinstance(s, ast.Assign) and getattr(s.targets[0], "id", "") == "__tablename__" and isinstance(s.value, ast.Constant): tables[c.name] = s.value.value
    hits = collections.defaultdict(lambda: {"routes": set(), "tables": set(), "files": set()})
    skip = {"backend/app/feature_registry.py", "backend/app/config_resolver.py", "backend/app/user_app.py"}
    for p, t in trees.items():
        if p in skip or "addon_settings" in p: continue
        const = {}
        for s in t.body:
            if isinstance(s, ast.Assign):
                for tg in s.targets:
                    pairs = zip(tg.elts, s.value.elts) if isinstance(tg, ast.Tuple) and isinstance(s.value, ast.Tuple) else [(tg, s.value)]
                    for a, b in pairs:
                        if isinstance(b, ast.Tuple) and b.elts: b = b.elts[0]      # CB = ("addons.hush.confessionBox", "Confession Box")
                        if isinstance(a, ast.Name) and isinstance(b, ast.Constant) and isinstance(b.value, str): const[a.id] = b.value
        fns = {f.name: f for f in ast.walk(t) if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))}
        prefix = ""
        for s in ast.walk(t):
            if isinstance(s, ast.Call) and getattr(s.func, "id", "") == "APIRouter":
                for k in s.keywords:
                    if k.arg == "prefix" and isinstance(k.value, ast.Constant): prefix = k.value.value
        short = {i.split(".")[-1]: i for i in ids if i.startswith("addons.")} if "routes_addons" in p else {}
        info = {}
        for n, f in fns.items():
            keys, tabs, calls = set(), set(), set()
            # a plain word such as "live" counts only where it is handed to a switch check; a dotted id is never anything else
            for x in ast.walk(f):
                if isinstance(x, ast.Constant) and x.value in ids and x.value not in plain: keys.add(x.value)
                if isinstance(x, ast.Name):
                    if x.id in const and const[x.id] in ids and const[x.id] not in plain: keys.add(const[x.id])
                    if x.id in tables: tabs.add(tables[x.id])
                    if x.id in fns and x.id != n: calls.add(x.id)
                if isinstance(x, ast.Attribute) and x.attr in tables: tabs.add(tables[x.attr])
                if isinstance(x, ast.Call):
                    fn = getattr(x.func, "id", getattr(x.func, "attr", ""))
                    if re.search(r"feature|flag|switch|gate|^on$|^need|^_on$|^_need|asked|enabled", fn or "", re.I) or fn in ("get",) and "feat" in ast.unparse(x.func).lower():
                        for a in [*x.args, *[k.value for k in x.keywords]]:
                            v = a.value if isinstance(a, ast.Constant) else const.get(getattr(a, "id", ""))
                            if isinstance(v, str) and v in ids: keys.add(v)
                            elif isinstance(v, str) and v in short: keys.add(short[v])    # need(db, u, "localPulse", ...)
                if isinstance(x, ast.Subscript) and "feat" in ast.unparse(x.value).lower() and isinstance(x.slice, ast.Constant) and x.slice.value in ids: keys.add(x.slice.value)
            info[n] = (keys, tabs, calls)
        whole = {k for ks, _, _ in info.values() for k in ks}
        router_keys = {a.value for s in t.body if not isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and "APIRouter" in ast.unparse(s)
                       for a in ast.walk(s) if isinstance(a, ast.Constant) and isinstance(a.value, str) and a.value in ids}
        for k in whole | router_keys: hits[k]["files"].add(p)
        for n, f in fns.items():
            addr = []
            for d in f.decorator_list:
                if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr in METHODS and d.args and isinstance(d.args[0], ast.Constant):
                    addr.append((d.func.attr.upper(), prefix + d.args[0].value))
            if not addr: continue
            seen, todo, keys, tabs = set(), [n], set(router_keys), set()
            while todo:
                m = todo.pop()
                if m in seen: continue
                seen.add(m); k, tb, c = info[m]
                keys |= k; tabs |= tb; todo += c
            for dec in f.decorator_list:
                keys |= {a.value for a in ast.walk(dec) if isinstance(a, ast.Constant) and isinstance(a.value, str) and a.value in ids and a.value not in plain}
            if sum(k.startswith("addons.") for k in keys) > 3: continue      # staff totals over a whole batch
            for k in keys:
                for m, a in addr: hits[k]["routes"].add(f"{m} {a}")
                hits[k]["tables"] |= tabs
    for p in trees:                                                  # read through a helper this scan can't follow: the file still counts
        if p in skip or "addon_settings" in p or p.endswith(("main.py", "config_seed.py", "export_tables.py")): continue
        s = read(os.path.join(ROOT, p))
        for k in ids:
            if re.search(r"[A-Z_.]", k) and (f'"{k}"' in s) or re.search(rf'": "{k}"[^\n]*\}}\.get\(', s) or f"features.{k}" in s or f'features["{k}"]' in s: hits[k]["files"].add(p)
    return hits, trees

def scan_app(ids):
    """App, website and admin files that read the switch, and the tests that name it."""
    out = collections.defaultdict(lambda: collections.defaultdict(set))
    want = {i: i.removeprefix("addons.") for i in ids}
    by = collections.defaultdict(list)
    for i, w in want.items(): by[w].append(i)
    pat = re.compile(r"(?:[.?]|['\"])((?:[A-Za-z_][\w]*)(?:\.[A-Za-z_]\w*)*)")
    for area, base, exts in (("app", "mobile/src", (".ts", ".tsx")), ("admin", "admin/src", (".ts", ".tsx")), ("web", "web/src", (".ts", ".tsx")), ("tests", "backend/tests", (".py",))):
        if not os.path.isdir(os.path.join(ROOT, base)): continue
        for p in [*files(base, exts), *(["mobile/App.tsx"] if area == "app" else [])]:
            if p.endswith(("i18n.ts", "strings.ts")): continue
            s = read(os.path.join(ROOT, p))
            for w, l in by.items():
                if w not in s: continue
                e = re.escape(w)
                ok = re.search(rf"['\"](?:addons\.|features\.)?{e}['\"]", s) if "." in w or area == "tests" else \
                    re.search(rf"(?:features|feats?|flags?|\bf)\s*(?:as any\))?[)?!]*\.{{1,2}}{e}\b|(?:[fF]eature|[fF]lag|[sS]witch|enabled|\bon)\w*\(['\"]{e}['\"]|features\??\.?\[['\"]{e}['\"]|\w+: '{e}'[,\s]|features: \['{e}|(?:flag|feature|feat|sw|k|f|need)\s*[:=]\s*['\"]{e}['\"]", s)
                if ok:
                    for i in l: out[i][area].add(p)
    return out

def labels():
    """What each switch is for: the admin panel's own words, else the comment beside its default."""
    d = {}
    for s in re.findall(r"(\w+): '((?:[^'\\]|\\.)*)'", re.search(r"const FEATURE_DESC.*?\n};", read(os.path.join(ROOT, "admin/src/App.tsx")), re.S).group(0)): d[s[0]] = re.sub(r"^(Glow|Hush) · ", "", s[1])
    for p in files("backend/app", (".py",)):
        for m in re.finditer(r'BASE\["features"\](?:\["([\w.]+)"\] = |\.setdefault\("([\w.]+)", *)(?:True|False)\)?\s*#\s*(.+)', read(os.path.join(ROOT, p))): d.setdefault(m[1] or m[2], m[3].strip())
    return d

def entries():
    """Add-on switch -> screen, title and one-line description, from the app's own add-on list."""
    e = {}
    for p in files("mobile/src/screens", (".tsx",)):
        for m in re.finditer(r"\{ (?:k: '([\w.]+)', )?route: '(\w+)', (?:icon: '\w+', )?title: (['\"])(.*?)\3, sub: (['\"])(.*?)\5([^}]*)\}", read(os.path.join(ROOT, p))):
            f = re.search(r"flag: '([\w.]+)'", m[7]); k = m[1] or (f and f[1])
            if k: e["addons." + k] = {"screen": m[2], "title": m[4], "sub": m[6], "needsConv": "needsConv: true" in m[7]}
    return e

BUSY = {"users", "dead_letters", "kv", "audit_logs", "audit", "edges", "friends", "blocks"}   # every feature touches these: they say nothing

def build():
    import feature_inventory_notes as N
    from app.main import app
    from app.config_resolver import BASE
    from app.user_app import SETTINGS
    from app.feature_registry import registry, PROTECTED, PROTECTS
    from app.flags_enforce import RULES
    addons = [s for s in SETTINGS if s["path"].startswith("addons.") and s["type"] == "bool"]
    reg = registry(); ids = [s["path"] for s in addons] + [k["key"] for k in reg]
    hits, _ = scan_server(set(ids), {k["key"] for k in reg if "." not in k["key"]})
    seen, ent = scan_app(ids), entries()
    paths = app.openapi()["paths"]
    for methods, rx, key in RULES:                                   # addresses refused by the one switch gate
        for p, ops in paths.items():
            if rx.search(re.sub(r"\{\w+\}", "x", p)):
                hits[key]["routes"] |= {f"{m.upper()} {p}" for m in ops if not methods or m.upper() in methods}; hits[key]["files"].add("backend/app/flags_enforce.py")
    from app.middleware import SCREEN_AREAS
    for pre, (_, key) in SCREEN_AREAS.items():                       # whole areas refused before any address runs
        hits[key]["routes"] |= {f"{m.upper()} {p}" for p, ops in paths.items() for m in ops if p == pre or p.startswith(pre + "/")}; hits[key]["files"].add("backend/app/middleware.py")
    screens = {}
    for m in re.finditer(r"(\w+): '([\w.]+)'", re.search(r"SECTION_SWITCH.*?\n};", read(os.path.join(ROOT, "mobile/src/lib/sectionSwitches.ts")), re.S)[0]): screens.setdefault(m[2], m[1])
    notes = {"addons." + l.split("|")[0]: l.split("|")[1:] for l in N.ADDONS.strip().splitlines()}
    rest, head = {}, None
    for l in N.REST.strip().splitlines():
        if l.startswith("["): head = l[1:-1].split("|"); continue
        k, name, what = l.split("|"); rest[k] = (*head, name, what)
    games = {"game_" + g["id"]: g["name"] for f in ("games16.json", "games30.json") for g in json.load(open(os.path.join(APP, "data", f), encoding="utf-8")) if isinstance(g, dict)}
    tests = {p: read(os.path.join(ROOT, p)) for p in files("backend/tests", (".py",))}
    out = []
    missing = [i for i in ids if i not in notes and i not in rest and not i.startswith("game_")]
    if missing: raise SystemExit("Not in feature_inventory_notes.py yet: " + ", ".join(missing))
    regd = {k["key"]: k for k in reg}
    for i in ids:
        h, a = hits.get(i, {"routes": set(), "tables": set(), "files": set()}), seen[i]
        on = next((bool(s["default"]) for s in addons if s["path"] == i), None); r = regd.get(i, {})
        if on is None: on = r["default"]
        if i in notes:
            cat, place, over, risk = notes[i]; lab = next(s["label"] for s in addons if s["path"] == i)
            name, what = re.match(r"Add-on: (.*?) \((.*)\)$", lab).groups(); what = what[0].upper() + what[1:]
            hush, glow = i.startswith("addons.hush."), i.startswith("addons.glow.")
            risk = "People's own lists and notes; nothing unusual" if risk == "S" else risk[0].upper() + risk[1:]
        else:
            cat, place, name, what = rest.get(i) or ("B", "Messages", games.get(i, i[5:].capitalize()), "A game to play in a chat")
            over, mod = N.OVERLAPS.get(i, ""), r.get("module")
            hush, glow = mod != "glow", mod != "hush"
            if i.startswith("game_"): glow = False
            risk = {"protected": "Protects people: never part of a bulk OFF", "money": "Money: needs the owner's approval"}.get(r.get("sensitivity"), "") or ("Protects people: never part of a bulk OFF" if i in PROTECTED | PROTECTS else "")
        files_ = sorted(h["files"] | a["app"] | a["web"])
        stems = {re.sub(r"/?\{.*", "", x.split(" ")[1]) for x in h["routes"]}; stems = {s for s in stems if s.count("/") > 1}
        t = sorted(set(a["tests"]) | {p for p, s in tests.items() if any(x in s for x in stems)})
        read_ = bool(files_) or i in screens or i.startswith("game_")          # does anything look at this switch?
        built = read_ or i not in N.NAMES_ONLY
        why = (N.WAITS.get(i) or N.WAITS.get(place)) if cat == "D" else None
        if cat == "D" and not why: raise SystemExit(f"{i}: category D needs a reason in WAITS")
        status = "development" if cat == "D" and built else "planned" if not built else "active" if on else "ready"
        e = ent.get(i, {})
        out.append({"id": i, "name": name, "purpose": what, "category": cat, "place": place, "screen": e.get("screen") or screens.get(i, ""), "status": status,
                    "files": files_, "routes": sorted(h["routes"]), "tables": sorted(h["tables"] - BUSY), "on": on,
                    "visible": "Nobody (switch is OFF)" if not on else "Everybody who may use its section" if built else "Nobody (nothing is built)",
                    "working": ("Not built: a name only" if not built else "The code never looks at this switch, so it does nothing" if not read_ else ("Built" + (f"; {len(t)} test file{'s' if len(t) != 1 else ''}" if t else "; no server test names it"))), "tests": t,
                    "duplicates": over, "availability": why and "Not yet: " + why or {"A": "Everybody", "B": "Optional, inside " + place, "C": "Optional, under Extensions"}.get(cat, ""),
                    "adminControls": "User App Settings, Switch Desk" if i in notes else "Switch Desk (mode, hold, rollout, schedule)",
                    "userControls": "None yet (R152 part D adds on, off and hide)" if i in notes else "Where its own page has one",
                    "hush": hush, "glow": glow, "security": risk, "external": N.EXTERNAL.get(i) or (why if place in ("OneTap", "Money") else "") or "None", "dependsOn": r.get("dependsOn", []), "switchRead": read_})
    core = []
    for l in N.CORE.strip().splitlines():
        name, place, what, rx = l.split("|", 3)
        core.append({"name": name, "place": place, "purpose": what, "routes": sorted(f"{m.upper()} {p}" for p, ops in paths.items() for m in ops if re.search(rx, p) and not p.startswith("/admin"))})
    return out, core, len(paths)

LOAD = {"A": "core", "B": "social", "C": "utility", "D": "future"}
def loadable(rows):
    """The registry's file. A status is given only where a feature isn't ready: any other status there would hide it from people."""
    return {r["id"]: {"name": r["name"], "purpose": r["purpose"], "category": LOAD[r["category"]], "place": r["place"], **({"screen": r["screen"]} if r["screen"] else {}),
                      **({"status": r["status"]} if r["status"] in ("planned", "development") else {})} for r in rows}

def markdown(rows, core, npaths, rev):
    ad = [r for r in rows if r["id"].startswith("addons.")]; n = collections.Counter
    cell = lambda v: str(v).replace("|", "/").replace("\n", " ")
    few = lambda l, k=3: ", ".join(l[:k]) + (f" and {len(l) - k} more" if len(l) > k else "") if l else "none"
    o = ["# R152 master inventory of every feature", "",
         f"Made by `scripts/gen_feature_inventory.py` from the code of `{rev}`. Every address and table is in R152_INVENTORY.json; the registry's file is `backend/app/data/feature_inventory.json`.", "",
         "ON and OFF are the code's defaults. An admin may have set something else in the database, which this script never reads. \"Built\" means code exists and tests name it; it doesn't mean somebody tried it on a phone.", "",
         "## Counts", "", "| | All | ON | OFF |", "|---|---|---|---|",
         *[f"| {t} | {len(x)} | {sum(r['on'] for r in x)} | {sum(not r['on'] for r in x)} |" for t, x in (("Add-ons", ad), ("Add-ons, Glow", [r for r in ad if r["glow"]]), ("Add-ons, Hush", [r for r in ad if r["hush"]]), ("All other switches", [r for r in rows if r not in ad]), ("Together", rows))],
         "", f"Core parts without a switch: {len(core)}. Addresses on the server: {npaths}.", "", "| Category | Add-ons | Other switches |", "|---|---|---|",
         *[f"| {c} {t} | {n(r['category'] for r in ad)[c]} | {n(r['category'] for r in rows if r not in ad)[c]} |" for c, t in (("A", "Core social"), ("B", "Social extension"), ("C", "Optional extension"), ("D", "Kept, not available yet"))], ""]
    odd = [r for r in rows if r["category"] == "D" and r["on"]]
    o += ["## Not ready, but the switch is ON today", "", "Nothing was changed. Payment features are also held by the OFF payment master.", "", *[f"- **{r['name']}** (`{r['id']}`): {r['availability'][9:]}" for r in odd], ""]
    o += ["## Switches the code never looks at", "", "The feature itself may work; turning this switch ON or OFF changes nothing.", "", ", ".join(f"`{r['id']}`" for r in rows if r["status"] != "planned" and not r["switchRead"]) or "None", ""]
    o += ["## Names with nothing built behind them", "", ", ".join(f"`{r['id']}`" for r in rows if r["status"] == "planned") or "None", ""]
    H = "| ID | Name | What it is for | Cat. | Place | Now | State | Screen | Addresses | Tables | Files | Overlaps with | Availability | Admin controls | User controls | Hush | Glow | Security | Needs from outside |"
    for t, x in (("The 98 add-ons" if len(ad) == 98 else f"The {len(ad)} add-ons", ad), ("All other switches", [r for r in rows if r not in ad])):
        o += [f"## {t}", "", H, "|" + "---|" * 19]
        o += ["| " + " | ".join(cell(v) for v in (f"`{r['id']}`", r["name"], r["purpose"], r["category"], r["place"], "ON" if r["on"] else "OFF", f"{r['status']}. {r['working']}", r["screen"] or "none", few(r["routes"]), few(r["tables"]), few([os.path.basename(f) for f in r["files"]], 2),
              r["duplicates"] or "none", r["availability"], r["adminControls"], r["userControls"], "yes" if r["hush"] else "no", "yes" if r["glow"] else "no", r["security"] or "nothing unusual", r["external"])) + " |" for r in x] + [""]
    o += ["## Core parts without a switch", "", "They can't be switched off by a bulk OFF.", "", "| Name | Place | What it is for | Addresses |", "|---|---|---|---|", *[f"| {c['name']} | {c['place']} | {c['purpose']} | {few(c['routes'], 6)} |" for c in core], ""]
    return "\n".join(o)

if __name__ == "__main__":
    import subprocess
    rows, core, npaths = build()
    dump = lambda p, d: open(p, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=1) + "\n")
    dump(os.path.join(APP, "data", "feature_inventory.json"), loadable(rows))
    if len(sys.argv) > 1:
        rev = subprocess.run(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
        dump(os.path.join(sys.argv[1], "R152_INVENTORY.json"), {"rev": rev, "features": rows, "core": core})
        open(os.path.join(sys.argv[1], "R152_INVENTORY.md"), "w", encoding="utf-8").write(markdown(rows, core, npaths, rev))
    print(len(rows), "features written")
    os._exit(0)   # the server's background jobs would keep the process alive
