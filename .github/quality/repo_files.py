"""Code health: files that break a checkout or a build without any test noticing. Unfinished merges, broken JSON, very large files. Run from the repo root."""
import json, os, re, subprocess, sys

BIG = 5_000_000
BIG_OK = ("docs/booklets/",)                                   # the printed guides
JSON_WITH_COMMENTS = re.compile(r"(^|/)(tsconfig[^/]*|\.eslintrc)\.json$|(^|/)\.vscode/")
MARK = re.compile(rb"^(<{7} |>{7} )", re.M)


def problems(path: str, data: bytes) -> list[str]:
    out = []
    if MARK.search(data): out.append("an unfinished merge (conflict markers)")
    if len(data) > BIG and not path.startswith(BIG_OK): out.append(f"{len(data) // 1_000_000} MB: large files don't belong in the repository")
    if path.endswith(".json") and not JSON_WITH_COMMENTS.search(path):
        try: json.loads(data.decode("utf-8-sig"))
        except ValueError as e: out.append(f"broken JSON: {e}")
    return out


def self_test():
    assert problems("a.py", b"x = 1\n" + b"<" * 7 + b" HEAD\n") and not problems("a.py", b"a <<<<<<< b\n")
    assert problems("a.json", b"{,}") and not problems("a.json", b"{}") and not problems("x/tsconfig.json", b"{ /* ok */ }")
    assert problems("a.bin", b"0" * (BIG + 1)) and not problems("docs/booklets/a.pdf", b"0" * (BIG + 1))


if __name__ == "__main__":
    self_test(); bad = 0
    for p in subprocess.run(["git", "ls-files", "-z"], capture_output=True, check=True, text=True).stdout.split("\0"):
        if not p or os.path.islink(p) or not os.path.isfile(p): continue
        with open(p, "rb") as f: data = f.read()
        for why in problems(p, data): bad += 1; print(f"::error file={p}::{why}")
    print(f"{bad} problem(s)"); sys.exit(1 if bad else 0)
