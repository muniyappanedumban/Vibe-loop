"""Test honesty: a change may not quietly switch tests off. Looks only at lines this change adds to test files. Run from the repo root: silent_tests.py BASE"""
import re, subprocess, sys

TEST = re.compile(r"(^|/)(tests?|e2e)/|\.(test|spec)\.[cm]?[jt]sx?$")
RULES = [
    (re.compile(r"\b(test|it|describe|suite)\.only\(|\bonly:\s*true\b"), "only this test runs, the others are silently left out"),
    (re.compile(r"\b(test|it|describe|suite)\.(skip|todo)\(|\b(xit|xdescribe|xtest)\("), "the test is switched off"),
    (re.compile(r"@pytest\.mark\.(skip|xfail)\s*(\(\s*\))?\s*(#.*)?$"), "the test is switched off without a reason"),
    (re.compile(r"^\s*assert\s+True\s*(#.*)?$|\bassert\.ok\(true\)"), "this check can never fail"),
    (re.compile(r"\|\|\s*true\b.*\b(pytest|test:unit)\b|\b(pytest|test:unit)\b.*\|\|\s*true\b"), "a failing test run would count as passed"),
]


def problems(line: str) -> list[str]: return [why for rx, why in RULES if rx.search(line)]


def added(diff: str):
    """(file, line number, text) of every added line."""
    path, no = "", 0
    for l in diff.split("\n"):
        if l.startswith("+++ "): path = l[6:] if l.startswith("+++ b/") else ""
        elif l.startswith("@@"): no = int(re.search(r"\+(\d+)", l)[1])
        elif l.startswith("+"): yield path, no, l[1:]; no += 1


def self_test():
    for bad in ("test.only('a', () => {", "it.skip('a', f)", "@pytest.mark.skip", "@pytest.mark.xfail()", "    assert True", "run: pytest -q || true"): assert problems(bad), bad
    for ok in ("test('only one', () => {", "@pytest.mark.skipif(not PG, reason='x')", "@pytest.mark.skip(reason='needs ffmpeg')", "assert True is x", "rx.test(a) || true"): assert not problems(ok), ok
    assert list(added("+++ b/a.py\n@@ -1,0 +5,2 @@\n+x\n+y")) == [("a.py", 5, "x"), ("a.py", 6, "y")]


if __name__ == "__main__":
    self_test(); bad = 0
    diff = subprocess.run(["git", "diff", "-U0", "--no-color", "--no-ext-diff", sys.argv[1], "HEAD"], capture_output=True, check=True).stdout.decode("utf-8", "replace")
    for path, no, text in added(diff):
        if not TEST.search(path): continue
        for why in problems(text): bad += 1; print(f"::error file={path},line={no}::{why}")
    print(f"{bad} problem(s)"); sys.exit(1 if bad else 0)
