"""Every admin role against every page (G12, 27 Dec).
1. Each /admin address asks for a right, and each ready role that hasn't that right is refused there: all 31 roles, every right.
2. A page is in a role's menu only when the role may read what the page asks for at once. A part that needs another right asks may('...') first, so nobody sees a red line on their own page."""
import pathlib, re
import pytest
from fastapi.routing import APIRoute
from app.main import app
from app.perms import ALL, OWNER_ONLY, DEFAULT_MATRIX, EDITABLE_ROLES, expand_actions
from tests.test_admin_roles import as_role

SRC = pathlib.Path(__file__).parents[2] / "admin/src"
RIGHTS = {r: expand_actions(set(p)) for r, p in DEFAULT_MATRIX.items()}
# Any member of staff: their own things, or the answer itself leaves out what the person may not see.
ANY_STAFF_MOST = 60

def walk(rs):
    for r in rs:
        if type(r).__name__ == "_IncludedRouter": yield from walk(r.original_router.routes)
        elif isinstance(r, APIRoute): yield r

def calls(d):
    for x in d.dependencies: yield x.call; yield from calls(x)

def rights_of(r, m) -> set[str] | None:
    """The rights this door asks for; empty = any staff; None = no staff check in front of it."""
    out, seen = set(), False
    for c in calls(r.dependant):
        if getattr(c, "__qualname__", "") == "perm.<locals>.dep":
            k = dict(zip(c.__code__.co_freevars, (z.cell_contents for z in c.__closure__)))["key"]; seen = True
            if k: out.add(k if "." in k else f"{k}.{'read' if m == 'GET' else 'write'}")
        elif "owner" in getattr(c, "__name__", ""): out.add("OWNER"); seen = True
    return out if seen else None

DOORS = {(m, r.path): rights_of(r, m) for r in walk(app.routes) if r.path.startswith("/admin/") for m in r.methods}

def test_every_door_asks_for_a_right_that_exists():
    assert len(DOORS) > 1800 and not [d for d, k in DOORS.items() if k is None]
    assert {d for d, k in DOORS.items() if k - ALL - {"OWNER", OWNER_ONLY}} == set()
    assert len(any_staff := sorted(d for d, k in DOORS.items() if not k)) <= ANY_STAFF_MOST, any_staff

@pytest.mark.parametrize("role", EDITABLE_ROLES)
def test_a_role_without_the_right_is_refused(client, role):
    h = as_role(client, role); mine = RIGHTS[role]; tried = set(); bad = []
    for (m, p), need in sorted(DOORS.items()):
        lack = need - mine
        if not lack or (what := (m == "GET", frozenset(need))) in tried: continue      # one door for each right: the check in front is the same one (the test above holds every door to it)
        tried.add(what)
        r = client.request(m, re.sub(r"\{[^}]+\}", "x1", p), headers=h, **({} if m == "GET" else {"json": {}}))
        if r.status_code != 403: bad.append((m, p, sorted(lack), r.status_code))
    assert not bad, bad

# ---- 2. the pages
def table(app_tsx, name, value):
    i = app_tsx.index(f"const {name}"); return dict(re.findall(rf"^  '?([\w-]+)'?: {value}", app_tsx[i:app_tsx.index("\n};", i)], re.M))

def part(src, name):
    """The text of one component."""
    m = re.search(rf"^(?:export )?(?:default )?(?:function|const) {name}\b", src, re.M)
    if not m: return None
    line = src[m.start():src.find("\n", m.end())]
    return line if line.count("{") == line.count("}") and "{" in line else src[m.start():src.find("\n}", m.end())]

def test_a_page_in_the_menu_can_be_read():
    a = (SRC / "App.tsx").read_text(); needs, views = table(a, "PAGE_PERM", "'([^']+)'"), {p: re.findall(r"<([A-Z]\w+)", v) or [v.strip(" ,")] for p, v in table(a, "VIEWS", r"([^\n]*?),?(?: *//[^\n]*)?$").items()}
    at = {n: (f, x) for n, f, x in re.findall(r"const (\w+) = lazy\(\(\) => import\('\./([\w/]+)'\)\.then\(m => \(\{ default: m\.(\w+)", a)}
    for names, f in re.findall(r"import \{([^}]+)\} from '\./(pages/\w+)'", a):
        for n in names.split(","): n = n.split(" as ")[-1].strip(); at.setdefault(n, (f, n))
    reads = [(re.compile(re.sub(r"\{[^}]+\}", "[^/]+", p)), k) for (m, p), k in DOORS.items() if m == "GET"]; bad, seen, lost = [], 0, []
    assert len(views) > 200 and not (gone := set(needs) - set(views)), gone
    assert not {x for v in needs.values() for x in v.split("|")} - ALL
    for page, view in ((p, v) for p, vs in views.items() for v in vs):
        f, x = at.get(view, ("App", view)); src = part((SRC / f"{f}.tsx").read_text(), x)
        if not src: lost.append(page); continue
        menu = [r for r, p in RIGHTS.items() if page not in needs or p & set(needs[page].split("|"))]
        for adr in set(re.findall(r"useApi(?:<[^(]*>)?\([`'](/admin/[^'`?$]*)(?=['`?])", src)):      # asked at once, for everybody: no condition in front
            seen += 1; k = next((k for rx, k in reads if rx.fullmatch(adr)), set())
            if who := [r for r in menu if k - RIGHTS[r]]: bad.append(f"{page} (menu: {needs.get(page, 'everybody')}) asks {adr}, which needs {sorted(k)}: refused for {', '.join(who[:4])}{' …' if len(who) > 4 else ''}")
    assert not lost and seen > 150, (lost, seen)
    assert not bad, "\n" + "\n".join(bad)
