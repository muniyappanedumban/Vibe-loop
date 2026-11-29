"""Post-deploy smoke test for dendo-80's areas — READ-ONLY, no transactions, no writes.
Usage:
  python scripts/smoke_dendo80.py --api https://api.example --site https://example [--token USER_TOKEN] [--admin ADMIN_TOKEN]
Tokens are optional (use a test account); without them only public checks run. Never pass a real customer's token.
Checks (each: PASS / FAIL / SKIP / NOT-DEPLOYED when the route answers 404 because its PR isn't merged yet):
  public  : /health, /app-config, Ads Manager shell /ads/ (+ noindex), short link switch-off (/l/xxx → 404), live @ID check
  user    : my payments, push prefs (pause/budget), Hush settings, chat lists, storage breakdown, in-chat search,
            monetization eligibility, link blocklist, business account (404 = no account is fine)
  admin   : Vibe Reach overview, cache stats, audit CSV (limit 1), promo links, monetization criteria, link blocklist
Exit code 1 if any FAIL."""
import argparse, json, sys, urllib.error, urllib.request

ap = argparse.ArgumentParser(); ap.add_argument("--api", required=True); ap.add_argument("--site", default="")
ap.add_argument("--token", default=""); ap.add_argument("--admin", default=""); a = ap.parse_args()
API, SITE = a.api.rstrip("/"), (a.site or a.api).rstrip("/")
rows = []

def get(url, tok="", raw=False):
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {tok}"} if tok else {})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            body = r.read(); return r.status, dict(r.headers), (body if raw else (json.loads(body) if body[:1] in (b"{", b"[") else body))
    except urllib.error.HTTPError as e: return e.code, dict(e.headers), None
    except Exception as e: return 0, {}, str(e)

def check(name, url, tok="", ok=(200,), expect=None, allow404=False, raw=False):
    st, h, body = get(url, tok, raw)
    if st == 404 and allow404: rows.append((name, "NOT-DEPLOYED", f"{st}")); return
    good = st in ok and (expect is None or expect(st, h, body))
    rows.append((name, "PASS" if good else "FAIL", f"{st}"))

check("health", f"{API}/health", expect=lambda s, h, b: isinstance(b, dict) and b.get("ok") is True)
check("app-config", f"{API}/app-config")
check("Ads Manager shell /ads/", f"{SITE}/ads/", raw=True, expect=lambda s, h, b: b and b"Adworks" in b)
check("Ads Manager noindex", f"{SITE}/ads/", raw=True, expect=lambda s, h, b: "noindex" in (h.get("X-Robots-Tag", "") + h.get("x-robots-tag", "")) or (b and b"noindex" in b))
check("short links off by default (/l/xxx → 404)", f"{API}/l/smoketest0", ok=(404,))
check("live @ID check", f"{API}/handles/check?h=smoke.test.zz", allow404=True, expect=lambda s, h, b: isinstance(b, dict) and "available" in b)

if a.token:
    T = a.token
    for name, path in [("my payments", "/me/orders?limit=1"), ("push prefs", "/me/push-prefs"), ("Hush settings", "/me/hush-settings"),
                       ("chat lists", "/me/chat-lists"), ("storage breakdown", "/me/storage"), ("in-chat search (global q)", "/search/messages?q=smoke"),
                       ("monetization eligibility", "/me/monetization/eligibility"), ("link blocklist", "/safety/link-blocklist")]:
        check(name, f"{API}{path}", T, allow404=True)
    check("business account (404 = none, fine)", f"{API}/business/account", T, ok=(200, 404))
else:
    rows.append(("user checks", "SKIP", "no --token"))

if a.admin:
    A = a.admin
    for name, path in [("Vibe Reach overview", "/admin/reach/overview?days=7"), ("cache stats", "/admin/cache/stats"), ("audit CSV", "/admin/audit.csv?limit=1"),
                       ("promo links", "/admin/promo-links"), ("monetization criteria", "/admin/monetization/eligibility"), ("link blocklist (admin)", "/admin/safety/link-blocklist")]:
        check(name, f"{API}{path}", A, allow404=True, raw=path.endswith("limit=1"))
else:
    rows.append(("admin checks", "SKIP", "no --admin"))

w = max(len(r[0]) for r in rows)
for n, s, d in rows: print(f"{n:<{w}}  {s:<12} {d}")
print("—", {k: sum(1 for r in rows if r[1] == k) for k in ("PASS", "FAIL", "NOT-DEPLOYED", "SKIP")})
sys.exit(1 if any(r[1] == "FAIL" for r in rows) else 0)
