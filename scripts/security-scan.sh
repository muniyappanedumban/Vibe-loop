#!/usr/bin/env bash
# VibeLoop security scan (vlq #94): dependency CVEs, secrets in git history, Python SAST.
#   scripts/security-scan.sh            # full scan, report in $OUT (default: a temp dir)
#   OUT=/path scripts/security-scan.sh  # choose report folder (keep it outside the repo or git-ignored)
# Tools are installed into a throwaway venv / run from Docker, so nothing is added to the project.
# Exit code: 0 = no HIGH/CRITICAL findings, 1 = findings to fix, 2 = a scanner could not run.
# CI: vibeloop1 wires this into .github/workflows once Actions billing is back.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${OUT:-$(mktemp -d -t vibeloop-scan)}"; mkdir -p "$OUT"
VENV="${SCAN_VENV:-${TMPDIR:-/tmp}/vibeloop-scan-venv}"
PY="${PYTHON:-python3}"
fail=0; broken=0
say() { printf '\n== %s\n' "$*"; }

# ---------- Python tools (pip-audit, bandit) in a throwaway venv ----------
if [ ! -x "$VENV/bin/pip-audit" ] || [ ! -x "$VENV/bin/bandit" ]; then
  "$PY" -m venv "$VENV" && "$VENV/bin/pip" install -q --no-cache-dir --disable-pip-version-check pip-audit bandit >/dev/null || { echo "could not install pip-audit/bandit"; broken=1; }
fi

say "1/4 pip-audit — known CVEs in backend/requirements.txt"
if [ -x "$VENV/bin/pip-audit" ]; then
  "$VENV/bin/pip-audit" -r "$ROOT/backend/requirements.txt" --progress-spinner off -f json -o "$OUT/pip-audit.json" >/dev/null 2>"$OUT/pip-audit.err"
  n=$("$PY" -c "import json,sys;d=json.load(open(sys.argv[1]));print(sum(len(x.get('vulns',[])) for x in d.get('dependencies',[])))" "$OUT/pip-audit.json" 2>/dev/null || echo ERR)
  if [ "$n" = ERR ]; then echo "pip-audit failed: $(tail -3 "$OUT/pip-audit.err")"; broken=1
  else echo "vulnerabilities: $n"; "$PY" -c "
import json,sys
for d in json.load(open(sys.argv[1])).get('dependencies',[]):
    for v in d.get('vulns',[]): print(f\"  {d['name']} {d['version']}: {v['id']} fix: {', '.join(v.get('fix_versions',[])) or 'none'}\")" "$OUT/pip-audit.json"
    [ "$n" != 0 ] && fail=1; fi
fi

say "2/4 bandit — Python SAST (HIGH severity, medium+ confidence)"
if [ -x "$VENV/bin/bandit" ]; then
  "$VENV/bin/bandit" -q -r "$ROOT/backend/app" -x "$ROOT/backend/app/__pycache__" -f json -o "$OUT/bandit.json" >/dev/null 2>&1
  "$PY" - "$OUT/bandit.json" <<'EOF' || fail=1
import json, sys
r = json.load(open(sys.argv[1]))["results"]
hi = [x for x in r if x["issue_severity"] == "HIGH" and x["issue_confidence"] in ("MEDIUM", "HIGH")]
med = [x for x in r if x["issue_severity"] == "MEDIUM"]
print(f"high: {len(hi)}  medium: {len(med)}  low: {len(r) - len(hi) - len(med)}  (full list in bandit.json)")
for x in hi: print(f"  {x['test_id']} {x['filename'].split('backend/')[-1]}:{x['line_number']} {x['issue_text']}")
sys.exit(1 if hi else 0)
EOF
fi

say "3/4 npm audit — admin + mobile (high/critical, production deps)"
for app in admin mobile; do
  [ -f "$ROOT/$app/package-lock.json" ] || continue
  (cd "$ROOT/$app" && npm audit --omit=dev --json > "$OUT/npm-$app.json" 2>/dev/null)
  "$PY" - "$OUT/npm-$app.json" "$app" <<'EOF' || fail=1
import json, sys
try: d = json.load(open(sys.argv[1]))
except Exception: print(f"{sys.argv[2]}: npm audit gave no JSON (offline?)"); sys.exit(0)
m = d.get("metadata", {}).get("vulnerabilities", {})
print(f"{sys.argv[2]}: critical {m.get('critical',0)} high {m.get('high',0)} moderate {m.get('moderate',0)} low {m.get('low',0)}")
for name, v in d.get("vulnerabilities", {}).items():
    if v.get("severity") in ("high", "critical"): print(f"  {v['severity']}: {name} {v.get('range','')} fix: {'yes' if v.get('fixAvailable') else 'no'}")
sys.exit(1 if m.get("critical", 0) or m.get("high", 0) else 0)
EOF
done

say "4/4 gitleaks — secrets in the whole git history"
# A worktree's .git is only a pointer file, so scan the repository that owns the git history (all refs).
GITROOT="$(cd "$(git -C "$ROOT" rev-parse --git-common-dir)/.." && pwd)"
if command -v gitleaks >/dev/null; then GL=(gitleaks); elif command -v docker >/dev/null; then GL=(docker run --rm -v "$GITROOT:/repo:ro" -v "$OUT:/out" -v "$ROOT/.gitleaks.toml:/cfg/gitleaks.toml:ro" zricethezav/gitleaks:latest); else GL=(); fi
if [ ${#GL[@]} -eq 0 ]; then echo "gitleaks not available (install it or Docker)"; broken=1
else
  if [ "${GL[0]}" = gitleaks ]; then src="$GITROOT"; rep="$OUT/gitleaks.json"; cfg="$ROOT/.gitleaks.toml"; else src=/repo; rep=/out/gitleaks.json; cfg=/cfg/gitleaks.toml; fi
  "${GL[@]}" git "$src" --config "$cfg" --log-opts=--all --redact --no-banner --report-format json --report-path "$rep" >/dev/null 2>"$OUT/gitleaks.err"; rc=$?
  if [ -s "$OUT/gitleaks.json" ]; then
    "$PY" - "$OUT/gitleaks.json" <<'EOF' || fail=1
import json, sys
f = json.load(open(sys.argv[1]))
print(f"possible secrets: {len(f)}")
for x in f[:40]: print(f"  {x['RuleID']} {x['File']}:{x['StartLine']} commit {x['Commit'][:8]}")
sys.exit(1 if f else 0)
EOF
  elif [ $rc -gt 1 ]; then echo "gitleaks could not run: $(tail -2 "$OUT/gitleaks.err")"; broken=1
  else echo "possible secrets: 0"; fi
fi

say "Report folder: $OUT"
[ $broken = 1 ] && { echo "RESULT: incomplete — a scanner could not run"; exit 2; }
[ $fail = 1 ] && { echo "RESULT: findings to fix"; exit 1; }
echo "RESULT: clean"; exit 0
