"""R112 + R124 (vibeloop1, 4 Dec): a motion that is ON by default must be wired, i.e. its key is used somewhere in app, web, landing or
admin code. A key that's ON but used nowhere can't play and can't be proven, so it goes OFF (the 14 "not wired" keys did, 4 Dec).
AUDIT_PENDING: default-ON keys of today's running app that aren't referenced by their literal key yet. vibeloop1 kept them ON until
vibeloop7's headless audit. The list may only shrink: each one gets wired or audited, or goes OFF. Nothing new may join it."""
import json, pathlib, re, subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
CAT = json.loads((ROOT / "backend/app/data/motion_catalogue.json").read_text())
AUDIT_PENDING = frozenset([
    'both.launch_logo',
    'both.maintenance_screen',
    'both.tab_change',
    'both.update_required',
])   # vibeloop7 dffceeed9: the never-referenced keys are OFF now (R124 static audit)


def _used() -> set[str]:
    out = subprocess.run(["git", "grep", "-h", "-I", "-o", "-E", r"[a-z]+\.[a-z0-9_]+", "--", "mobile/src", "web/src", "landing/src", "admin/src",
                          ":!*atalogue*.json", ":!*na.json"], cwd=ROOT, capture_output=True, text=True).stdout
    return set(out.split())


def test_mirror_is_identical():
    assert json.loads((ROOT / "mobile/src/lib/motionCatalogue.json").read_text()) == CAT


def test_default_on_is_wired_or_audit_pending():
    used = _used(); on = {r["key"] for r in CAT if r["default"]}
    assert used, "git grep found no code: run from a checkout"
    assert sorted(on - used - AUDIT_PENDING) == [], "default ON but used nowhere: wire it or set default false"


def test_audit_pending_only_shrinks():
    used = _used(); on = {r["key"] for r in CAT if r["default"]}
    assert sorted(AUDIT_PENDING - on) == [], "now OFF: take it off AUDIT_PENDING"
    assert sorted(AUDIT_PENDING & used) == [], "now wired: take it off AUDIT_PENDING"


def test_the_14_not_wired_are_off():
    off = {r["key"] for r in CAT if not r["default"]}
    assert {'glow.sponsored_label', 'glow.ad_card_cta', 'glow.ads_manager_kpis', 'glow.budget_slider', 'glow.campaign_live', 'glow.lead_arrives', 'glow.wallet_top_up', 'glow.pay_with_upi', 'both.hero', 'both.campaign_wizard_steps', 'both.upi_qr', 'both.plan_cards', 'both.sign_in', 'both.help_search_public'} <= off
