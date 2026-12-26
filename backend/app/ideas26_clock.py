"""The clock of the ideas26 parts: what is over goes, late medicines and weekly questions are told, posts for other apps go out. One worker runs it (jobs.start)."""
import importlib, logging

log = logging.getLogger("vibeloop")
from .avatar_keys import CLOCK as MINE
from .engines26 import CLOCK
PARTS = ("near_now", "town_ask", "town_needs", "family_care", *CLOCK, *MINE)


def once(db) -> dict:
    out = {}
    for name in PARTS:
        try: out[name] = importlib.import_module(f".{name}", __package__).sweep(db)
        except Exception: db.rollback(); log.exception("ideas26 %s: the clock failed", name)
    return out

def loop(stop, every_sec: float = 30.0):
    from .db import SessionLocal
    while not stop.wait(every_sec):
        try:
            with SessionLocal() as db: once(db)
        except Exception: log.exception("ideas26: the clock failed")
