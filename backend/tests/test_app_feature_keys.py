"""The app reads a feature as ON only when /app-config says exactly true (mobile/src/lib/config.ts useFeature/feature/needs).
So every key the app asks for by name must be one the server sends, or the app would hide something the admin has ON."""
import os, re

REAL_MONEY_DEFAULTS = True      # conftest: the values as shipped

ROOT = os.path.join(os.path.dirname(__file__), "..", "..", "mobile")
ASKS = re.compile(r"""\b(?:useFeature|useFlag|feature|needs)\(\s*['"]([A-Za-z0-9_.]+)['"]|\bneeds:\s*['"]([A-Za-z0-9_.]+)['"]""")      # useFlag: Chats.tsx's name for useFeature


def app_keys() -> set[str]:
    out = set()
    for base in ("src", "app"):
        for d, _, files in os.walk(os.path.join(ROOT, base)):
            for f in files:
                if f.endswith((".ts", ".tsx")): out |= {a or b for a, b in ASKS.findall(open(os.path.join(d, f), encoding="utf-8").read())}
    return out


def test_the_scan_finds_the_app_reads():
    ks = app_keys(); assert len(ks) >= 40, sorted(ks)      # 64 on 5 Dec: a broken pattern would find none and prove nothing


def test_every_key_the_app_reads_is_sent_by_app_config(client):
    f = client.get("/app-config").json()["features"]
    missing = sorted(k for k in app_keys() if not isinstance(f.get(k), bool))
    assert not missing, f"the app asks for these but /app-config doesn't send them (they would read OFF): {missing}"


def test_the_apps_built_in_switches_match_the_server():
    """mobile/src/lib/defaultFeatures.ts lists every switch the server ships ON, so the app's first launch (before /app-config) shows the same."""
    from app.config_resolver import BASE
    src = open(os.path.join(ROOT, "src", "lib", "defaultFeatures.ts"), encoding="utf-8").read()
    app = set(re.findall(r"^  '([^']+)',$", src, re.M)); server = {k for k, v in BASE["features"].items() if v is True}
    assert app == server, (f"defaultFeatures.ts differs from the server. Only in the app: {sorted(app - server)}; only on the server: {sorted(server - app)}. "
                           "Regenerate: every key of BASE['features'] that is True, sorted, one per line.")
