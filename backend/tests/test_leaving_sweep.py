"""tests/leaving_sweep.py in fixed slices (each far under the 120 s of a case) and one case that the slices together are every GET. A route that answers 5xx is red, not hidden.
GET only: what a POST answers is the static list's (tests/leaving_doors.py), not proved by calling it. POST answers: NOT COVERED here."""
import pytest
from tests import leaving_sweep as L

@pytest.mark.parametrize("n", range(L.SLICES))
def test_slice(client, n):
    from app.db import SessionLocal
    r = L.run(SessionLocal, n); case(r, n)

def case(r, n):
    assert len(r["ordinary"]) >= L.LEAST[n], (n, len(r["ordinary"]), r["uncovered"])
    assert not r["crashed"], r["crashed"]
    for state in ("leaving", "erased"):
        for path, who in r[state].items():
            assert L.ST not in who and (L.FL not in who or path == "/bootstrap"), (state, path, who)      # a stranger and a mere follower: nowhere (but the ids one follows oneself)
            assert L.allowed(path), (state, path, who)
            assert L.FR not in who or L.SHOWN.get(path) in (L.FRIEND, L.PAIR), (state, path, who)

def test_the_slices_are_everything():
    from app import main
    rs = L.gets(main.app.router); parts = [r.path for n in range(L.SLICES) for r in L.slice_of(rs, n)]
    assert sorted(parts) == sorted(r.path for r in rs) and len(parts) > 500 and len(L.LEAST) == L.SLICES and sum(L.LEAST) >= 160, (len(parts), sum(L.LEAST))
