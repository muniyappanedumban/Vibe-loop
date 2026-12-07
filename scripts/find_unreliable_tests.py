#!/usr/bin/env python3
"""Tests that both passed and failed on the very same code: the result depends on luck (time, order, load), not on the change.
Runs are collected when TEST_HISTORY names a file (backend/tests/conftest.py writes it). Use: find_unreliable_tests.py history.jsonl"""
import json, sys
from collections import defaultdict

def unreliable(lines) -> list[tuple[str, int, int]]:
    """(test, failed runs, all runs) over code where it did both; most often failing first."""
    seen: dict = defaultdict(lambda: [0, 0])
    for line in lines:
        try: r = json.loads(line); key = (r["test"], r["code"]); bad = r["ok"] is False
        except (ValueError, KeyError, TypeError): continue  # a run that was stopped can leave half a line
        seen[key][bad] += 1
    out: dict = defaultdict(lambda: [0, 0])
    for (test, _), (good, bad) in seen.items():
        if good and bad: out[test][0] += bad; out[test][1] += good + bad
    return sorted(((t, b, n) for t, (b, n) in out.items()), key=lambda x: (-x[1] / x[2], x[0]))

if __name__ == "__main__":
    if len(sys.argv) != 2: sys.exit(__doc__)
    with open(sys.argv[1], encoding="utf-8") as f: found = unreliable(f)
    for t, b, n in found: print(f"failed {b} of {n}  {t}")
    print(f"{len(found)} unreliable tests")
