"""A database connection is held from a session's first query until its commit, rollback or close. Nothing slow may happen in between: it uses up
the pool, and the database ends a transaction that idles for a minute.
held()      the sessions of this request (or of this background thread) that hold one now
slow(what)  asked where something slow begins (an outside server, FFmpeg, mail): a held one is written to the log once per place, and kept in HELD for the tests
FreeDb      a big answer (a film, a download) is sent without a connection: FastAPI closes a request's session only after the last byte"""
import logging, sys, threading, weakref
from contextvars import ContextVar
from sqlalchemy import event
from .db import SessionLocal, give_place, place

log = logging.getLogger("vibeloop.db")
HELD: dict[str, str] = {}      # where: what
BIG = 65_536
_request: ContextVar[weakref.WeakSet | None] = ContextVar("vl_db_sessions", default=None)
_thread = threading.local()

def _mine() -> weakref.WeakSet:
    if (s := _request.get()) is not None: return s      # one set for all threads that work on this request
    if not hasattr(_thread, "open"): _thread.open = weakref.WeakSet()
    return _thread.open

@event.listens_for(SessionLocal, "after_begin")
def _began(session, transaction, connection): _mine().add(session)

def held() -> list: return [s for s in list(_mine()) if s.in_transaction()]

def slow(what: str) -> None:
    if not held(): return give_place()      # it waits without a connection: somebody else may have the turn
    f = sys._getframe(1)
    while f and ((n := f.f_globals.get("__name__", "")).startswith("app.providers.") or n in ("app.resilience", "app.connect", "app.render")): f = f.f_back
    where = f"{f.f_globals.get('__name__')}:{f.f_code.co_name}" if f else "?"
    if where not in HELD and len(HELD) < 500: HELD[where] = what; log.warning("database connection held during %s in %s", what, where)


class FreeDb:
    def __init__(self, app): self.app = app
    async def __call__(self, scope, receive, send):
        if scope["type"] != "http": return await self.app(scope, receive, send)
        mark = _request.set(weakref.WeakSet()); turn = place.set({"reads": scope.get("method") in ("GET", "HEAD")})
        async def out(message):
            if message["type"] == "http.response.start":
                n = next((v for k, v in message.get("headers") or [] if k.lower() == b"content-length"), b"")
                if (not n.isdigit() or int(n) > BIG) and (open_ := held()):
                    from starlette.concurrency import run_in_threadpool
                    for s in open_: await run_in_threadpool(s.close)
                if not n.isdigit() or int(n) > BIG: give_place()      # a slow download keeps no turn
            await send(message)
        try: await self.app(scope, receive, out)
        finally: _request.reset(mark); place.reset(turn)
