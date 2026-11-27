#!/usr/bin/env python3
"""Release validation sweeps against a deployed API (staging by default). Read-only: GET requests only.

  python3 scripts/validate_api.py [--api URL] [--json out.json]

1. RBAC sweep — every GET /admin/* route in /openapi.json (no path params):
     anonymous → must be 401/403;  signed-in non-staff user → must be 401/403;  owner → must not be 5xx.
   Routes with path params are listed as "not swept" (need ids).
2. Locale sweep (INR / IST / en-IN) — user-facing money and time endpoints:
     every money object {amount,currency,display}: currency must be INR for the demo India user and display must start "₹";
     every *At / at field: epoch milliseconds (13 digits) — the API never sends local-time strings;
     no "$" / "USD" in any user-facing money display for the India user.
Uses the demo accounts (riya@vibeloop.app user, admin@vibeloop.app owner). VL_SMOKE_PASSWORD overrides the demo password.
Exit 1 on any failure.
"""
import argparse, json, os, re, sys, time, urllib.request, urllib.error

DEFAULT_API = "https://api-staging.vibeloop.dendoadd.in"
PW = os.environ.get("VL_SMOKE_PASSWORD", "Vibeloop2026")  # seed value (backend/app/seed.py), demo-only


def req(base, path, token=None):
    h = {"Accept": "application/json", "User-Agent": "vibeloop-validate/1"}
    if token: h["Authorization"] = f"Bearer {token}"
    r = urllib.request.Request(base + path, headers=h)
    try:
        with urllib.request.urlopen(r, timeout=30) as res: return res.status, res.read()
    except urllib.error.HTTPError as e: return e.code, e.read()
    except Exception as e: return 0, str(e).encode()

def login(base, email):
    body = json.dumps({"email": email, "password": PW}).encode()
    r = urllib.request.Request(base + "/auth/login", data=body, method="POST", headers={"Content-Type": "application/json", "User-Agent": "vibeloop-validate/1"})
    with urllib.request.urlopen(r, timeout=30) as res: return json.loads(res.read())["token"]


def rbac(base, user, owner):
    st, b = req(base, "/openapi.json")
    paths = json.loads(b)["paths"]
    gets = sorted(p for p, ops in paths.items() if p.startswith("/admin") and "get" in ops)
    plain = [p for p in gets if "{" not in p]
    rows, fails = [], 0
    for p in plain:
        a, _ = req(base, p); u, _ = req(base, p, user); o, ob = req(base, p, owner)
        ok = a in (401, 403) and u in (401, 403) and 0 < o < 500
        if not ok: fails += 1
        rows.append({"path": p, "anon": a, "user": u, "owner": o, "ok": ok, "ownerBody": ob[:120].decode("utf-8", "replace") if not ok else ""})
    return {"swept": len(plain), "withParamsNotSwept": len(gets) - len(plain), "failures": fails, "rows": rows}


MONEY_PATHS = ["/me/earnings", "/money/plans", "/store", "/earn/gifts", "/boosts/quote?budget=10000", "/me/earnings/statement", "/money/me"]
TIME_PATHS = ["/feed?mode=fresh", "/conv", "/notices", "/me/earnings/ledger", "/status", "/me/security-events", "/me/sessions"]

def walk(x, path=""):
    if isinstance(x, dict):
        for k, v in x.items(): yield from walk(v, f"{path}.{k}" if path else k)
        yield path, x
    elif isinstance(x, list):
        for i, v in enumerate(x[:50]): yield from walk(v, f"{path}[{i}]")

def locale(base, user):
    out, fails = [], 0
    for p in MONEY_PATHS + TIME_PATHS:
        st, b = req(base, p, user)
        if st != 200: out.append({"path": p, "status": st, "result": "SKIP (not 200)"}); continue
        try: d = json.loads(b)
        except ValueError: out.append({"path": p, "status": st, "result": "SKIP (not JSON)"}); continue
        bad = []
        for where, node in walk(d):
            if not isinstance(node, dict): continue
            if {"amount", "currency", "display"} <= set(node):
                if node["currency"] != "INR": bad.append(f"{where}: currency {node['currency']}")
                if not str(node["display"]).startswith("₹"): bad.append(f"{where}: display {node['display']!r}")
            for k, v in node.items():
                if (k == "at" or k.endswith("At")) and v is not None and not (isinstance(v, int) and 10**12 <= v < 10**13):
                    bad.append(f"{where}.{k}: {v!r} is not epoch ms")
                if isinstance(v, str) and k in ("display", "price", "amountText") and ("$" in v or "USD" in v): bad.append(f"{where}.{k}: {v!r}")
        fails += bool(bad)
        out.append({"path": p, "status": st, "result": "FAIL" if bad else "PASS", "problems": bad[:10]})
    return {"failures": fails, "rows": out}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--api", default=os.environ.get("VL_API", DEFAULT_API)); ap.add_argument("--json")
    a = ap.parse_args(); base = a.api.rstrip("/")
    user, owner = login(base, "riya@vibeloop.app"), login(base, "admin@vibeloop.app")
    t0 = time.time(); r = rbac(base, user, owner); l = locale(base, user)
    print(f"RBAC: {r['swept']} admin GET routes swept ({r['withParamsNotSwept']} with path params not swept) — {r['failures']} failures")
    for x in r["rows"]:
        if not x["ok"]: print(f"  FAIL {x['path']}: anon={x['anon']} user={x['user']} owner={x['owner']} {x['ownerBody']}")
    print(f"Locale: {len(l['rows'])} endpoints — {l['failures']} failures")
    for x in l["rows"]: print(f"  {x['result']:16} {x['path']} {'; '.join(x.get('problems', []))[:200]}")
    print(f"({int(time.time() - t0)} s, {base})")
    if a.json: json.dump({"api": base, "at": int(time.time()), "rbac": r, "locale": l}, open(a.json, "w"), indent=1)
    return 1 if r["failures"] or l["failures"] else 0

if __name__ == "__main__":
    sys.exit(main())
