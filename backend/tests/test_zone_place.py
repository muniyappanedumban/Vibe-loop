"""City zones, "check one place": a point is read in every usual way of writing it, and a long line of spaces costs no time."""
import time
from app import city_zone as Z
from app.db import SessionLocal


def test_a_point_is_read_and_a_long_text_is_quick(client):
    with SessionLocal() as db:
        for t in ("11.66, 78.14", "11.66,78.14", " 11.66 78.14 ", "11.66 ,  78.14", "11.66   78.14"):
            p = Z.place_of(db, t); assert p and (p["lat"], p["lng"]) == (11.66, 78.14), t
        for t in ("11.66", "11.6678.14", "11.66,,78.14", "0.5, 10.5"): assert Z.place_of(db, t) is None, t
        begin = time.perf_counter(); assert Z.place_of(db, "11" + " " * 20_000 + "x") is None; assert time.perf_counter() - begin < 0.5
