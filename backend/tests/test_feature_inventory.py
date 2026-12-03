"""R152 part A: the feature list the registry reads (app/data/feature_inventory.json) covers the code exactly. No database."""
import json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FILE = os.path.join(ROOT, "backend", "app", "data", "feature_inventory.json")

def _ids():
    import app.main  # noqa: F401  (modules add their switches when they load)
    from app.user_app import SETTINGS
    from app.feature_registry import registry
    return [s["path"] for s in SETTINGS if s["path"].startswith("addons.") and s["type"] == "bool"], [k["key"] for k in registry()]

def test_all_add_ons_are_in_the_list_and_nothing_unknown():
    """A brand-new switch may be missing until the script runs again: the registry has a default for it."""
    addons, keys = _ids(); inv = json.load(open(FILE, encoding="utf-8"))
    assert set(addons) <= set(inv) and not set(inv) - set(addons) - set(keys), "run scripts/gen_feature_inventory.py"
    assert len(addons) == len(set(addons)) == 98      # R152: none of the 98 may go missing

def test_every_row_can_be_loaded():
    for k, v in json.load(open(FILE, encoding="utf-8")).items():
        assert v["category"] in ("core", "social", "utility", "future") and v["place"] and v["name"] and v["purpose"], k
        assert set(v) <= {"name", "purpose", "category", "place", "screen", "status"}, k
        assert v.get("status") in (None, "planned", "development"), k     # any other status would hide a working feature
        assert (v["category"] == "future") <= ("status" in v), k          # what isn't available always says so
        assert not re.search(r"\b(Highlights|Duets?|Remix|Streaks?|Spaces|Shorts)\b", v["name"] + " " + v["purpose"]), k

def test_protected_switches_are_core():
    from app.feature_registry import PROTECTED, NEVER_LIFTED
    inv = json.load(open(FILE, encoding="utf-8"))
    for k in PROTECTED | NEVER_LIFTED: assert inv[k]["category"] == "core", k

def test_what_the_list_says_a_screen_is_exists():
    src = "".join(open(os.path.join(d, f), encoding="utf-8").read() for d, _, fs in os.walk(os.path.join(ROOT, "mobile", "src")) for f in fs if f.endswith((".tsx", ".ts")) and "sectionSwitches" not in f)
    src += open(os.path.join(ROOT, "mobile", "App.tsx"), encoding="utf-8").read()
    for k, v in json.load(open(FILE, encoding="utf-8")).items():
        if v.get("screen"): assert re.search(rf"\b{v['screen']}\b", src), f"{k}: {v['screen']}"
