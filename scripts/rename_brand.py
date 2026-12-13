#!/usr/bin/env python3
"""Rename the product in everything a person can see: VibeLoop -> LoopVib (owner, 13 Dec 2026).

  python3 scripts/rename_brand.py           apply (safe to run twice: the second run changes nothing)
  python3 scripts/rename_brand.py --check   change nothing; exit 1 and list every place the old name is still written (CI)

What it changes: the written name "VibeLoop" and "VIBELOOP" in the app, admin, web, landing and server sources, their tests and the language packs.
What it never changes (people would lose data, sign-ins or updates): anything in lower case (app ids, addresses, deep links, storage keys, emails,
session names), old migrations, and the technical names in KEEP below. Those are hidden names; .coord/RENAME_LOOPVIB_13DEC.md lists them.
"""
import pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TREES = ("mobile", "admin", "web", "landing", "backend", "docs/legal", "docs/guides", "docs/product", "docs/booklets")   # the docs a person outside the team may be given; the rest of docs/ is the team's own record
SKIP_DIRS = ("node_modules/", "backend/alembic/", "backend/migrations/", "mobile/android/", "mobile/ios/", "/dist/", "/build/", "/.expo/", "__pycache__/")
TEXT = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".json", ".py", ".html", ".css", ".md", ".txt", ".svg", ".xml", ".yml", ".yaml", ".webmanifest", ".astro", ".mdx"}
SKIP_FILES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "test_brand_name.py", "test_brand_name_db.py"}   # the two tests must write the old name to test the change

# Technical names that stay. Each is matched as a whole; the name inside it is not touched.
KEEP = [r"X-VibeLoop-[A-Za-z]+",                 # webhook header names partners already read
        r"VibeLoop-Webhooks/\d+", r"VibeLoopLinkPreview/[\d.]+",   # our User-Agent strings (other sites' allow-lists)
        r"-//VibeLoop//[A-Za-z]+//EN",           # calendar file product id
        r"[\w.]+@VibeLoop\.app",                # an address is not the name: the old domain still receives mail
        r"offByVibeLoop",                        # API field name
        r"VibeLoop_Complete_Requirements_Document",
        r"VIBELOOP-DOCUMENTATION", r"VIBELOOP_[A-Z0-9_]+", r"[A-Z0-9]+_VIBELOOP\b"]   # folder and environment names
KEEP_RE = re.compile("|".join(f"(?:{k})" for k in KEEP))
# The name as a word. A letter, digit or _ straight before or after it means it is part of a code name: left alone and reported by --check
# unless KEEP lists it. "\nVibeLoop" in a string is a line break then the name, so n and t after a backslash do not count.
NAME = re.compile(r"(?:(?<![A-Za-z0-9_])|(?<=\\[nt]))(VibeLoop|VIBELOOP)(?![A-Za-z0-9_])")
ANY = re.compile(r"VibeLoop|VIBELOOP")
SPLIT = re.compile(r"vibe<[^>]{1,40}>loop", re.I)      # the name in two colours (Vibe<b>Loop</b>): reported, changed by hand
# The new name must be as protected as the old one: nobody may take it as a handle, and no advert may pose as it. The old name stays protected too.
ALSO = [("backend/app/v2common.py", '"support", "vibeloop", "staff"', '"support", "vibeloop", "loopvib", "staff"'),
        ("backend/app/system_voice.py", '_BRANDS = ("vibeloop", "vibel00p")', '_BRANDS = ("vibeloop", "vibel00p", "loopvib", "l00pvib")'),
        # the one place the name is WRITTEN in small letters for people to read: the wordmark on the welcome and splash screens (the key keeps its name)
        ("mobile/src/screens/Onboarding.tsx", '"app.screens.Onboarding.vibeloop", "vibeloop")', '"app.screens.Onboarding.vibeloop", "loopvib")'),
        ("backend/app/i18n_packs/_app_strings.json", '"app.screens.Onboarding.vibeloop": "vibeloop"', '"app.screens.Onboarding.vibeloop": "loopvib"')]
NEW = {"VibeLoop": "LoopVib", "VIBELOOP": "LOOPVIB"}


def files():
    out = subprocess.run(["git", "ls-files", "-z", "--", *TREES], cwd=ROOT, capture_output=True, check=True).stdout.decode().split("\0")
    for f in out:
        p = pathlib.PurePosixPath(f)
        if not f or p.suffix not in TEXT or p.name in SKIP_FILES or any(d in f"{f}" or f.startswith(d) for d in SKIP_DIRS) or f == "scripts/rename_brand.py": continue
        yield f


def renamed(text: str) -> tuple[str, list[str]]:
    """The text with the name changed, and what is left that is neither changed nor kept."""
    kept = [(m.start(), m.end()) for m in KEEP_RE.finditer(text)]
    inside = lambda i: any(a <= i < b for a, b in kept)
    out = NAME.sub(lambda m: m.group(0) if inside(m.start()) else NEW[m.group(1)], text)
    kept2 = [(m.start(), m.end()) for m in KEEP_RE.finditer(out)]
    left = [out[max(0, m.start() - 30):m.end() + 20].replace("\n", " ") for m in ANY.finditer(out) if not any(a <= m.start() < b for a, b in kept2)]
    return out, left


def main() -> int:
    check = "--check" in sys.argv; changed = 0; todo = []; odd = []
    for f in files():
        p = ROOT / f
        try: text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, FileNotFoundError): continue
        odd += [f"{f}: …{m.group(0)}…" for m in SPLIT.finditer(text)]
        if not ANY.search(text): continue
        new, left = renamed(text)
        odd += [f"{f}: …{x}…" for x in left]
        if new != text:
            changed += 1
            if check: todo.append(f)
            else: p.write_text(new, encoding="utf-8")
    for f, old, new in ALSO:
        p = ROOT / f; text = p.read_text(encoding="utf-8") if p.exists() else ""
        if new in text: continue
        if old not in text: odd.append(f"{f}: the line that protects the name was not found; add the new name by hand"); continue
        changed += 1
        if check: todo.append(f)
        else: p.write_text(text.replace(old, new), encoding="utf-8")
    if check:
        for f in todo[:200]: print(f"old name: {f}")
        for x in odd[:200]: print(f"code name not on the KEEP list: {x}")
        print(f"{len(todo)} file(s) still write the old name; {len(odd)} code name(s) need a decision" if todo or odd else "No old name in anything a person can see.")
        return 1 if todo or odd else 0
    print(f"Changed {changed} file(s)." + (f" {len(odd)} code name(s) left; run --check." if odd else ""))
    return 0


if __name__ == "__main__": sys.exit(main())
