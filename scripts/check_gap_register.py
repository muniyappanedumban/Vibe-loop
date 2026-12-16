"""Counts the rows of docs/MASTER_GAP_REGISTER.csv, the one list of requirements, and refuses a false "done".

    python3 scripts/check_gap_register.py            # print the counts; exit 1 when a row breaks a rule
    python3 scripts/check_gap_register.py --list "TEST FAILED"   # also name the rows of one status

Counts in a report come from here, never typed by hand.
"""
import collections
import csv
import pathlib
import re
import sys

FILE = pathlib.Path(__file__).resolve().parent.parent / "docs" / "MASTER_GAP_REGISTER.csv"
DONE = "COMPLETED - VERIFIED"
REASON = ("BLOCKED", "NOT APPLICABLE")
STATUS = ("NOT STARTED", "PARTIALLY IMPLEMENTED", "IMPLEMENTED - NOT TESTED", "TEST FAILED", "PENDING", "BLOCKED", DONE, "NOT APPLICABLE")
KINDS = ("feature", "small", "fault")
# a run (number of the GitHub run, or a count that passed) or a look (on which device or browser, and when)
PROOF = re.compile(r"CI run \d{8,}|\b\d+ passed\b|^Run: .*(simulator|emulator|browser|web build)|\bseen in (Chrome|a browser)|\S+\.(png|jpg)", re.I)
# the repository is public
PRIVATE = re.compile(r"(?<![\w@])[6-9]\d{9}(?!\d)|\+91[ -]?\d|\b\d{1,3}(?:\.\d{1,3}){3}\b|[\w.+-]+@[\w-]+\.\w+|https?://")


def problems(rows: list[dict]) -> list[str]:
    bad, seen = [], set()
    for r in rows:
        i, s, proof = r["id"], r["status_23"], (r["proof_23"] or "").strip()
        if i in seen: bad.append(f"{i}: the id stands twice")
        seen.add(i)
        if s not in STATUS: bad.append(f"{i}: unknown status {s!r}")
        if r["kind"] not in KINDS: bad.append(f"{i}: unknown kind {r['kind']!r}")
        if not (r["admin"] or "").strip(): bad.append(f"{i}: no admin switch or page")
        if s == DONE and not PROOF.search(proof): bad.append(f"{i}: {DONE} names no run and no picture")
        if s in REASON and not proof: bad.append(f"{i}: {s} without a reason")
        if PRIVATE.search(" ".join(v or "" for v in r.values() if isinstance(v, str))): bad.append(f"{i}: looks like a phone number, an address or a mail")
    return bad


def main(argv: list[str]) -> int:
    with FILE.open(newline="", encoding="utf-8") as f: rows = list(csv.DictReader(f))
    n, kinds = collections.Counter(r["status_23"] for r in rows), collections.Counter(r["kind"] for r in rows)
    for s in STATUS: print(f"{n[s]:5}  {s}")
    print(f"{len(rows):5}  all rows (" + ", ".join(f"{k} {kinds[k]}" for k in KINDS) + ")")
    if len(argv) > 1 and argv[0] == "--list":
        for r in rows:
            if r["status_23"] == argv[1]: print(f"  {r['id']}: {r['title'][:110]}")
    bad = problems(rows)
    for b in bad: print("WRONG", b)
    return 1 if bad or not rows else 0


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
