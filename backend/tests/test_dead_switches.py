"""R114 / Question 61 (vibeloop1 YES): a switch that no code reads must not look like one. admin/src/deadSwitches.ts lists the features
that no server (backend/app), app (mobile/src) or web (web/src) code reads; the admin shows them NOT CONNECTED and can't switch them.
This keeps the list true both ways: a feature that gets a reader must leave the list, one that has none must be in it.
A reader is the key as a string literal, `features…​.key`, or `features["key"]` outside the files that only DEFINE switches."""
import json, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFINE_ONLY = {"config_resolver.py", "feature_registry.py", "user_app.py", "config_seed.py"}


DEFINING = re.compile(r"""BASE\["features"\](\.setdefault|\.update|\[["'][^"']+["']\]\s*=)""")   # a key's own default line is not a reader (vibeloop2 LOW-1)
BUILT = {"game_": 'f"game_{'}   # keys read through a name built at run time: prefix -> the code that builds it (vibeloop2 LOW-2: add new ones here)


def _readers_blob() -> str:
    out = []
    for top, exts in (("backend/app", (".py",)), ("mobile/src", (".ts", ".tsx")), ("web/src", (".ts", ".tsx"))):
        for d, _, fs in os.walk(os.path.join(ROOT, top)):
            for f in fs:
                if f.endswith(exts) and f not in DEFINE_ONLY:
                    out += [ln for ln in open(os.path.join(d, f), errors="ignore").read().splitlines() if not DEFINING.search(ln)]
    out += open(os.path.join(ROOT, "mobile", "App.tsx")).read().splitlines()      # the tab bar reads switches too (chatBubble)
    return "\n".join(out)


OLD_APPS = {"demoMode": "SignIn in released apps up to android-prod-2026120202"}      # staff must still be able to switch these; off the list once no such app is in use


def dead_features(keys, blob: str, parents: dict | None = None) -> list[str]:
    """parents: key -> the keys it needs ON (feature_registry dependsOn). A key that a READ key depends on is read too (transitively):
    asked() checks it before letting the child through (vibeloop2 MED: oneTap / worthit)."""
    read = set(OLD_APPS)
    for k in keys:
        if any(k.startswith(p) and code in blob for p, code in BUILT.items()): read.add(k); continue
        e = re.escape(k)
        if re.search(r"""(["'`])(?:(?:glow|hush)\.)?%s\1|features[^\n]{0,24}\.%s\b|features\[["']%s["']\]""" % (e, e, e), blob): read.add(k)   # the per-section side ("glow.worthit") reads it too (vibeloop4)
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


def test_the_scan_finds_readers_and_non_readers():
    assert dead_features({"zzRead", "zzDead", "zzProp", "zzSide"}, 'x = feature(db, u, "zzRead")\nconst on = cfg.features?.zzProp === true\nuseFeature("glow.zzSide")') == ["zzDead"]


def test_a_parent_of_a_read_key_is_read():
    """vibeloop2 MED: oneTapFood is read and needs oneTap; oneTap is only in the dependency list, yet it is connected."""
    assert dead_features({"zzParent", "zzChild", "zzGrand"}, 'feature(db, u, "zzChild")', {"zzChild": ["zzParent"], "zzParent": ["zzGrand"]}) == []
    assert dead_features({"zzParent", "zzChild"}, "", {"zzChild": ["zzParent"]}) == ["zzChild", "zzParent"]


def test_a_default_line_is_not_a_reader():
    assert dead_features({"zzOwn"}, "") == ["zzOwn"]
    assert not DEFINING.search('x = feature(db, u, "zzOwn")') and DEFINING.search('BASE["features"].setdefault("zzOwn", False)')
