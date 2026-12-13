"""Staging: one password in front of the admin and website hosts, never on the API host (the test app has no such password), never printed."""
import pathlib
import re

from tests.test_edge_hsts import site_blocks

ROOT = pathlib.Path(__file__).resolve().parents[2]
CADDY = (ROOT / "deploy/staging/Caddyfile").read_text()
FLOW = (ROOT / ".github/workflows/deploy-staging.yml").read_text()


def test_the_admin_and_website_hosts_import_the_gate_and_the_api_host_does_not():
    sites = {n: b for n, b in site_blocks(CADDY) if not n.startswith("(")}
    gated = {n for n, b in sites.items() if "import {$SITE_GATE:gate_off}" in b}
    assert len(gated) == 2 and all("ADMIN_HOST" in n or "WEB_HOST" in n for n in gated), gated
    assert all("basic_auth" not in b for b in sites.values())
    for n in gated:
        assert sites[n].count("forward_auth") + sites[n].count("reverse_proxy") == sites[n].count("header_up -Authorization"), n


def test_the_production_site_has_no_staging_gate():
    assert "SITE_GATE" not in (ROOT / "deploy/production/Caddyfile").read_text()


def test_the_secret_goes_over_stdin_only_and_a_missing_one_does_not_break_the_deploy():
    step = FLOW.split("- name: Site password", 1)[1].split("      - name:", 1)[0]
    assert "::warning::" in step and "exit 0" in step
    assert FLOW.count("secrets.STAGING_SITE_PASSWORD") == 1
    uses = [ln for ln in step.splitlines() if "$SITE_PW" in ln]
    assert len(uses) == 2 and re.search(r'printf .* "\$SITE_PW" \| ssh ', uses[1])
    assert "set -x" not in step and "--plaintext" not in step
