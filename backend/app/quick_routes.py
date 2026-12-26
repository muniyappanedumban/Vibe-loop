"""The app has about 5,800 addresses, and nearly all of them ask the same questions first: who are you, the database, may this person do it. The web
framework worked these questions out anew for every address, once when the files are read and once more when the server makes its table of addresses:
33 s of processor time for each start, each deploy and each test process, and 30,000 copies of the same few checks in memory (26 Dec). Here a question
is worked out once and kept. Which checks an address has, their order and what they read from a request are the framework's own answer, only not asked
for again (tests/test_quick_routes.py compares them). Made for one version of the framework: with another one nothing is changed."""
import dataclasses
import fastapi
from fastapi import routing as _routing
from fastapi.dependencies import utils as _utils

MADE_FOR = "0.165."
_plain = _utils.get_dependant
_kept: dict = {}      # question -> (every name it reads, {names that are parts of the address: the framework's answer})


class _Same:
    """The very same function. Some checks are objects that cannot be compared or hashed."""
    __slots__ = ("call",)
    def __init__(self, call): self.call = call
    def __hash__(self): return id(self.call)
    def __eq__(self, other): return isinstance(other, _Same) and self.call is other.call


def _names(d) -> set:
    out = set(_utils._get_signature(d.call).parameters)
    for x in d.dependencies: out |= _names(x)
    return out


def _whole(d) -> bool:
    """False when a type was not known yet as the file was read (a class further down): then the framework is asked again later."""
    fields = (*d.path_params, *d.query_params, *d.header_params, *d.cookie_params, *d.body_params)
    return all(getattr(getattr(f, "_type_adapter", None), "pydantic_complete", False) for f in fields) and all(_whole(x) for x in d.dependencies)


def _again(d, path: str):
    """The kept answer for another address: a record of its own, so that nobody's change reaches a second address; the fields inside are only read."""
    new = type(d)()
    for f in _PARTS: setattr(new, f, getattr(d, f))
    for f in _LISTS: setattr(new, f, list(getattr(d, f)))
    new.path = path; new.dependencies = [_again(x, path) for x in d.dependencies]
    return new


def get_dependant(*, path, call, name=None, own_oauth_scopes=None, parent_oauth_scopes=None, use_cache=True, scope=None, concurrency=None):
    tup = lambda x: None if x is None else tuple(x)      # noqa: E731
    key = (_Same(call), name, tup(own_oauth_scopes), tup(parent_oauth_scopes), use_cache, scope, concurrency); parts = _utils.get_path_param_names(path)
    kept = _kept.get(key)
    if kept is not None and (d := kept[1].get(frozenset(parts & kept[0]))) is not None: return _again(d, path)
    d = _plain(path=path, call=call, name=name, own_oauth_scopes=own_oauth_scopes, parent_oauth_scopes=parent_oauth_scopes, use_cache=use_cache, scope=scope, concurrency=concurrency)
    if _whole(d):
        if kept is None: kept = _kept[key] = (_names(d), {})
        kept[1][frozenset(parts & kept[0])] = _again(d, path)
    return d


def install() -> bool:
    """Before the first router is made. False: another version of the framework, nothing changed."""
    global _PARTS, _LISTS
    if not fastapi.__version__.startswith(MADE_FOR): return False
    fields = [f.name for f in dataclasses.fields(_utils.Dependant)]; _LISTS = [f for f in fields if f.endswith("_params")]; _PARTS = [f for f in fields if f not in _LISTS and f not in ("dependencies", "path")]
    _utils.get_dependant = _routing.get_dependant = get_dependant
    return True
