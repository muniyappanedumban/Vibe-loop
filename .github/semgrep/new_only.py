"""Semgrep gate (R114): fail only on findings that are not in the baseline (today's accepted list). A finding is known by rule + file +
the trimmed source line, so moving code up or down does not make it "new". Usage: python new_only.py results.json baseline.json [--write]"""
import json, sys


def key(r): return f"{r['check_id']}|{r['path']}|{(r.get('extra', {}).get('lines') or '').strip()}"


res = json.load(open(sys.argv[1]))["results"]
if "--write" in sys.argv:      # the baseline is {key: why it is accepted}; a rewrite keeps every reason, a new key gets "TODO: justify"
    try: old = json.load(open(sys.argv[2])); old = old if isinstance(old, dict) else dict.fromkeys(old, "TODO: justify")
    except (OSError, ValueError): old = {}
    json.dump({k: old.get(k, "TODO: justify") for k in sorted({key(r) for r in res})}, open(sys.argv[2], "w"), indent=1); print(f"baseline written: {len(res)} findings"); sys.exit(0)
known = set(json.load(open(sys.argv[2])))      # a list or a {key: reason} map: the keys
new = [r for r in res if key(r) not in known]
for r in new: print(f"::error file={r['path']},line={r['start']['line']}::{r['check_id']}: {r['extra'].get('message', '')[:200]}")
print(f"semgrep: {len(res)} findings, {len(res) - len(new)} in the baseline, {len(new)} new")
sys.exit(1 if new else 0)
