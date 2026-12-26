import asyncio, weakref
from contextvars import ContextVar
from sqlalchemy import create_engine, event
from sqlalchemy.exc import TimeoutError as PoolTimeout
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from .config import (DATABASE_URL, DATABASE_READ_URL, PGBOUNCER, POOL_SIZE, MAX_OVERFLOW, POOL_RECYCLE, POOL_TIMEOUT, STATEMENT_TIMEOUT_MS)
from .kv_once import Db, watch
from .readable import dumps, guard

def make_engine(url: str):
    if url.startswith("sqlite"): return create_engine(url, hide_parameters=True, connect_args={"check_same_thread": False})
    # Pool sized from env; pre-ping drops dead connections; recycle avoids LB/PgBouncer idle cuts.
    # statement_timeout bounds any single query so one slow request can't pin a connection forever.
    args: dict = {}
    if PGBOUNCER:
        # Transaction pooling: no server-side prepared statements, and no startup "options" (PgBouncer rejects them).
        # Set the timeout on the role instead:  ALTER ROLE vibeloop SET statement_timeout = '15s';
        # The same for jit (below):  ALTER ROLE vibeloop SET jit = off;
        args["prepare_threshold"] = None
    else:
        # jit off: the visibility rules look costly to the planner, so it compiled each search for over a second to run it in 3 ms
        args["options"] = "-c jit=off" + (f" -c statement_timeout={STATEMENT_TIMEOUT_MS}" if STATEMENT_TIMEOUT_MS > 0 else "")
    # hide_parameters: an error of the database never repeats the values of its query (phone numbers, texts) in a log
    made = create_engine(url, hide_parameters=True, json_serializer=dumps, pool_pre_ping=True, pool_size=POOL_SIZE, max_overflow=MAX_OVERFLOW, pool_recycle=POOL_RECYCLE,
                         pool_timeout=POOL_TIMEOUT, connect_args=args)
    event.listen(made, "handle_error", _full); return guard(made)

FULL = ("too many clients", "remaining connection slots", "too many connections")
def _full(ctx):
    """The database itself takes no more connections (many servers at once, or an old and a new one side by side during an update): the same "busy, try again"
    (503) as a full pool. It was an error page (500) for each of them (load run, 26 Dec)."""
    if ctx.connection is None and any(x in str(ctx.original_exception) for x in FULL): raise PoolTimeout("the database takes no more connections") from ctx.original_exception

engine = make_engine(DATABASE_URL)
# Read replica: opt-in via DATABASE_READ_URL; otherwise the same engine as writes.
read_engine = make_engine(DATABASE_READ_URL) if DATABASE_READ_URL else engine
SessionLocal = sessionmaker(bind=engine, class_=Db, autoflush=False, expire_on_commit=False)
ReadSessionLocal = sessionmaker(bind=read_engine, autoflush=False, expire_on_commit=False) if read_engine is not engine else SessionLocal
class Base(DeclarativeBase): pass
# A request keeps its connection between its steps, and each step needs one of the worker's 40 threads. With more requests than connections the threads all
# waited for a connection while the requests that had one waited for a thread: an idle server that answered nobody (speed, 17 Dec). So a request first waits
# for its turn here, without using a thread; only as many go on as there are connections. Two stay free for work that opens a session of its own.
PLACES = max(2, POOL_SIZE + MAX_OVERFLOW - 2)
place: ContextVar[dict | None] = ContextVar("vl_db_place", default=None)      # set for each web request (db_held.FreeDb); None elsewhere: no turn is taken
_turns: weakref.WeakKeyDictionary = weakref.WeakKeyDictionary()      # one for each event loop
watch(engine, place)

async def take_place(mine: dict) -> None:
    loop = asyncio.get_running_loop(); turns = _turns.get(loop)
    if turns is None: turns = _turns[loop] = asyncio.Semaphore(PLACES)
    try: await asyncio.wait_for(turns.acquire(), POOL_TIMEOUT)
    except asyncio.TimeoutError: raise PoolTimeout("no turn for a database connection") from None      # the same 503 as a full pool
    mine["give"] = lambda: loop.call_soon_threadsafe(turns.release)

def give_place() -> None:
    """Give the turn back, once, from any thread: at the end, or earlier where a request no longer holds a connection."""
    if (mine := place.get()) and (give := mine.pop("give", None)): give()

async def get_db():
    from starlette.concurrency import run_in_threadpool
    if (mine := place.get()) is not None and "give" not in mine: await take_place(mine)
    db = SessionLocal()
    if mine is not None and mine.get("reads"): db.info.update(kv_once=mine.setdefault("kv", {}), facts={})      # a page that only reads asks for a settings row once (kv_once.py)
    try: yield db
    finally:
        try:
            if db.in_transaction(): await run_in_threadpool(db.close)
            else: db.close()      # nothing is open: no trip to the database
        finally: give_place()
def get_read_db():
    """Session on the read replica (or the primary when none is configured). Read-only use only: results may lag the
    primary by replication delay, so don't use it right after a write by the same user or for auth/money decisions."""
    db = ReadSessionLocal()
    try: yield db
    finally:
        db.rollback(); db.close()
def dispose_engines():
    engine.dispose()
    if read_engine is not engine: read_engine.dispose()


def among(col, ids):
    """col IN (ids) with the ids as ONE value. An IN list makes one value of every id: for a page of 600 posts most of the request's time went into writing
    those lists out (speed, 17 Dec). The database reads both the same way and uses the same index."""
    ids = list(ids)
    if engine.dialect.name != "postgresql": return col.in_(ids)
    from sqlalchemy import String, any_, literal
    from sqlalchemy.dialects.postgresql import ARRAY
    return col == any_(literal(ids, ARRAY(String)))
