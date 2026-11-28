#!/usr/bin/env python3
"""EM-23-018: exception-state audit of the mobile app. For every screen component (exported PascalCase function in
mobile/src/screens and mobile/src/chat/screens) check, in its own body, for the four states a screen needs:
  loading  — LoadState loading / Skeleton* / ActivityIndicator / "Loading"
  error    — a .catch( / try { / LoadError / LoadState err / setErr
  empty    — LoadState empty / "No … yet" / ".length ?" fallback / ListEmptyComponent
  offline  — online() / OfflinePill / LoadState offline
Writes docs/registers/SCREEN_STATE_AUDIT.csv (screen, file, loading, error, empty, offline, calls_api, gap).
A screen that calls the API but has no error handling is flagged gap=error; that is the actionable list.
Static and heuristic: it reads code, it doesn't run the app (the crawler, scripts/crawl-mobile.mjs, does that)."""
import csv, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIRS = ["mobile/src/screens", "mobile/src/chat/screens"]
FN = re.compile(r"^export function ([A-Z]\w*)\s*\(", re.M)
P = {
    "loading": re.compile(r"LoadState[^>]*loading|Skeleton\w*|ActivityIndicator|Loading…|'Loading"),
    "error": re.compile(r"\.catch\(|try\s*\{|LoadError|LoadState[^>]*err|setErr\(|show\([^)]*'err'|\bbg\("),   # bg(): lib/sync.ts reports failures app-wide
    "empty": re.compile(r"LoadState[^>]*empty|ListEmptyComponent|>No [^<]{2,60}<|\bNo [a-z][^'\"`]{2,40} yet|\.length \?"),
    "offline": re.compile(r"\bonline\(\)|OfflinePill|LoadState[^>]*offline"),
}
API = re.compile(r"\b(call|must|api|apiCall|bg)\s*(<[^>]*>)?\(\s*['\"`](GET|POST|PUT|PATCH|DELETE)|useApi|fetch\(")


def bodies(src):
    ms = list(FN.finditer(src))
    for i, m in enumerate(ms):
        yield m.group(1), src[m.start(): ms[i + 1].start() if i + 1 < len(ms) else len(src)]


def main():
    rows = []
    for d in DIRS:
        for f in sorted(os.listdir(os.path.join(ROOT, d))):
            if not f.endswith(".tsx"): continue
            src = open(os.path.join(ROOT, d, f), encoding="utf-8").read()
            for name, body in bodies(src):
                if "return" not in body or "<" not in body: continue
                r = {"screen": name, "file": f"{d}/{f}", **{k: "yes" if p.search(body) else "" for k, p in P.items()}, "calls_api": "yes" if API.search(body) else ""}
                r["gap"] = "error" if r["calls_api"] and not r["error"] else ""
                rows.append(r)
    out = os.path.join(ROOT, "docs/registers/SCREEN_STATE_AUDIT.csv")
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, ["screen", "file", "loading", "error", "empty", "offline", "calls_api", "gap"]); w.writeheader(); w.writerows(rows)
    api = [r for r in rows if r["calls_api"]]
    print(f"{len(rows)} screens; {len(api)} call the API; with error handling {sum(1 for r in api if r['error'])}, loading {sum(1 for r in api if r['loading'])}, empty {sum(1 for r in api if r['empty'])}; gaps: {sum(1 for r in rows if r['gap'])}")
    for r in rows:
        if r["gap"]: print("  gap:", r["screen"], r["file"])


if __name__ == "__main__": main()
