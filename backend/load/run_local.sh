#!/bin/zsh
# Local load test: a throwaway Postgres DB, the API on 127.0.0.1, k6 at 100/500/1000 users. Never the live server, nothing paid.
# Usage: DATABASE_URL=postgresql+psycopg://...localhost.../throwaway PY=path/to/python zsh load/run_local.sh
# Options: LEVELS="100 500 1000"  DUR=30s  WORKERS=4. Results: load/out_<users>.json (k6 summary).
set -e; [[ "$DATABASE_URL" == *localhost* || "$DATABASE_URL" == *127.0.0.1* ]] || { echo "local database only"; exit 1; }
export SEED_PASSWORD="Aa1$(openssl rand -hex 12)"   # a new throwaway password each run, never written down
cd "$(dirname $0)/.."; PY=${PY:-python}
$PY -c "import app.main; from app import seed; seed.run(reset=True)"   # app.main first: every model is registered before create_all
$PY -m uvicorn app.main:app --host 127.0.0.1 --port 8765 --workers ${WORKERS:-4} --log-level warning & API=$!; trap "kill $API" EXIT
for i in {1..30}; do curl -s 127.0.0.1:8765/health >/dev/null && break; sleep 2; done
for v in ${=LEVELS:-100 500 1000}; do echo "== $v users"; PW=$SEED_PASSWORD VUS=$v k6 run -q --summary-export load/out_$v.json load/hot_reads.js || true; done
