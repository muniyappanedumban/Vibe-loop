"""Finding the route of a request without asking every router (speed, 17 Dec). FastAPI asks its routers one after the other, about 1,500 patterns
for an address near the end. A route whose address starts with plain words ("/feed/…") can only answer addresses that start with the same words, so
each request asks only the routers that could answer it, in the same order as before. Whatever isn't understood (a pattern as the first part, a
mount, a host) is always asked. What a route decides, its checks and its answers are unchanged: FastAPI's own code does that."""
import copy
from .route_path import route_path


def _first(path) -> str | None:
    """The plain first part of a route's address; None = could answer anything."""
    if not isinstance(path, str) or not path.startswith("/"): return None
    s = path[1:].split("/", 1)[0]
    return None if not s or "{" in s else s


def addresses(route, before: str = ""):
    """Every address a route or an included router answers, read from the lists as they were written: nothing is built for it. None: could answer anything (a mount, a host)."""
    from starlette.routing import Route
    inner = getattr(route, "original_router", None)
    if inner is not None:
        for r in inner.routes: yield from addresses(r, before + route.include_context.prefix)
    else: yield before + route.path if isinstance(route, Route) else None


def _words(route) -> set | None:
    """Every first part a route or an included router can answer; None = ask it always."""
    out = {_first(a) for a in addresses(route)}
    return None if None in out else out


def warm(app) -> None:
    """Makes the index and every address before the server takes its first visitor. Left to the first request it took 7 to 18 seconds, and the whole process answered nobody meanwhile."""
    if (go := getattr(app.router, "warm", None)) is not None: go()
    def build(routes):
        for r in routes:
            if callable(inner := getattr(r, "effective_candidates", None)): build(inner())      # FastAPI makes the addresses of an included router when it is first asked
    build(app.router.routes)


def install(router) -> None:
    """Puts the index in front of this app's router. A route added later is seen: the index is made again when the list changes."""
    cls = type(router); state = {"key": None, "words": [], "small": {}}

    def small(me, seg):
        routes = me.routes; key = (len(routes), getattr(me, "_routes_version", 0))
        if state["key"] != key: state.update(words=[(r, _words(r)) for r in routes], small={}, key=key)
        known = state["small"].get(seg)
        if known is None:
            if not any(w and seg in w for _, w in state["words"]): seg = ""      # nobody's word: one shared list, whatever is asked
            if (known := state["small"].get(seg)) is None:
                known = copy.copy(me); known.routes = [r for r, w in state["words"] if w is None or seg in w]; state["small"][seg] = known
        return known

    class Indexed(cls):
        async def app(self, scope, receive, send):
            if scope["type"] != "http": return await cls.app(self, scope, receive, send)
            scope.setdefault("router", self)      # names and links are still looked up in the whole list
            parts = route_path(scope).split("/", 2)
            await cls.app(small(self, parts[1] if len(parts) > 1 and not parts[0] else ""), scope, receive, send)
    router.warm = lambda: small(router, "")
    router.__class__ = Indexed; router.middleware_stack = router.app if getattr(router, "middleware_stack", None) is not None else None
