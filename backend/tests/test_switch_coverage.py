"""R114 switch coverage (vibeloop1: blocking in CI): every feature the server knows has an admin control. The admin's All Switches lists
FEATURE_KEYS plus every plain key of /admin/features/registry and reads an unset key as its registry default (admin test allSwitches.test.ts);
this side proves the registry really holds every BASE feature with a boolean default, so no switch can exist without a row."""


def test_every_base_feature_is_in_the_registry_with_its_default(client):
    import app.main  # noqa: F401  (every module has registered its BASE["features"] keys)
    from app.config_resolver import BASE
    from app.feature_registry import registry
    rows = {r["key"]: r for r in registry()}
    missing = sorted(k for k in BASE["features"] if k not in rows)
    assert missing == [], f"features without an admin row: {missing}"
    bad = sorted(k for k in BASE["features"] if rows[k]["default"] is not bool(BASE["features"][k]))
    assert bad == [], f"registry default differs from BASE: {bad}"


def test_the_admin_api_lists_them(client, admin):
    from app.config_resolver import BASE
    keys = {r["key"] for r in client.get("/admin/features/registry", headers=admin).json()}
    assert set(BASE["features"]) <= keys


def test_switches_exist_before_their_module_is_first_used():
    """Two were declared only when somebody joined a group or uploaded a file: until then the admin got "Unknown feature"."""
    import subprocess, sys
    r = subprocess.run([sys.executable, "-c", "import app.main; from app.config_resolver import BASE; print([k for k in ('joinAlerts', 'nearCopies', 'vibeSafe') if BASE['features'].get(k) is not False])"],
                       capture_output=True, text=True, timeout=240)
    assert r.stdout.strip().endswith("[]"), r.stdout + r.stderr[-800:]
