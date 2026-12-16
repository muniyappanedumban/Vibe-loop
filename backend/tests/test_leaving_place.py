"""Who is leaving stands in ONE place: settings["deletedAt"]. A look anywhere else is always empty, so it would never hide anybody (found three times on 16 Dec)."""
import pathlib, re

WRONG = re.compile(r"""profile[^=\n]{0,12}\.get\(["']deletedAt["']\)|profile\[["']deletedAt["']\]|getattr\(\w+, ["']deleted_at["']""")

def test_leaving_is_looked_up_in_the_settings():
    bad = [f"{p}:{n}" for p in sorted(pathlib.Path("app").rglob("*.py")) for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if WRONG.search(line)]
    assert not bad, bad
