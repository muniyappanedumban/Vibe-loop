"""Every address that the app, the panel, the web app and the website ask for exists on the server, with that method (26 Dec 2026).
A card that asks for something the server doesn't have can only say "This could not be loaded" to a real person. Found on the first run: the website's quiet page and the pets' diet
in the panel were asked with GET while the server only had PUT.
Read here: calls whose address stands in the call ("/me/x" or `/me/x/${id}`). A part in ${...} fits any one part of an address. Not seen: an address put together somewhere else."""
import pathlib, re
import pytest
from app.main import app
from tests.test_admin_authz import all_ops

REPO = pathlib.Path(__file__).parents[2]; ANY = "\0"; METHOD = "GET|POST|PUT|PATCH|DELETE"
# (folder, helpers that take the address first, helpers that take the method first); the fewest calls expected, so a helper with a new name doesn't empty the check
CLIENTS = {
    "admin/src": (r"api|useApi", None, 1500),
    "web/src": (r"api|useApi|call", None, 250),
    "landing/src": (r"api|post", None, 4),
    "mobile/src": (r"useGet|useLoad|useRead|files\.get", r"call|apiCall|send|run|all", 1000),
}
POSTS = {"post"}      # a helper whose name is its method
# Named with a reason: a helper inside one screen puts the beginning of the address before it (Competitions: /competitions/{id}, OwnPeople: the shared order).
ENDS = {("mobile/src/screens/Competitions.tsx", "/entries"), ("mobile/src/screens/Competitions.tsx", "/entries/mine"), ("mobile/src/screens/Competitions.tsx", "/entries/…/join"),
        ("mobile/src/screens/OwnPeople.tsx", "/mine")}


def _text(s: str, i: int) -> tuple[str, int]:
    """The string or template that starts at i, each ${...} as ANY, and where it ends."""
    q, out = s[i], []; i += 1
    while i < len(s) and s[i] != q:
        if s[i] == "\\": out.append(s[i + 1]); i += 2; continue
        if q == "`" and s.startswith("${", i):
            deep = 1; i += 2
            while deep and i < len(s): deep += (s[i] == "{") - (s[i] == "}"); i += 1
            out.append(ANY); continue
        out.append(s[i]); i += 1
    return "".join(out), i + 1


def _rest(s: str, i: int) -> str:
    """The call's other arguments, up to its closing bracket."""
    deep, j = 1, i
    while deep and j < min(len(s), i + 4000): deep += (s[j] in "([{") - (s[j] in ")]}"); j += 1
    return s[i:j]


TYPES = r"\s*(?:<(?:[^<>()]|<(?:[^<>]|<[^<>]*>)*>)*>)?\(\s*"


def calls(src: str, first: str | None, second: str | None):
    """(line, methods, address, whether more is added behind it) for each call with its address in it."""
    for m in re.finditer(r"(?<![\w.$])(" + first + ")" + TYPES + r"([^;{}]{1,80}?\?\s*)?(?=['\"`]/)", src) if first else ():      # useApi(open ? '/x' : null) too
        t, e = _text(src, m.end()); r = _rest(src, e); mm = re.search(r"\bmethod:\s*([^,}]+)", r)
        yield src.count("\n", 0, m.start()) + 1, (["POST"] if m[1] in POSTS else ["GET"]) if not mm else re.findall(rf"['\"]({METHOD})['\"]", mm[1])[:1 if m[2] else None], t, bool(re.match(r"\s*\+", r))      # id ? `/x/${id}` : '/x' with id ? 'PUT' : 'POST': the first goes with the first
    for m in re.finditer(r"(?<![\w.$])(" + second + ")" + TYPES + rf"([^,()]*['\"](?:{METHOD})['\"][^,()]*),\s*(?=['\"`]/)", src) if second else ():
        t, e = _text(src, m.end()); yield src.count("\n", 0, m.start()) + 1, re.findall(rf"['\"]({METHOD})['\"]", m[2]), t, bool(re.match(r"\s*\+", src[e:e + 9]))


@pytest.fixture(scope="module")
def routes():
    out: dict[str, list] = {}
    for m, p in all_ops():
        rx = "".join(".+" if x.endswith(":path}") else "[^/]+" if x.startswith("{") else re.escape(x) for x in re.split(r"(\{[^}]*\})", p))
        out.setdefault(m, []).append((re.compile(rx + r"\Z"), re.sub(r"\{[^}]*\}", "X1", p)))
    return out


def there(routes: dict, method: str, address: str, more: bool) -> bool:
    p = address.split("?")[0]
    for x in {p, p.removesuffix(ANY), re.sub(ANY + r"\Z", "/X1", p)}:      # `/admin/users${query}`: the last part may be a question, or a whole further part
        sample = x.replace(ANY, "X1"); rx = re.compile("[^/]*".join(re.escape(y) for y in x.split(ANY)) + (".*" if more else "") + r"\Z")
        if any(r.match(sample) or rx.match(s) for r, s in routes.get(method, ())): return True
    return False


@pytest.mark.parametrize("part", CLIENTS)
def test_every_address_a_client_asks_for_is_on_the_server(routes, part):
    first, second, fewest = CLIENTS[part]; n, missing = 0, []
    for f in sorted((REPO / part).rglob("*.ts*")):
        if ".test." in f.name: continue
        for line, methods, address, more in calls(f.read_text(errors="ignore"), first, second):
            n += 1
            for m in methods:
                if there(routes, m, address, more): continue
                if (str(f.relative_to(REPO)), address.replace(ANY, "…")) in ENDS: assert any(r.endswith(re.sub(ANY, "X1", address)) for _, r in routes[m]), address; continue
                has = [k for k in METHOD.split("|") if there(routes, k, address, more)]
                missing.append(f"{f.relative_to(REPO)}:{line} {m} {address.replace(ANY, '…')}: " + (f"the server only has {', '.join(has)}" if has else "not on the server"))
    assert n >= fewest, f"only {n} calls found in {part}: did a helper get a new name?"
    assert not missing, missing


def test_the_check_sees_what_it_should(routes):
    src = """const a = useApi<{ x: Record<string, { y: number }> }>('/admin/me/permissions'); api(`/admin/config/${encodeURIComponent(k)}` + was(l), { method: 'PUT', body: { a: 1 } }); call('DELETE', `/posts/${id}`); useGet('/no-such-page'); useApi<X>(may('a.b') ? `/no/${id}/lines` : null);"""
    got = [(m, a.replace(ANY, "…"), more, there(routes, m[0], a, more)) for _, m, a, more in calls(src, "api|useApi|useGet", "call")]
    assert got == [(["GET"], "/admin/me/permissions", False, True), (["PUT"], "/admin/config/…", True, True), (["GET"], "/no-such-page", False, False), (["GET"], "/no/…/lines", False, False), (["DELETE"], "/posts/…", False, True)]
