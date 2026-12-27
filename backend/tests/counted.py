"""The database questions a test causes itself, on its own connection or through the test client. A background thread that an earlier test left running
has questions of its own; those are not heard, so a count never goes wrong by luck. How: a request inherits the context of whoever sends it, an old thread doesn't."""
from contextvars import ContextVar
from sqlalchemy import event

_marks: ContextVar[frozenset] = ContextVar("counted_marks", default=frozenset())
_on: dict = {}

def count_on(engine, fn) -> None:
    """fn(conn, cursor, statement, params, context, many) for every question caused from here on, until count_off(engine, fn)."""
    mark = object()
    def only_mine(*a):
        if mark in _marks.get(): fn(*a)
    event.listen(engine, "before_cursor_execute", only_mine); _on[id(fn)] = (only_mine, mark); _marks.set(_marks.get() | {mark})

def count_off(engine, fn) -> None:
    g, mark = _on.pop(id(fn)); event.remove(engine, "before_cursor_execute", g); _marks.set(_marks.get() - {mark})
