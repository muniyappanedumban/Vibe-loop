"""Finding the route of a request without asking every router (speed, 17 Dec). FastAPI asks its routers one after the other, about 1,500 patterns
for an address near the end. A route whose address starts with plain words ("/me/access/…") can only answer addresses that start with the same words, so
each request asks only the routers that could answer it, in the same order as before (the first two words, 26 Dec: "/me" alone is in 244 routers, "/admin" in 434). Whatever isn't understood (a pattern as the first part, a
mount, a host) is always asked. What a route decides, its checks and its answers are unchanged: FastAPI's own code does that."""
import copy
from .route_path import route_path


def _place(path) -> tuple | None:
    """The two plain first parts of a route's address: ("me", "access"); "" = it has no second part, None = any second part. None instead of the two: it could answer anything."""
    if not isinstance(path, str) or not path.startswith("/"): return None
    one, two, *_ = path[1:].split("/", 2) + [""]
    return None if not one or "{" in one else (one, None if "{" in two else two)


def addresses(route, before: str = ""):
    """Every address a route or an included router answers, read from the lists as they were written: nothing is built for it. None: could answer anything (a mount, a host)."""
    from starlette.routing import Route
    inner = getattr(route, "original_router", None)
    if inner is not None:
        for r in inner.routes: yield from addresses(r, before + route.include_context.prefix)
    else: yield before + route.path_format if isinstance(route, Route) else None


def _words(route) -> set | None:
    """Every place (see _place) a route or an included router can answer; None = ask it always."""
    out = {_place(a) for a in addresses(route)}
    return None if None in out else out


def place(path: str, known) -> tuple:
    """The place of a visitor's address, among the known ones. An address nobody has gets a shared answer, whatever is asked: a stranger can't make the lists longer."""
    parts = path.split("/", 3); one, two = (parts + ["", ""])[1:3] if not parts[0] else ("", "")
    return (one, two) if (one, two) in known else (one, None) if (one, None) in known or (one, "") in known else ("", "")


def few(words, at) -> list:
    """The routers that could answer there, in the same order as before."""
    return [r for r, w in words if w is None or at in w or (at[0], None) in w]


def warm(app) -> None:
    """Makes the index and every address before the server takes its first visitor. Left to the first request it took 7 to 18 seconds, and the whole process answered nobody meanwhile."""
    if (go := getattr(app.router, "warm", None)) is not None: go()
    def build(routes):
        for r in routes:
            if callable(inner := getattr(r, "effective_candidates", None)): build(inner())      # FastAPI makes the addresses of an included router when it is first asked
    build(app.router.routes)


def install(router) -> None:
    """Puts the index in front of this app's router. A route added later is seen: the index is made again when the list changes."""
    cls = type(router); state = {"key": None, "words": [], "known": set(), "small": {}, "same": {}}

    def small(me, path):
        routes = me.routes; key = (len(routes), getattr(me, "_routes_version", 0))
        if state["key"] != key:
            words = [(r, _words(r)) for r in routes]; known = set().union(*(w for _, w in words if w))
            state.update(words=words, known=known | {(one, "") for one, _ in known}, small={}, same={}, key=key)
        at = place(path, state["known"])
        if (one := state["small"].get(at)) is None:
            asked = few(state["words"], at); ids = tuple(map(id, asked))
            if (one := state["same"].get(ids)) is None: one = copy.copy(me); one.routes = asked; state["same"][ids] = one      # many places are answered by the same routers
            state["small"][at] = one
        return one

    class Indexed(cls):
        async def app(self, scope, receive, send):
            if scope["type"] != "http": return await cls.app(self, scope, receive, send)
            scope.setdefault("router", self)      # names and links are still looked up in the whole list
            await cls.app(small(self, route_path(scope)), scope, receive, send)
    router.warm = lambda: small(router, "/")
    router.__class__ = Indexed; router.middleware_stack = router.app if getattr(router, "middleware_stack", None) is not None else None
