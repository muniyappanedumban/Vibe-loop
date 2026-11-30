"""A feature's default is decided by its own module. config_resolver's section lists (ON = as today) must never turn on a feature
that its module defaults OFF: those lists run first, so their True would win over the module's setdefault (vibeloop1, 30 Nov:
socOriginals shipped ON by mistake). Scans every app module for BASE["features"] defaults and compares with the resolved BASE."""
import pathlib, re
import app.main  # noqa: F401  (imports every module, so each registers its default)
from app.config_resolver import BASE

APP = pathlib.Path(__file__).resolve().parents[1] / "app"
PAT = [re.compile(r'\["features"\]\.setdefault\("(\w+)",\s*(True|False)\)'), re.compile(r'\["features"\]\["(\w+)"\]\s*=\s*(True|False)\b')]


def module_defaults():
    out = {}
    for f in APP.glob("*.py"):
        if f.name == "config_resolver.py": continue
        for p in PAT:
            for name, v in p.findall(f.read_text()): out.setdefault(name, set()).add((v == "True", f.name))
    return out


def test_scan_finds_the_known_off_ones():
    d = module_defaults()
    for n in ("socOriginals", "brandEnquiries", "callLinks", "safeSearch"): assert n in d, n


def test_base_keeps_each_module_default():
    bad = {n: (BASE["features"].get(n), sorted(vs)) for n, vs in module_defaults().items() if len({v for v, _ in vs}) == 1 and BASE["features"].get(n) != next(iter(vs))[0]}
    assert not bad, f"BASE differs from the module's own default: {bad}"


def test_first_release_off_names_are_not_on_by_default():
    for n in ("socOriginals", "brandEnquiries", "nearby", "callLinks"): assert BASE["features"][n] is False, n
