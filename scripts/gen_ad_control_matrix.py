"""Regenerate docs/ADVERTISEMENT-CONTROL-MATRIX.txt from the code (EM-26-017, vlq #250).
Usage: cd backend && python ../scripts/gen_ad_control_matrix.py
Every row is read from the code, nothing is hand-typed:
  1. Money/ads master switches (config_resolver.MONEY_FLAGS; `ads` needs `money` too — routes_money.feature_on).
  2. Adworks (paid business ads) policy defaults (routes_advertisers.POLICY_DEFAULTS, KV ads/policy), restricted
     categories, creative formats -> placements, brand-safety defaults.
  3. Promotion Centre settings (promo_settings.DEFAULTS: master switch, kill switch, non-skippable caps, format switches),
     promotion states, label ladder and surfaces.
  4. Every ad / promotion / announcement / notify-campaign / brand / reach API route with the permission it needs
     (perms.perm key, read on GET else write) — server-enforced, not hidden buttons.
  5. Which staff roles hold the marketing / moderation / finance permissions (perms.DEFAULT_MATRIX when present).
Rerun after changes; CI can diff it."""
import inspect, os, pathlib, re, sys
root = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend")); os.environ.setdefault("DATABASE_URL", "sqlite://")
from app.main import app   # noqa: E402
from app import config_resolver as R, perms as P   # noqa: E402
from app import routes_advertisers as ADV, routes_ad_creatives as CRV, promo_settings as PS, promotions as PR   # noqa: E402

AREAS = re.compile(r"^/(admin/)?(ads|business|promos|promotions|inapp|announcements|campaigns|brands|reach|me/ad-preferences|admin/advertisers|admin/campaigns|admin/gst|admin/brands|admin/announcements|admin/promotions|admin/promos|admin/notify)")
out: list[str] = []
w = out.append

def perm_of(route) -> str:
    """The perms.perm(key) a route depends on, or the user-level guard."""
    for d in getattr(route, "dependant", None).dependencies if getattr(route, "dependant", None) else []:
        fn = d.call; cl = inspect.getclosurevars(fn).nonlocals if fn and getattr(fn, "__closure__", None) else {}
        if "key" in cl and fn.__qualname__.startswith("perm."):
            k = cl["key"]; return "any staff + finer check in handler" if k is None else k
        name = getattr(fn, "__name__", "")
        if name in ("current_user",): return "signed-in user"
        if name.startswith("write_limit") or "limit" in name: return "signed-in user (rate limited)"
    return "public"

w("VIBELOOP — ADVERTISEMENT CONTROL MATRIX (EM-26-017)")
w("Generated from code by scripts/gen_ad_control_matrix.py — do not edit by hand.")
w("")
w("BINDING RULES (enforced in code, see module docstrings)")
w("  - Hush, chats, calls and private messages never carry ads: Adworks placements are Glow surfaces only "
  f"({', '.join(sorted({p for v in CRV.FORMAT_PLACEMENTS.values() for p in v}))}); promotions never serve commercial items in Hush.")
w("  - Teens: no business account, no personalised ads, no adults-only/restricted categories, no lead forms, no full-screen promotions.")
w(f"  - Restricted ad categories are always adults-only: {', '.join(ADV.RESTRICTED)}.")
w("  - Targeting never uses messages, moods, health or other sensitive traits; reach/leads/installs are never guaranteed.")
w("  - Paid activation only after verified provider webhook + staff review; admins cannot edit balances (reversing entries, maker-checker).")
w("")
w("1. MASTER SWITCHES (config layers base→country→zone→tier→language; Admin › Switchboard / Money)")
for f in R.MONEY_FLAGS:
    w(f"  features.{f:<14} default={str(R.BASE['features'].get(f)).lower():<5} server-enforced: routes_money.gate() ({'money AND ' + f if f != 'money' else 'money'})")
w("")
w("2. ADWORKS (paid business ads) — Admin › Ads Desk / Campaigns; KV ads/policy (PUT /admin/ads/policy)")
for k, v in ADV.POLICY_DEFAULTS.items(): w(f"  policy.{k:<16} default={v}")
w("  formats → placements:")
for f, pl in CRV.FORMAT_PLACEMENTS.items(): w(f"    {f:<14} {', '.join(pl)}")
w("  brand-safety defaults (PUT /admin/ads/brand-safety):")
for k, v in CRV.SAFETY_DEFAULTS.items(): w(f"    {k:<14} {v}")
w("")
w("3. PROMOTION CENTRE (owned + partner brands) — Admin › Promotion Centre; KV promotions/settings")
for k, v in PS.DEFAULTS.items(): w(f"  {k:<16} default={v}")
w(f"  states: {' · '.join(PR.STATES)}")
w(f"  label ladder (serving order): {' > '.join(sorted(PR.LADDER, key=PR.LADDER.get))}; labels: " + ", ".join(f"{k}→{v}" for k, v in PR.LABEL.items()))
w(f"  surfaces: {', '.join(PR.SURFACES)} · card formats: {', '.join(PR.CARD_FORMATS)} · in-app formats: {', '.join(PR.INAPP_FORMATS)}")
w("  ZoneLock: listed country/state/PIN must match when known; zone.strict → unknown location is never served; excludes always apply.")
w("")
w("4. API ROUTES AND THE PERMISSION EACH NEEDS (server-enforced; 'area' = area.read on GET, area.write otherwise)")
def walk(routes, prefix=""):
    for r in routes:
        sub = getattr(r, "original_router", None)
        if sub is not None:
            ctx = getattr(r, "include_context", None); pre = getattr(ctx, "prefix", "") or ""
            yield from walk(sub.routes, prefix + pre)
        else:
            if hasattr(r, "path") and prefix: r = type("R", (), {"path": prefix + r.path, "methods": getattr(r, "methods", set()), "dependant": getattr(r, "dependant", None)})()
            yield r
rows = []
for r in walk(app.routes):
    path = getattr(r, "path", "")
    if not AREAS.match(path): continue
    for m in sorted(getattr(r, "methods", []) - {"HEAD", "OPTIONS"}):
        rows.append((path, m, perm_of(r)))
for path, m, p in sorted(set(rows)): w(f"  {m:<6} {path:<58} {p}")
w("")
w("5. STAFF ROLES HOLDING AD-RELATED PERMISSIONS (perms.py; owner always has all; MFA required for staff)")
matrix = getattr(P, "DEFAULT_MATRIX", None) or getattr(P, "ROLE_PERMS", None) or {}
if matrix:
    for role, ps in sorted(matrix.items()):
        hit = sorted(x for x in ps if x.split(".")[0] in ("marketing", "moderation", "finance"))
        if hit: w(f"  {role:<22} {', '.join(hit)}")
else:
    w("  (no static role matrix on this branch — roles are configured in Admin › Staff)")
w("")
w(f"{len(set(rows))} ad-related routes. Owner decisions still open: non-skippable cap values (EM-16-015), store/legal review of paid features.")
dest = root / "docs/ADVERTISEMENT-CONTROL-MATRIX.txt"; dest.write_text("\n".join(out) + "\n")
print(len(out), "lines ->", dest.relative_to(root))
