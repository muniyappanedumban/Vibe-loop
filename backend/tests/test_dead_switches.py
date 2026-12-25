"""R114 / Question 61 (vibeloop1 YES): a switch that no code reads must not look like one. admin/src/deadSwitches.ts lists the features
that no server (backend/app), app (mobile/src) or web (web/src) code reads; the admin shows them NOT CONNECTED and can't switch them.
This keeps the list true both ways: a feature that gets a reader must leave the list, one that has none must be in it.
A reader is the key as a string literal, `features…​.key`, or `features["key"]` outside the files that only DEFINE switches."""
import json, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFINE_ONLY = {"config_resolver.py", "feature_registry.py", "user_app.py", "config_seed.py",
               "next_phase.py", "feature_controls.py",      # lists of ideas and of controls: naming a switch there gates nothing (26 Dec: three switches looked alive because of them)
               "defaultFeatures.ts"}      # the app's built-in "ON as shipped" table: it sets starting values and gates nothing (R114: switches with no reader stay not connected)


DEFINING = re.compile(r"""BASE\["features"\](\.setdefault|\.update|\[["'][^"']+["']\]\s*=)""")   # a key's own default line is not a reader (vibeloop2 LOW-1)
BUILT = {"game_": 'f"game_{', "pay_": 'f"pay_{'}   # keys read through a name built at run time: prefix -> the code that builds it (vibeloop2 LOW-2: add new ones here)


def _readers_blob() -> str:
    out = []
    for top, exts in (("backend/app", (".py",)), ("mobile/src", (".ts", ".tsx")), ("web/src", (".ts", ".tsx")), ("landing/src", (".ts", ".tsx"))):
        for d, _, fs in os.walk(os.path.join(ROOT, top)):
            for f in fs:
                if f.endswith(exts) and f not in DEFINE_ONLY:
                    out += [ln for ln in open(os.path.join(d, f), errors="ignore").read().splitlines() if not DEFINING.search(ln)]
    out += open(os.path.join(ROOT, "mobile", "App.tsx")).read().splitlines()      # the tab bar reads switches too (chatBubble)
    return "\n".join(out)


OLD_APPS = {"demoMode": "SignIn in released apps up to android-prod-2026120202"}      # staff must still be able to switch these; off the list once no such app is in use
OLD_APPS["adminMenu14"] = "the admin pages themselves (admin/src/App.tsx): the order of the menu, nothing a person's app or the server asks"
OLD_APPS["adminSavedFilters"] = "the admin pages themselves (admin/src/App.tsx SavedFilterBar): saved table filters, nothing a person's app or the server asks"


QUOTED = re.compile(r"""(?=(["'`])((?:glow|hush)\.)?([\w.]+)\1)""")      # lookahead: overlapping quotes are all seen, as re.search per key saw them
INDEXED = re.compile(r"""features\[["']([\w.]+)["']\]""")
ALIASED = re.compile(r"""\w\??\.(\w+)\s*[!=]==\s*(?:true|false)\b""")      # the features object under a short name: `f?.adsManagerApp === true` (audit 13 Dec: this shape was missed)


def _found(blob: str) -> set[str]:
    """Every key the three reader shapes name, in ONE pass each over the blob (CI: per-key searches took over 120 s).
    The same shapes as before: "key" / 'glow.key' / `key`; features…(≤24 chars on the line).key followed by a word boundary; features["key"]."""
    out = set()
    for q, side, k in QUOTED.findall(blob): out.add(k); out.add(side + k)      # "glow.worthit" names worthit, and glow.worthit as written
    for m in re.finditer(r"features", blob):
        end = blob.find("\n", m.end()); window = blob[m.end(): (len(blob) if end < 0 else end)]
        for i in [j for j in range(min(25, len(window))) if window[j] == "."]:      # every dot the old [^\n]{0,24}\. could stop at
            t = re.match(r"[\w.]+", window[i + 1:])
            if not t: continue
            tok = t.group(0)
            for n, ch in enumerate(tok):      # every prefix that ends where \b would: before a dot, or at the token's end
                if ch == "." and n: out.add(tok[:n])
            out.add(tok.rstrip("."))
    out |= set(INDEXED.findall(blob))
    out |= set(ALIASED.findall(blob))
    return out


def dead_features(keys, blob: str, parents: dict | None = None) -> list[str]:
    """parents: key -> the keys it needs ON (feature_registry dependsOn). A key that a READ key depends on is read too (transitively):
    asked() checks it before letting the child through (vibeloop2 MED: oneTap / worthit)."""
    read = set(OLD_APPS); found = _found(blob)
    for k in keys:
        if any(k.startswith(p) and code in blob for p, code in BUILT.items()): read.add(k); continue
        if re.fullmatch(r"[\w.]+", k):
            if k in found: read.add(k)
            continue
        e = re.escape(k)      # a key with other characters (none today): the old search, for that key only
        if re.search(r"""(["'`])(?:(?:glow|hush)\.)?%s\1|features[^\n]{0,24}\.%s\b|features\[["']%s["']\]""" % (e, e, e), blob): read.add(k)
    todo = list(read)
    while todo:
        for p in (parents or {}).get(todo.pop(), []):
            if p not in read: read.add(p); todo.append(p)
    return sorted(k for k in keys if k not in read)


