#!/usr/bin/env python3
"""EM-23-021 placeholder scan: fail if shipped code carries unfinished markers.

Flags lorem ipsum, TODO/FIXME/XXX/HACK markers, `raise NotImplementedError`, "not implemented" strings, and
dummy/fake data strings in backend/app, mobile/src and admin/src. Honest "coming soon" notices are allowed only at
the places listed in ALLOW (each says why), so a new one has to be added here on purpose.
Run: python3 scripts/check_placeholders.py [repo-root]   (exit 1 with file:line list on any hit)
"""
import pathlib, re, sys

ROOTS = ["backend/app", "mobile/src", "admin/src"]
EXT = {".py", ".ts", ".tsx", ".js", ".jsx"}
RULES = [
    ("lorem", re.compile(r"lorem ipsum", re.I)),
    ("marker", re.compile(r"(#|//|/\*|\*)\s*(TODO|FIXME|XXX|HACK)\b")),
    ("stub", re.compile(r"raise NotImplementedError|throw new Error\(['\"]not implemented", re.I)),
    ("not-implemented", re.compile(r"['\"][^'\"]*\bnot (yet )?implemented\b", re.I)),
    ("coming-soon", re.compile(r"coming soon", re.I)),
    ("dummy", re.compile(r"['\"`][^'\"`]*\b(dummy|fake) (data|user|value)s?\b", re.I)),
]
# (path, rule): why it is allowed
ALLOW = {
    ("backend/app/public_site.py", "coming-soon"): "honest store-link fallback when PLAY_URL is unset",
    ("backend/app/seed_v5.py", "coming-soon"): "seeded Get-the-Apps page: iPhone build not released",
    ("mobile/src/screens/GamesHub.tsx", "coming-soon"): "games list marks a game that is not built yet (g.built false), from the Mac line",
    ("mobile/src/screens/Studio.tsx", "coming-soon"): "NotReady notice for AR lenses (no face detection in build)",
    ("mobile/src/screens/StudioHub.tsx", "coming-soon"): "comment describing the NotReady convention",
}

def scan(base="."):
    hits = []
    for root in ROOTS:
        for p in sorted(pathlib.Path(base, root).rglob("*")):
            if p.suffix not in EXT or "node_modules" in p.parts or "__pycache__" in p.parts: continue
            rel = p.relative_to(base).as_posix()
            for n, line in enumerate(p.read_text(errors="ignore").splitlines(), 1):
                for name, rx in RULES:
                    if rx.search(line) and (rel, name) not in ALLOW: hits.append((rel, n, name, line.strip()[:120]))
    return hits

if __name__ == "__main__":
    hits = scan(sys.argv[1] if len(sys.argv) > 1 else ".")
    for h in hits: print("%s:%d [%s] %s" % h)
    print(f"placeholder scan: {len(hits)} hit(s)"); sys.exit(1 if hits else 0)
