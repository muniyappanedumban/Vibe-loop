#!/usr/bin/env python3
"""The assistant's name in everything a person can see: "RJI AI" and "RJI" -> "RAJI" (owner, 13 Dec 2026: only RAJI, no "AI" in its name).

  python3 scripts/rename_raji.py           apply (safe to run twice: the second run changes nothing)
  python3 scripts/rename_raji.py --check   change nothing; exit 1 and list every place the old name is still written

What it never changes: code names (rji, features.rji, /rji/ routes, file names, RJI_ENGINES_DIR and other NAMES_WITH_UNDERSCORES), old migrations.
Labels on things a model made ("Made with AI", "AI-generated", "an AI assistant is speaking") are a rule, not the name: they stay.
"""
import pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TREES = ("mobile", "admin", "web", "landing", "backend", "docs/legal", "docs/guides", "docs/product")
SKIP_DIRS = ("node_modules/", "backend/alembic/", "backend/migrations/", "mobile/android/", "mobile/ios/", "/dist/", "/build/", "/.expo/", "__pycache__/")
TEXT = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".json", ".py", ".html", ".css", ".md", ".txt", ".svg", ".xml", ".yml", ".yaml", ".webmanifest"}
SKIP_FILES = {"package-lock.json", "test_raji_name.py"}
# The name as a word, with " AI" after it when written so. A letter, digit, _ or - joined to it is a code name (RJI_ENGINES_DIR, RJI1, RJI-AI/ folder): left alone.
NAME = re.compile(r"(?:(?<![A-Za-z0-9_/-])|(?<=\\[nt]))RJI(?:[  ]AI)?(?![A-Za-z0-9_]|-AI|-owned)")
LEFT = re.compile(r"(?<![A-Za-z0-9_/-])RJI(?![A-Za-z0-9_]|-AI/)")


def files():
    out = subprocess.run(["git", "ls-files", "-z", "--", *TREES], cwd=ROOT, capture_output=True, check=True).stdout.decode().split("\0")
    for f in out:
        p = pathlib.PurePosixPath(f)
        if not f or p.suffix not in TEXT or p.name in SKIP_FILES or any(d in f or f.startswith(d) for d in SKIP_DIRS): continue
        yield f


def renamed(text: str) -> str:
    out = NAME.sub("RAJI", text)
    return re.sub(r"\b(an) RAJI\b", "a RAJI", out).replace("An RAJI", "A RAJI")      # "an RJI plan" -> "a RAJI plan"


def main() -> int:
    check = "--check" in sys.argv; changed = 0; left = []
    for f in files():
        p = ROOT / f
        try: text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, FileNotFoundError): continue
        if "RJI" not in text: continue
        out = renamed(text)
        if check:
            left += [f"{f}: …{out[max(0, m.start() - 30):m.end() + 20]}…".replace("\n", " ") for m in LEFT.finditer(text)]
        elif out != text: p.write_text(out, encoding="utf-8"); changed += 1
    if check:
        for line in left[:60]: print(line)
        print(f"{len(left)} places still say RJI"); return 1 if left else 0
    print(f"{changed} files changed"); return 0


if __name__ == "__main__": sys.exit(main())
