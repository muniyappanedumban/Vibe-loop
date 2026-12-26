"""Code health gate: fail only on lint problems that the base commit doesn't have, so old code doesn't block and new problems can't come in.
A problem's key is file name + rule + message, counted: moving a file or its lines is not a new problem. Usage: python new_lint.py base.json head.json
Reads ruff (a list) and oxlint ({"diagnostics": [...]})."""
import json, os, re, sys
from collections import Counter


def rows(found) -> list:
    if isinstance(found, list): return found
    return [{"filename": d["filename"], "code": d.get("code") or "unreadable", "message": d["message"], "location": {"row": ((d.get("labels") or [{}])[0].get("span") or {}).get("line", 1)}} for d in found["diagnostics"]]


def key(r): return os.path.basename(r["filename"]), r["code"], re.sub(r"line \d+", "line", r["message"])      # "... from line 12" moves with the code


def new(base: list, head: list) -> list:
    left, out = Counter(map(key, base)), []
    for r in head:
        if left[key(r)] > 0: left[key(r)] -= 1
        else: out.append(r)
    return out


def self_test():
    a = {"filename": "/base/app/x.py", "code": "F401", "message": "`os` imported but unused", "location": {"row": 1}}
    moved = {**a, "filename": "/head/app/sub/x.py", "location": {"row": 9}}; other = {**a, "message": "`re` imported but unused"}
    assert new([a], [moved]) == [] and new([a], [moved, moved]) == [moved] and new([a], [other]) == [other] and new([a], []) == []
    again = lambda n: {**a, "code": "F811", "message": f"Redefinition of unused `x` from line {n}"}
    assert new([again(12)], [again(13)]) == []
    ox = lambda line: {"diagnostics": [{"filename": "web/src/x.ts", "code": "eslint(no-dupe-keys)", "message": "Duplicate key 'a'", "labels": [{"span": {"line": line}}]}, {"filename": "web/src/y.ts", "message": "Unexpected token", "labels": []}]}
    assert new(rows(ox(3)), rows(ox(8))) == [] and [(r["code"], r["location"]["row"]) for r in new([], rows(ox(8)))] == [("eslint(no-dupe-keys)", 8), ("unreadable", 1)]


if __name__ == "__main__":
    self_test(); base, head = (rows(json.load(open(p))) for p in sys.argv[1:3]); found = new(base, head)
    for r in found: at = f"{os.path.relpath(r['filename'])}"; row = r["location"]["row"]; print(f"::error file={at},line={row}::{at}:{row} {r['code']}: {r['message']}")      # the log shows only the words after ::
    print(f"lint: {len(base)} before, {len(head)} now, {len(found)} new"); sys.exit(1 if found else 0)
