"""Where each RAJI switch is used: server, app, admin/web, tests. Run from backend/:  PYTHONPATH=. python ../scripts/raji_flag_map.py > out.md
A switch no server or app file reads is marked, so nobody trusts a button that does nothing."""
import json, pathlib, re, subprocess, sys
import app.main  # noqa: F401  (registers every switch)
from app.config_resolver import BASE
from app.feature_registry import META
R = pathlib.Path(__file__).resolve().parents[1]
names = json.loads((R / "backend/app/data/switch_lines.json").read_text())
keys = sorted(k for k in BASE["features"] if re.match(r"(rji|raji)", k))
files = subprocess.check_output(["git", "ls-files", "backend/app", "backend/tests", "mobile/src", "mobile/test", "mobile/App.tsx", "admin/src", "web/src"], cwd=R, text=True).split("\n")
text = {f: (R / f).read_text(errors="ignore") for f in files if re.search(r"\.(py|tsx?)$", f)}
LISTS = ("feature_registry.py", "config_resolver.py")
def where(k, *pre): return [pathlib.Path(f).name for f, t in text.items() if f.startswith(pre) and not f.endswith(LISTS) and re.search(rf"\b{k}\b", t)]
def cell(x): return ", ".join(x[:4]) + (f" +{len(x) - 4}" if len(x) > 4 else "") or "none"
bad = []
print("| Switch | Name in admin | At the start | Needs | Server | App | Admin, web | Tests |\n|---|---|---|---|---|---|---|---|")
for k in keys:
    s, a, w, t = where(k, "backend/app"), where(k, "mobile/src", "mobile/App"), where(k, "admin/src", "web/src"), where(k, "backend/tests", "mobile/test")
    m = META.get(k); nm = names.get(k); nm = nm.get("name") if isinstance(nm, dict) else nm
    print(f"| {k} | {nm or 'NO NAME'} | {'ON' if BASE['features'][k] is True else 'OFF'} | {', '.join(m[3]) if m else 'NOT LISTED'} | {cell(s)} | {cell(a)} | {cell(w)} | {cell(t)} |")
    if not t or not (s or a) or not nm or not m: bad.append(f"{k}: " + ", ".join(x for x, b in (("no test names it", not t), ("nothing reads it", not (s or a)), ("no name", not nm), ("not listed", not m)) if b))
print(f"\n{len(keys)} switches. To look at: {len(bad)}\n" + "\n".join("- " + b for b in bad))
