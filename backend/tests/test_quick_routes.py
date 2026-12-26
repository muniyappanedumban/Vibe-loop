"""A start of the server cost 33 s of processor time: the same few checks were worked out anew for each of 5,800 addresses, twice. They are worked out once now
(app/quick_routes.py). Nothing about them may change: every address still asks the same checks, in the same order, and reads the same things from a request."""
import fastapi
from fastapi import routing
from fastapi.dependencies import utils
from app import quick_routes as Q, route_index as RI
from app.main import app


def _what(d) -> tuple:
    """A check with everything in it, as plain values."""
    read = lambda f: (type(f.field_info).__name__, f.name, f.alias, str(f.field_info.annotation), repr(f.field_info.default), repr(f.field_info.metadata), f.field_info.is_required())      # noqa: E731
    lists = tuple(tuple(read(f) for f in getattr(d, n)) for n in Q._LISTS)
    return (tuple(id(v) if callable(v) else str(v) for v in (getattr(d, n) for n in Q._PARTS)), d.path, lists, tuple(_what(x) for x in d.dependencies))


def _all(routes):
    for r in routes:
        inner = getattr(r, "effective_candidates", None)
        if callable(inner): yield from _all(inner())
        elif getattr(r, "dependant", None) is not None: yield r


def test_the_framework_is_the_one_this_was_made_for():
    assert fastapi.__version__.startswith(Q.MADE_FOR), "another version: read its get_dependant again, then change MADE_FOR (until then the app starts slowly, and rightly)"
    assert utils.get_dependant is Q.get_dependant and routing.get_dependant is Q.get_dependant


def test_every_address_asks_the_same_checks_as_before(monkeypatch):
    every = list(_all(app.router.routes)); assert len(every) > 5000
    seen, some = set(), []      # each check once, and every tenth address whole
    for i, r in enumerate(every):
        calls = {id(x.call) for x in r.dependant.dependencies}
        if i % 10 == 0 or not calls <= seen: some.append(r); seen |= calls
    monkeypatch.setattr(utils, "get_dependant", Q._plain); monkeypatch.setattr(routing, "get_dependant", Q._plain)
    for r in some:
        plain, body, embed = routing._build_dependant_with_parameterless_dependencies(path=r.path_format, call=r.endpoint, dependencies=r.dependencies)
        assert _what(r.dependant) == _what(plain), r.path_format
        assert [f.name for f in utils._get_flat_body_params(r.dependant)] == [f.name for f in body] and r._embed_body_fields == embed, r.path_format


def test_a_part_of_the_address_is_read_from_the_address():
    from fastapi import Depends
    def who(uid: str, q: int = 1): return uid
    def door(uid: str, x: str = Depends(who)): return x
    a = Q.get_dependant(path="/a/{uid}", call=door); b = Q.get_dependant(path="/b", call=door); c = Q.get_dependant(path="/c/{uid}/{other}", call=door)
    assert [f.name for f in a.dependencies[0].path_params] == ["uid"] and not b.dependencies[0].path_params and [f.name for f in b.dependencies[0].query_params] == ["uid", "q"]
    assert c.path == c.dependencies[0].path == "/c/{uid}/{other}" and a.path == "/a/{uid}" and [f.name for f in c.path_params] == ["uid"]
    c.dependencies.clear(); c.query_params.append("x"); d = Q.get_dependant(path="/a/{uid}", call=door); assert len(d.dependencies) == 1 and not d.query_params, "a change at one address stays there"


def test_every_address_is_known_without_building_it():
    plain = {a for r in app.router.routes for a in RI.addresses(r)}; built = {r.path_format for r in _all(app.router.routes)}
    assert built <= {a for a in plain if a} | {None} and len(built) > 4000
