"""One address, one place. A second route on the same method and address, or one that stands behind an earlier route which already takes it ("/shop/{id}" before "/shop/list"), is never reached:
the button gets another part's answer. On 26 Dec two pages were broken that way and no test saw it."""
import re
from collections import defaultdict

ANY = {"path": ".*", "int": "[0-9]+", "float": r"[0-9]+(?:\.[0-9]+)?", "uuid": "[0-9a-fA-F-]{36}"}
VALUE = {"path": "zq9/zq9", "int": "7", "float": "7.5", "uuid": "00000000-0000-0000-0000-000000000000"}
HOLE = re.compile(r"\{([^}:]+)(?::([a-z]+))?\}")

def walk(rs, pre=""):
    for r in rs:
        if hasattr(r, "original_router"): yield from walk(r.original_router.routes, pre + (getattr(getattr(r, "include_context", None), "prefix", "") or "")); continue
        for m in sorted((getattr(r, "methods", None) or set()) - {"HEAD", "OPTIONS"}): yield m, pre + r.path, f"{r.endpoint.__module__}.{r.endpoint.__name__}"

def hidden(routes) -> list[str]:
    """Every address no request can reach, with the one that takes its place. In the order the server asks them."""
    before, deep, out = defaultdict(list), defaultdict(list), []
    for m, path, fn in routes:
        sample = HOLE.sub(lambda h: VALUE.get(h[2], "zq9"), path); n = sample.count("/")
        for rx, p, f in before[m, n] + deep[m]:
            if rx.fullmatch(sample): out.append(f"{m} {path} ({fn}) stands behind {p} ({f})"); break
        rx = re.compile("".join(ANY.get(x[1:-1].partition(":")[2], "[^/]+") if x.startswith("{") else re.escape(x) for x in re.split(r"(\{[^}]+\})", path)))
        (deep[m] if ":path}" in path else before[m, n]).append((rx, path, fn))
    return out

def test_every_address_is_reached():
    from app.main import app
    all_ = list(walk(app.routes)); assert len(all_) > 5000, len(all_)      # it really saw the app
    assert hidden(all_) == []

def test_the_search_finds_both_kinds():
    a = [("GET", "/x/{id}", "a"), ("GET", "/x/list", "b"), ("GET", "/x/{other}", "c"), ("PUT", "/x/list", "d"), ("GET", "/x/{id}/y", "e"), ("GET", "/f/{p:path}", "f"), ("GET", "/f/a/b/c", "g"), ("GET", "/n/{i:int}", "h"), ("GET", "/n/{s}", "i")]
    assert [x.split(" (")[0] for x in hidden(a)] == ["GET /x/list", "GET /x/{other}", "GET /f/a/b/c"]
