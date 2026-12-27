"""The social engines page (owner 26 Dec): every switch OFF, a line for each, settings with limits, and the phone's copy of the values."""
import json, re
from pathlib import Path
from app import social_engines as S, user_app as UA
from app.config_resolver import BASE
from app.feature_registry import META

ROOT = Path(__file__).resolve().parents[2]


def test_every_switch_is_off_and_known():
    lines = json.loads((ROOT / "backend/app/data/switch_lines.json").read_text())
    assert len(S.NEW_KEYS) == len(set(S.NEW_KEYS))
    for n, k, group, module, kind, needs, name, line in S.ENGINES:
        assert BASE["features"][k] is False and META[k][1] == "vibeloop10" and all(d in META for d in needs), k
        assert 3 <= len(name) <= 40 and 10 <= len(line) <= 140 and lines[k] == {"name": name, "line": line}, k


def test_settings_have_limits_and_reach_the_app():
    have = {s["path"]: s for s in UA.SETTINGS}; names = [o[1] for o in S.OPTIONS]; assert len(names) == len(set(names))
    for k, s, label, kind, default, help, more in S.OPTIONS:
        r = have["defaults.social." + s]; assert k in S.NEW_KEYS and r["enforced"] and r["type"] == kind
        if kind == "int": assert more["min"] <= default <= more["max"], s
        if kind in ("enum", "multi"): assert (default in more["options"]) if kind == "enum" else set(default) <= set(more["options"]), s
        assert BASE["defaults"]["social"][s] == default


def test_the_phone_ships_with_the_same_values():
    ts = (ROOT / "mobile/src/lib/socialEngines.data.ts").read_text(); d = json.loads(re.search(r"ENGINE_DEFAULTS = (\{.*\}) as const;", ts, re.S).group(1)); want = {}
    for k, s, _l, _t, default, _h, _m in S.OPTIONS: want.setdefault(k, {})[s] = default
    assert d == want


def test_the_admin_list_has_every_lens_of_the_phone():
    ts = (ROOT / "mobile/src/lib/lens30.ts").read_text(); ids = re.findall(r"^  ln\('(\w+)'", ts, re.M)
    assert len(ids) == 30 and ids == S.LENSES and "faceLenses" in dict((e[1], e[5]) for e in S.ENGINES)["faceLens30"]


def test_how_an_engine_runs_and_the_admin_list():
    have = {s["path"]: s for s in UA.SETTINGS}
    for k in ("enginesSave", "enginesStill"):
        r = have["defaults.social." + k]; assert r["type"] == "multi" and r["default"] == [] and r["options"] == S.MAY_RUN and r["enforced"] and BASE["defaults"]["social"][k] == [], k
    assert set(S.CALM) < set(S.NEW_KEYS) and set(S.CALM) | set(S.MOVING) == set(S.NEW_KEYS)
    ts = (ROOT / "mobile/src/lib/socialEngines.data.ts").read_text(); assert json.loads(re.search(r"ENGINE_KEYS = (\[.*?\]) as const;", ts).group(1)) == S.NEW_KEYS
    adm = (ROOT / "admin/src/engineList.ts").read_text(); rows = {}; group = None
    for line in adm.splitlines():
        if m := re.match(r'  \["(\w+)", \[$', line): group = m.group(1)
        elif line.startswith("    {"): d = json.loads(line.rstrip(",];")); rows[d["k"]] = (group, d["n"], d["needs"], d["own"], d.get("calm", False), d.get("adults", False))
    assert rows == {k: (g, n, needs, [o[1] for o in S.OPTIONS if o[0] == k], k in S.CALM, k in S.ADULTS) for n, k, g, _m, _t, needs, _name, _line in S.ENGINES}


def test_the_admin_lists_have_every_added_lens_of_the_phone_and_offer_none_by_default():
    ts = (ROOT / "mobile/src/lib/lensMore.ts").read_text()
    for fam, want in (("flat", S.LENSES_FLAT), ("deep", S.LENSES_DEEP), ("tint", S.LENSES_TINT)):
        ids = re.findall(r"ln\('%s', '(\w+)'" % fam, ts); assert len(ids) == 12 and ids == want and not set(ids) & set(S.LENSES), fam
    d = {o[1]: o[4] for o in S.OPTIONS}; assert d["lensesFlat"] == d["lensesDeep"] == d["lensesTint"] == []
