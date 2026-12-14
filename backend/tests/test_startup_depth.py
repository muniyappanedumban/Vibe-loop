"""Startup must not sit near Python's recursion limit: FastAPI nests one lifespan per include_router (400+ routers reached ~870 frames
and a RecursionError at startup) unless main.py keeps the root lifespan for routers that have none."""
from fastapi import APIRouter
from app.main import app


def _depth(lc, n=0):
    import inspect
    if getattr(lc, "__name__", "") != "merged_lifespan": return n
    v = inspect.getclosurevars(lc).nonlocals
    return max([_depth(x, n + 1) for x in v.values() if callable(x)] or [n + 1])


def test_lifespan_is_not_nested_per_router():
    assert len([r for r in app.router.routes if hasattr(r, "original_router")]) > 300
    assert _depth(app.router.lifespan_context) < 10


def test_a_router_with_a_startup_handler_still_merges():
    from app import main
    before = app.router.lifespan_context
    r = APIRouter(); r.add_event_handler("startup", lambda: None)
    try:
        assert main._no_lifespan(r) is False
        nested = APIRouter(); nested.include_router(APIRouter()); assert main._no_lifespan(nested) is True
    finally:
        app.router.lifespan_context = before
