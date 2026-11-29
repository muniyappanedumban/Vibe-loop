#!/usr/bin/env python3
"""Fails if a retired password is back in any tracked file. Compares hashes, so this file doesn't contain it, and prints
file:line only, never the text. Run: python3 scripts/check_old_secrets.py   (CI-able; needs git, no packages)."""
import hashlib, importlib.util, pathlib, subprocess, sys
root = pathlib.Path(__file__).resolve().parent.parent
sp = importlib.util.spec_from_file_location("sp", root / "backend/app/seed_password.py"); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)

def hits(data: bytes) -> list[int]:
    out = []
    for n, line in enumerate(data.split(b"\n"), 1):
        for size in set(m.RETIRED.values()):
            if any(hashlib.sha256(line[i:i + size]).hexdigest() in m.RETIRED for i in range(len(line) - size + 1)): out.append(n); break
    return out

def main(files=None) -> int:
    names = files or subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True).stdout.decode().split("\0")
    bad = seen = 0
    for n in filter(None, names):
        p = root / n
        if not p.is_file() or p.is_symlink(): continue
        data = p.read_bytes()
        if b"\0" in data[:8000]: continue                      # binary
        seen += 1
        for ln in hits(data): print(f"{n}:{ln}: a retired password is in this file"); bad += 1
    if not seen: print("No files were read: this check did not run."); return 2
    print(f"{seen} files checked, {bad} found"); return 1 if bad else 0

if __name__ == "__main__": sys.exit(main(sys.argv[1:] or None))
