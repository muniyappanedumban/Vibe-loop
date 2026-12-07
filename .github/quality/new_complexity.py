"""Fail only on NEW complexity: a function that reaches grade F in this change, or an F function whose score went up.
Reports only (warnings) until STRICT=1 is set in the workflow; the backlog is in .github/quality/COMPLEXITY_BACKLOG.md.
Usage: new_complexity.py BASE_SHA FILE... (files are the changed .py files). Old F functions that didn't get worse only warn."""
import json, subprocess, sys

def scores(paths):
    if not paths: return {}
    out = subprocess.run(["radon", "cc", "-j", *paths], capture_output=True, text=True, check=True).stdout
    res = {}
    for path, items in json.loads(out or "{}").items():
        if isinstance(items, dict): continue          # radon reports a file it can't parse as {"error": ...}
        for it in items:
            name = f"{path}::{it.get('classname') + '.' if it.get('classname') else ''}{it['name']}"
            res[name] = (it["complexity"], it["rank"])
    return res

base, files = sys.argv[1], sys.argv[2:]
head = scores(files)
import os, tempfile
old_paths = []
with tempfile.TemporaryDirectory() as d:
    for f in files:
        blob = subprocess.run(["git", "show", f"{base}:{f}"], capture_output=True, text=True)
        if blob.returncode: continue                 # a new file: everything in it is new
        p = os.path.join(d, f); os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w").write(blob.stdout); old_paths.append(p)
    old = {k.replace(d + "/", "", 1): v for k, v in scores(old_paths).items()}
bad, warn = [], []
for name, (cc, rank) in sorted(head.items()):
    if rank != "F": continue
    before = old.get(name)
    if before is None or before[1] != "F" or cc > before[0]:
        bad.append(f"{name}: F ({cc})" + (f", was {before[1]} ({before[0]})" if before else ", new"))
    else:
        warn.append(f"{name}: F ({cc}), unchanged or better (was {before[0]})")
for w in warn: print(f"::warning::old complex function kept: {w}")
strict = os.environ.get("STRICT") == "1"
for b in bad: print(f"::{'error' if strict else 'warning'}::new or worse complexity: {b}")
print(f"complexity: {len(bad)} new/worse grade-F functions, {len(warn)} old ones left as they were")
sys.exit(1 if (bad and strict) else 0)
