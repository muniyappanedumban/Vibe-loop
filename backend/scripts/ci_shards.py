#!/usr/bin/env python3
"""Splits the backend test files over the CI runners by how long each file takes (was: every 10th file, which left one runner with 61 minutes
and another with 15). Every file goes to exactly one shard: heaviest first, always to the shard with the least work so far.

  python scripts/ci_shards.py 3 16            the files of shard 3 of 16, one per line
  python scripts/ci_shards.py --record DIR    rewrite scripts/ci_test_seconds.json from the junit files CI uploads (artifacts backend-times-*). Best from
                                              about five runs, one folder each (for r in RUN...: gh run download $r -p 'backend-times-*' -D DIR/$r):
                                              GitHub's machines differ by half in speed, so the middle value of a file counts
  python scripts/ci_shards.py --print FILE    one line CI_TIMES {file: seconds} from one junit file; CI writes it in each shard's log
  gh run view RUN --log | python scripts/ci_shards.py --record -      the same as --record DIR, from those lines, without downloading anything

The first times (13 Dec) are estimates: CI printed only each shard's slowest 15 tests, the rest is tests x average. Record again when the shards drift apart
(26 Dec: 18 to 37 min).
A file that has no recorded time yet counts as its number of tests x SECONDS_PER_TEST, so a new file needs no change here."""
import json, pathlib, re, statistics, sys
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[1]
TIMES = ROOT / "scripts" / "ci_test_seconds.json"
SECONDS_PER_TEST = 3.4      # worker seconds, setup included (CI run of 26 Dec 2026, tables only emptied between tests)


def files() -> list[str]: return sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "tests").rglob("test_*.py"))

def seconds(f: str, known: dict) -> float:
    if f in known: return float(known[f])
    return max(1, len(re.findall(r"^\s*(?:async )?def test_", (ROOT / f).read_text(encoding="utf-8"), re.M))) * SECONDS_PER_TEST

def split(weights: dict[str, float], n: int) -> list[list[str]]:
    out, load = [[] for _ in range(n)], [0.0] * n
    for f in sorted(weights, key=lambda f: (-weights[f], f)):
        i = load.index(min(load)); out[i].append(f); load[i] += weights[f]
    return out

def plan(n: int) -> list[list[str]]:
    known = json.loads(TIMES.read_text()) if TIMES.exists() else {}
    return split({f: seconds(f, known) for f in files()}, n)

def times(xml, real: set[str], got: dict[str, float]) -> dict[str, float]:
    for c in ET.parse(xml).iter("testcase"):      # classname = tests.test_x, or tests.test_x.TestClass
        parts = (c.get("classname") or "").split(".")
        f = next((p for k in range(len(parts), 0, -1) if (p := "/".join(parts[:k]) + ".py") in real), None)
        if f: got[f] = got.get(f, 0) + float(c.get("time") or 0)
    return got

def from_log(lines, real: set[str]) -> dict[str, float]:
    got: dict[str, float] = {}
    for l in lines:
        if (i := l.find("CI_TIMES {")) >= 0:
            try: got.update({f: float(v) for f, v in json.loads(l[i + 9:]).items() if f in real})
            except ValueError: pass      # a line that was cut off
    return got

def record(folder: str) -> int:
    runs: dict[str, dict] = {}; real = set(files())
    if folder == "-": runs["-"] = from_log(sys.stdin, real)
    else:
        for x in pathlib.Path(folder).rglob("*.xml"): times(x, real, runs.setdefault(x.relative_to(folder).parts[0], {}))      # one folder: a run, or one part of the only run
    got = {f: statistics.median(r[f] for r in runs.values() if f in r) for f in {f for r in runs.values() for f in r}}
    if not got: sys.exit("No test times found: nothing was changed")
    old = json.loads(TIMES.read_text()) if TIMES.exists() else {}
    new = {f: round(v, 1) for f, v in sorted({**{f: v for f, v in old.items() if f in real}, **got}.items())}
    TIMES.write_text(json.dumps(new, indent=0) + "\n"); return len(got)


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == "--record": print(f"{record(a[1])} files recorded")
    elif len(a) == 2 and a[0] == "--print": print("CI_TIMES " + json.dumps({f: round(v, 1) for f, v in times(a[1], set(files()), {}).items()}))
    elif len(a) == 2 and all(x.isdigit() for x in a) and 1 <= int(a[0]) <= int(a[1]): print("\n".join(plan(int(a[1]))[int(a[0]) - 1]))
    else: sys.exit(__doc__)
