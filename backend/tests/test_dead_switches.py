"""R114 / Question 61 (vibeloop1 YES): a switch that no code reads must not look like one. admin/src/deadSwitches.ts lists the features
that no server (backend/app), app (mobile/src) or web (web/src) code reads; the admin shows them NOT CONNECTED and can't switch them.
This keeps the list true both ways: a feature that gets a reader must leave the list, one that has none must be in it.
A reader is the key as a string literal, `features…​.key`, or `features["key"]` outside the files that only DEFINE switches."""
import json, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFINE_ONLY = {"config_resolver.py", "feature_registry.py", "user_app.py", "config_seed.py"}


def _readers_blob() -> str:
    out = []
    for top, exts in (("backend/app", (".py",)), ("mobile/src", (".ts", ".tsx")), ("web/src", (".ts", ".tsx"))):
        for d, _, fs in os.walk(os.path.join(ROOT, top)):
            out += [open(os.path.join(d, f), errors="ignore").read() for f in fs if f.endswith(exts) and f not in DEFINE_ONLY]
    return "\n".join(out)


def dead_features(keys, blob: str) -> list[str]:
    dead = []
    for k in sorted(keys):
        if k.startswith("game_") and 'f"game_{' in blob: continue      # read through a built name (chat_games: f"game_{id}")
        e = re.escape(k)
        if not re.search(r"""(["'`])(?:(?:glow|hush)\.)?%s\1|features[^\n]{0,24}\.%s\b|features\[["']%s["']\]""" % (e, e, e), blob): dead.append(k)   # the per-section side ("glow.worthit") reads it too (vibeloop4)
    return dead


def test_dead_list_is_true_both_ways():
    import app.main  # noqa: F401  (every module has registered its features)
    from app.config_resolver import BASE
    src = open(os.path.join(ROOT, "admin/src/deadSwitches.ts")).read()
    listed = json.loads(re.search(r"DEAD_FEATURES: string\[\] = (\[.*?\]);", src, re.S).group(1))
    found = dead_features(BASE["features"], _readers_blob())
    assert sorted(listed) == found, f"admin/src/deadSwitches.ts must be {found}"


def test_the_scan_finds_readers_and_non_readers():
    assert dead_features({"zzRead", "zzDead", "zzProp", "zzSide"}, 'x = feature(db, u, "zzRead")\nconst on = cfg.features?.zzProp === true\nuseFeature("glow.zzSide")') == ["zzDead"]
