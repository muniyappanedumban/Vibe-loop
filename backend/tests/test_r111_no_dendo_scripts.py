"""R111 (owner: no "Dendo" anywhere): scripts/, backend/scripts/ and deploy/ — text, identifiers and file names. Only the domain names (*.dendoadd.in)
and the support address (support@dendo.store) may stay; the guards that look for the word are the only other place it is written."""
import pathlib, re

ROOT = pathlib.Path(__file__).resolve().parents[2]
DIRS = ["scripts", "backend/scripts", "deploy"]
ALLOWED = re.compile(r"dendoadd\.in|support@dendo\.store", re.I)
GUARDS = {"scripts/verify.mjs", "backend/scripts/ci_test_seconds.json"}          # it checks that no feature is called that; the list of test files names this very test


def test_no_dendo_in_scripts_and_deploy():
    bad = []
    for d in DIRS:
        for p in (ROOT / d).rglob("*"):
            if not p.is_file() or "node_modules" in p.parts: continue
            rel = str(p.relative_to(ROOT))
            if re.search("dendo", p.name, re.I): bad.append(f"{rel} (file name)")
            if rel in GUARDS: continue
            try: text = p.read_text(errors="ignore")
            except OSError: continue
            for n, line in enumerate(text.splitlines(), 1):
                if re.search("dendo", ALLOWED.sub("", line), re.I): bad.append(f"{rel}:{n}")
    assert not bad, bad
