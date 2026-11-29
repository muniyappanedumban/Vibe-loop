"""Fails when code checks a feature key that no admin control exists for. Pure (no database): reads the source.
A key has a control when it is in BASE["features"] (the admin builds its lists from that: GET /admin/config/defaults) or in
the admin's own FEATURE_KEYS list. The admin half is admin/scripts/check-switch-coverage.mjs."""
import pathlib, re
ROOT = pathlib.Path(__file__).resolve().parents[2]
SERVER = re.compile(r'(?<![\w.])feature\(\s*db\s*,\s*[\w.]+\s*,\s*["\'](\w+)["\']')
APP = re.compile(r"(?<!\w)(?:useFeature|feature|useFlag)\(\s*'(\w+)'|cfg\.features\.(\w+)")

def controls() -> set[str]:
    import app.main  # noqa: F401 — modules add their own keys on import
    from app.config_resolver import BASE
    m = re.search(r"const FEATURE_KEYS: string\[\] = \[(.*?)\];", (ROOT / "admin/src/App.tsx").read_text(), re.S)
    return set(BASE["features"]) | set(re.findall(r"'(\w+)'", m.group(1)))

def used() -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for p in (ROOT / "backend/app").rglob("*.py"):
        for k in SERVER.findall(p.read_text()): out.setdefault(k, set()).add(p.name)
    from app.flags_enforce import RULES
    for _, _, k in RULES: out.setdefault(k, set()).add("flags_enforce.RULES")
    for p in (q for q in (ROOT / "mobile/src").rglob("*.ts*") if "node_modules" not in q.parts):
        for a, b in APP.findall(p.read_text()): out.setdefault(a or b, set()).add(p.name)
    return out

def test_every_checked_feature_has_an_admin_control():
    have, use = controls(), used()
    assert len(use) > 40, "the scan found almost nothing — its patterns no longer match the code"
    missing = {k: sorted(v) for k, v in use.items() if k not in have}
    assert not missing, f"feature keys with no admin control (add them to BASE['features']): {missing}"
