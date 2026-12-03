"""Vibe Reach acceptance register (owner spec 28 Nov 2026 §24, A01–A20). QA lane: vibeloop6.

Runs each acceptance test in tests/test_acceptance_vibe_reach.py on its own against the private local backend (needs
DATABASE_URL pointing at a throwaway Postgres; sandbox money only) and writes docs/registers/VIBE_REACH_ACCEPTANCE.md
with command, environment, result, evidence and commit per test. Nothing is faked: a test that can't run here is NOT RUN
with the reason. Usage (from backend/):

    DATABASE_URL=postgresql+psycopg://postgres:t@127.0.0.1:55514/vibeloop_test python scripts/vibe_reach_acceptance.py \
        --integrated "develop + task/176-campaign-wizard + task/157-price-book + task/163-lead-forms-vibeloop1"
"""
import argparse, os, platform, re, subprocess, sys, time, xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FILE = "tests/test_acceptance_vibe_reach.py"
OUT = ROOT / "docs/registers/VIBE_REACH_ACCEPTANCE.md"

# id → (title, owner, where the test lives). Titles follow the owner's §24 list as relayed by vibeloop1.
TESTS = {
    "A01": ("Onboard + draft on mobile and web; switch brands", "vibeloop6", "test_a01_onboard_and_draft"),
    "A02": ("Duplicate submit: one review, one charge", "vibeloop6", "test_a02_duplicate_submit"),
    "A03": ("Quote tamper / expiry + sandbox payment verify", "vibeloop6", "test_a03_quote_tamper_expiry_and_sandbox_verify"),
    "A04": ("(§24 A04)", "vibeloop3", "unit tests in vibeloop3's PRs"),
    "A05": ("Hush ads: off by default, forbidden surfaces refused (owner decision 28 Nov)", "vibeloop6", "test_a05_hush_ads_off_by_default_and_forbidden_surfaces_refused"),
    "A05b": ("Hush switch on: allowed surface only, adults only, labelled, no chat data in reports", "vibeloop6", "test_a05b_hush_switch_on_only_allowed_surfaces_adults_labelled"),
    "A06": ("Strict ZoneLock fails closed", "vibeloop6", "test_a06_strict_zonelock_fail_closed"),
    "A07": ("Minor / sensitive targeting rejected", "vibeloop6", "test_a07_minor_and_sensitive_targeting_rejected"),
    "A08": ("(§24 A08)", "vibeloop3", "unit tests in vibeloop3's PRs"),
    "A09": ("(§24 A09)", "vibeloop3", "unit tests in vibeloop3's PRs"),
    "A10": ("Lead form without app install", "vibeloop6", "test_a10_lead_form_without_install"),
    "A11": ("Store click is not an install", "vibeloop6", "test_a11_store_click_is_not_install"),
    "A12": ("Zero denominator shows N/A", "vibeloop6", "test_a12_zero_denominator_is_na"),
    "A13": ("Admin switch enforced API/client, audited", "vibeloop6", "test_a13_admin_switch_enforced_and_audited"),
    "A14": ("(§24 A14)", "vibeloop4", "vibeloop4's tests"),
    "A15": ("Payment failure/retry recovery, no raw card data", "vibeloop6", "test_a15_payment_failure_recovery_no_card_data"),
    "A16": ("Jobs/meetings: verified roles, no candidate interview fee, consented routing", "vibeloop6", "test_a16_jobs_meetings_verified_roles_no_interview_fee_consent"),
    "A17": ("Devices, browsers, a11y, translations, slow network", "NOT RUN", "needs real Android/iOS devices and browsers; no device lab in this local run"),
    "A18": ("Regression: feed, Hush messaging, privacy, admin, payments", "vibeloop6", "SUITE"),
    "A19": ("Synthetic load on ad serving (local, small)", "vibeloop6", "test_a19_synthetic_load"),
    "A20": ("No unapproved cost/deploy/live activation; CI triggers", "vibeloop6", "test_a20_no_unapproved_deploy_or_cost"),
}


def sh(*a: str) -> str:
    return subprocess.run(a, capture_output=True, text=True, cwd=ROOT).stdout.strip()