def test_dead_list_is_true_both_ways():
    import app.main  # noqa: F401  (every module has registered its features)
    from app.config_resolver import BASE
    src = open(os.path.join(ROOT, "admin/src/deadSwitches.ts")).read()
    listed = json.loads(re.search(r"DEAD_FEATURES: string\[\] = (\[.*?\]);", src, re.S).group(1))
    from app.feature_registry import registry
    parents = {r["key"]: list(r.get("dependsOn") or []) for r in registry()}
    found = dead_features(BASE["features"], _readers_blob(), parents)
    assert sorted(listed) == found, f"admin/src/deadSwitches.ts must be {found}"


# Built on the server, but no screen asks for it yet: the switch and the address of its part. Only these may say "ready": false in switch_lines.json.
WAITING = {"townLibrary": r"/towns/[^\s\"'`]*/library", "districtInvites": r"/invites/districts", "invitePoints": r"/me/invite/points",
           "affiliateUpiDirect": r"/affiliate/owed", "linkShopPrice": r"/me/links/shop-price"}


def test_not_built_says_the_truth():
    """26 Dec: 109 parts that were built stood in Launch control and Find helper as "not built yet": the flag was typed once and nobody took it out.
    Now it goes with the code: a screen that asks for the part makes this red until the flag is out, and a flag needs its line here."""
    import app.main  # noqa: F401
    import app.feature_center as FC
    from app.feature_registry import registry
    lines = FC.switch_lines(); marked = {k for k, v in lines.items() if v.get("ready") is False}
    assert marked == set(WAITING), f"marked not built, without an address in WAITING, or the other way round: {sorted(marked ^ set(WAITING))}"
    served = _readers_blob(); screens = []
    for top in ("mobile/src", "web/src", "landing/src", "admin/src/pages"):
        for d, _, fs in os.walk(os.path.join(ROOT, top)): screens += [open(os.path.join(d, f), errors="ignore").read() for f in fs if f.endswith((".ts", ".tsx"))]
    blob = "\n".join(screens)
    for k, at in WAITING.items():
        assert re.search(r'@router\.\w+\("' + at, served), f"{k}: the server has no {at}"
        assert not re.search(at, blob), f'{k}: a screen asks for it now. Take "ready": false out of switch_lines.json and the line out of WAITING'
    assert not [k for k in lines if k not in {e["key"] for e in registry()}], "a line for a switch that does not exist"
    assert not [k for k, v in lines.items() if k not in marked and re.search(r"next phase|not built", v["line"], re.I)], "a built part says it is not built"


def test_the_scan_finds_readers_and_non_readers():
    assert dead_features({"zzRead", "zzDead", "zzProp", "zzSide"}, 'x = feature(db, u, "zzRead")\nconst on = cfg.features?.zzProp === true\nuseFeature("glow.zzSide")') == ["zzDead"]


def test_a_read_through_a_short_name_counts():
    """The features object held in a variable: mobile/src/ads/section.ts reads `f?.adsManagerApp === true`. A plain field of another object does not count without the comparison."""
    assert dead_features({"zzAlias", "zzNot", "zzField"}, "const on = f?.zzAlias === true && open;\nif (cfg.zzNot !== false) go();\nconst n = row.zzField + 1;") == ["zzField"]


def test_a_parent_of_a_read_key_is_read():
    """vibeloop2 MED: oneTapFood is read and needs oneTap; oneTap is only in the dependency list, yet it is connected."""
    assert dead_features({"zzParent", "zzChild", "zzGrand"}, 'feature(db, u, "zzChild")', {"zzChild": ["zzParent"], "zzParent": ["zzGrand"]}) == []
    assert dead_features({"zzParent", "zzChild"}, "", {"zzChild": ["zzParent"]}) == ["zzChild", "zzParent"]


def test_a_default_line_is_not_a_reader():
    assert dead_features({"zzOwn"}, "") == ["zzOwn"]
    assert not DEFINING.search('x = feature(db, u, "zzOwn")') and DEFINING.search('BASE["features"].setdefault("zzOwn", False)')


def test_planned_switches_are_not_already_on_the_server():
    """L1792: a name the server registry knows is a real switch; it must leave PLANNED_SWITCHES (it was shown NOT CONNECTED by mistake)."""
    import app.main  # noqa: F401
    from app.feature_registry import registry
    src = open(os.path.join(ROOT, "admin/src/deadSwitches.ts")).read()
    planned = set(re.findall(r"^  (\w+): '", src.split("PLANNED_SWITCHES", 1)[1], re.M))
    assert planned and not planned & {r["key"] for r in registry()}
