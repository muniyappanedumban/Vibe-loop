"""Regenerate docs/ADMIN_CONTROL_MATRIX.csv from the code (REM-3, owner spec "Master Remaining Development" §9/§14).
Usage: cd backend && python ../scripts/gen_admin_control_matrix.py
One row per admin control:
  - every config key in config_resolver.BASE (switches, limits, fees, modules, add-ons, security, ...): resolvable per
    base -> country -> zone -> tier -> language layer, edited in Admin (Switchboard / All Switches / Feature Dials ...);
  - every User App Setting in user_app.SETTINGS (module, type, default, server-enforced or not);
  - every admin page in admin/src/App.tsx PAGES.
'server_enforced' = a flags_enforce rule or middleware gate refuses the API when off (yes), or the value is only read
by the app / screens (app-only). Nothing here is hand-typed; rerun after changes."""
import csv, json, pathlib, re, sys, os
root = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend")); os.environ.setdefault("DATABASE_URL", "sqlite://")
from app import config_resolver as R, flags_enforce as F, user_app as U   # noqa: E402

enforced_flags = {f for _, _, f in F.RULES}
mw = (root / "backend/app/middleware.py").read_text()
rows = []
def flat(prefix, v):
    if isinstance(v, dict) and v and all(isinstance(k, str) for k in v) and not prefix.endswith(("moduleNames", "languages", "theme", "nav")):
        for k, x in v.items(): yield from flat(f"{prefix}.{k}" if prefix else k, x)
    else: yield prefix, v
for key, val in flat("", R.BASE):
    top = key.split(".")[0]; leaf = key.split(".")[-1]
    enf = "yes" if (top == "features" and leaf in enforced_flags) or (top == "modules" and leaf in ("chat", "social")) or (top == "features" and f'"{leaf}"' in mw) else ("money gate" if leaf in R.MONEY_FLAGS else "app-only / read where used")
    rows.append({"kind": "config", "key": key, "group": top, "module": "both", "default": json.dumps(val, ensure_ascii=False)[:120],
                 "scopes": "base,country,zone,tier,language", "server_enforced": enf, "admin_page": {"features": "Switchboard / All Switches", "limits": "Feature Dials",
                 "modules": "Switchboard", "addons": "Extras", "nav": "Nav Builder", "screens": "Screen Switches", "theme": "Theme Studio", "languages": "Languages"}.get(top, "Config layers"),
                 "audited": "yes (config.layer_put)"})
for s in U.SETTINGS:
    rows.append({"kind": "user_app_setting", "key": s["path"], "group": s["path"].split(".")[0], "module": s["module"], "default": json.dumps(s["default"])[:120],
                 "scopes": "base,country,zone,tier,language", "server_enforced": "yes" if s.get("enforced") else "app-only", "admin_page": "User App Settings", "audited": "yes"})
app = (root / "admin/src/App.tsx").read_text(); block = app[app.index("export const PAGES"):]; block = block[:block.index("] as const") if "] as const" in block else block.index("];")]
for slug, label in re.findall(r"\['([\w-]+)',\s*'([^']+)'\]", block):
    rows.append({"kind": "admin_page", "key": slug, "group": "page", "module": "", "default": label, "scopes": "", "server_enforced": "RBAC (perms.py)", "admin_page": label, "audited": "writes audited"})
out = root / "docs/ADMIN_CONTROL_MATRIX.csv"
with out.open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n"); w.writeheader(); w.writerows(rows)
from collections import Counter
print(len(rows), "rows", dict(Counter(r["kind"] for r in rows)), "->", out.relative_to(root))