A18_SUITE = ["tests/test_v6.py", "tests/test_v5.py", "tests/test_group_calls.py", "tests/test_private_chats.py", "tests/test_privacy_rules.py",
             "tests/test_admin_authz.py", "tests/test_admin_roles.py", "tests/test_ad_billing.py", "tests/test_pay_methods.py", "tests/test_adworks.py"]


def run_suite() -> dict:
    files = [f for f in A18_SUITE if (ROOT / "backend" / f).exists()]
    cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:xdist", *files]
    t = time.time(); p = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT / "backend"); dur = time.time() - t
    last = (p.stdout.strip().splitlines() or ["no output"])[-1]
    return {"cmd": "python -m pytest -q " + " ".join(files), "result": "PASS" if p.returncode == 0 else "FAIL", "evidence": last.replace("|", "\\|"), "secs": round(dur, 1)}


def run_one(name: str) -> dict:
    xml = Path(os.environ.get("TMPDIR", "/tmp")) / f"vr-{name}.xml"
    cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:xdist", "-s", f"--junitxml={xml}", f"{FILE}::{name}"]
    t = time.time(); p = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT / "backend"); dur = time.time() - t
    res, ev = "ERROR", (p.stdout + p.stderr)[-400:]
    try:
        case = ET.parse(xml).getroot().find(".//testcase")
        f, e, s = case.find("failure"), case.find("error"), case.find("skipped")
        if s is not None: res, ev = "NOT RUN", s.get("message", "skipped")
        elif f is not None or e is not None: res, ev = "FAIL", (f if f is not None else e).get("message", "")[:400]
        else:
            part = re.findall(r"A\d\d\w? PARTIAL: .*", p.stdout); m = re.findall(r"A\d\d evidence: .*", p.stdout)
            res, ev = ("PARTIAL", part[-1]) if part else ("PASS", m[-1] if m else "all assertions passed")
    except (ET.ParseError, FileNotFoundError, AttributeError): pass
    return {"cmd": " ".join(["python", "-m", "pytest", "-q", f"{FILE}::{name}"]), "result": res, "evidence": ev.replace("|", "\\|").replace("\n", " "), "secs": round(dur, 1)}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--integrated", default="develop"); a = ap.parse_args()
    if "DATABASE_URL" not in os.environ: sys.exit("Set DATABASE_URL to a throwaway local Postgres (never staging or production).")
    commit = sh("git", "rev-parse", "--short", "HEAD")
    dburl = re.sub(r"//[^@]*@", "//***@", os.environ["DATABASE_URL"])
    env = f"local TestClient · Postgres `{dburl}` · Python {platform.python_version()} · sandbox money only · no deploy, no live spend"
    rows = []
    for aid, (title, owner, test) in TESTS.items():
        if owner == "NOT RUN":
            rows.append(f"| {aid} | {title} | — | — | NOT RUN | {test} | {commit} |"); continue
        if owner != "vibeloop6":
            why = f"owned by {owner}: see {test}" if test else "test definition not in the repo copy of §24 yet (ask vibeloop1 for the text)"
            rows.append(f"| {aid} | {title} | {owner} | — | NOT RUN | {why} | {commit} |"); continue
        r = run_suite() if test == "SUITE" else run_one(test); print(aid, r["result"], r["secs"], "s")
        rows.append(f"| {aid} | {title} | {owner} | `{r['cmd']}` | **{r['result']}** | {r['evidence']} ({r['secs']} s) | {commit} |")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        "# Vibe Reach acceptance register (§24 A01–A20)\n\n"
        f"Generated by `backend/scripts/vibe_reach_acceptance.py` on {time.strftime('%Y-%m-%d %H:%M %Z')}.\n\n"
        f"- Code under test: `{a.integrated}`, integrated locally at commit `{commit}` (not pushed as a merge).\n"
        f"- Environment: {env}.\n"
        "- PASS = all assertions passed. PARTIAL = what exists passed; the named gap is missing. FAIL = a real defect (details in Evidence). NOT RUN = not executed here, with the reason. Nothing is faked.\n\n"
        "| ID | Test | Owner | Command (from backend/) | Result | Evidence | Commit |\n|---|---|---|---|---|---|---|\n" + "\n".join(rows) + "\n")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
