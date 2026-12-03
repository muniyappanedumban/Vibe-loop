"""Code health gate: fail only on lint problems that the base commit doesn't have, so old code doesn't block and new problems can't come in.
A problem's key is file name + rule + message, counted: moving a file or its lines is not a new problem. Usage: python new_lint.py base.json head.json"""
import json, os, re, sys
from collections import Counter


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


if __name__ == "__main__":
    self_test(); base, head = (json.load(open(p)) for p in sys.argv[1:3]); found = new(base, head)
    for r in found: print(f"::error file={os.path.relpath(r['filename'])},line={r['location']['row']}::{r['code']}: {r['message']}")
    print(f"lint: {len(base)} before, {len(head)} now, {len(found)} new"); sys.exit(1 if found else 0)
