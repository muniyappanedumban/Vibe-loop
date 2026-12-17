#!/usr/bin/env python3
"""The "Hello RAJI" word files for Admin > RAJI > Voice (rji_voice wakeModel): reads an unzipped Vosk small model and prints its file list with SHA-256.
  python3 scripts/wake_files.py <unzipped folder> <https address the folder is served from> <version>
It also looks for the words "hello", "hey" and "raj" (what the app listens for, rjiAlways.ts WAKE) in the model's word list. A word the model doesn't know is never heard: then "Hello RAJI" can't work with it.
Nothing is downloaded or uploaded here."""
import hashlib, json, pathlib, re, sys

WORDS = ("hello", "hey", "raj")

def known(root: pathlib.Path) -> dict[str, bool]:
    """words.txt when the model has one, else the symbol table inside Gr.fst (each word: 4 bytes of length, then the word)."""
    txt = next(iter(root.rglob("words.txt")), None)
    if txt: have = {l.split()[0] for l in txt.read_text(errors="replace").splitlines() if l.split()}; return {w: w in have for w in WORDS}
    g = next(iter(root.rglob("Gr.fst")), None); raw = g.read_bytes() if g else b""
    return {w: len(w).to_bytes(4, "little") + w.encode() in raw for w in WORDS}

def manifest(root: pathlib.Path, base: str, version: str) -> dict:
    if not base.startswith("https://"): raise SystemExit("The address must start with https://")
    files = [p for p in sorted(root.rglob("*")) if p.is_file() and p.name not in ("README", ".DS_Store")]; out = []
    for p in files:
        rel = p.relative_to(root).as_posix()
        if not re.fullmatch(r"[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*", rel): raise SystemExit(f"File name not allowed: {rel}")
        out.append({"path": rel, "url": f"{base.rstrip('/')}/{rel}", "sha256": hashlib.sha256(p.read_bytes()).hexdigest()})
    if not 0 < len(out) <= 40: raise SystemExit(f"{len(out)} files: 1 to 40 are allowed")
    return {"version": version, "files": out}

if __name__ == "__main__":
    if len(sys.argv) != 4: raise SystemExit(__doc__)
    root = pathlib.Path(sys.argv[1]); w = known(root); print(json.dumps(manifest(root, sys.argv[2], sys.argv[3]), indent=1))
    miss = [k for k, v in w.items() if not v]; print("Words not in this model: " + ", ".join(miss) if miss else "All wake words are in this model.", file=sys.stderr); sys.exit(3 if "raj" in miss else 0)
