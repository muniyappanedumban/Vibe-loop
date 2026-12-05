"""The app reads a feature as ON only when /app-config says exactly true (mobile/src/lib/config.ts useFeature/feature/needs).
So every key the app asks for by name must be one the server sends, or the app would hide something the admin has ON."""
import os, re

ROOT = os.path.join(os.path.dirname(__file__), "..", "..", "mobile")
ASKS = re.compile(r"""\b(?:useFeature|feature|needs)\(\s*['"]([A-Za-z0-9_.]+)['"]""")


def app_keys() -> set[str]:
    out = set()
    for base in ("src", "app"):
        for d, _, files in os.walk(os.path.join(ROOT, base)):
            for f in files:
                if f.endswith((".ts", ".tsx")): out |= set(ASKS.findall(open(os.path.join(d, f), encoding="utf-8").read()))
    return out


def test_the_scan_finds_the_app_reads():
    ks = app_keys(); assert len(ks) >= 40, sorted(ks)      # 64 on 5 Dec: a broken pattern would find none and prove nothing


def test_every_key_the_app_reads_is_sent_by_app_config(client):
    f = client.get("/app-config").json()["features"]
    missing = sorted(k for k in app_keys() if not isinstance(f.get(k), bool))
    assert not missing, f"the app asks for these but /app-config doesn't send them (they would read OFF): {missing}"
