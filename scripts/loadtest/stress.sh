#!/usr/bin/env bash
# EM-24-029 stress test: step the load up (concurrent readers) until the server degrades, using soak.py for each step.
#   scripts/loadtest/stress.sh http://127.0.0.1:8000 "10 25 50 100 200" 2      # base, steps, minutes per step
# Prints one summary line per step (requests/s, p95, error %). Degraded = p95 > 500 ms (the agreed API target) or errors > 1 %.
set -uo pipefail
BASE="${1:-http://127.0.0.1:8000}"; STEPS="${2:-10 25 50 100 200}"; MIN="${3:-2}"
PY="${PY:-backend/.venv/bin/python}"
export VL_TOKEN=$(curl -s -X POST "$BASE/auth/login" -H 'content-type: application/json' -d "{\"email\":\"${USER_EMAIL:-riya@vibeloop.app}\",\"password\":\"${SEED_PASSWORD:?set SEED_PASSWORD}\"}" | "$PY" -c 'import json,sys; print(json.load(sys.stdin)["token"])')
for c in $STEPS; do
  out=$("$PY" scripts/loadtest/soak.py --base "$BASE" --minutes "$MIN" --concurrency "$c" --pause 0 2>/dev/null | tail -1)
  "$PY" - "$c" "$MIN" "$out" <<'PY'
import json, sys
c, m, line = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
try: d = json.loads(line)
except Exception: print(json.dumps({"concurrency": c, "error": "step failed to run"})); raise SystemExit
rps = round(d["requests"] / (m * 60), 1); p95 = d["p95LastThirdMs"]; ok = d["checks"]["errorsUnder1PctEveryMinute"]
print(json.dumps({"concurrency": c, "requestsPerSec": rps, "p95Ms": p95, "errorsUnder1Pct": ok, "degraded": (p95 or 0) > 500 or not ok}))
PY
done
