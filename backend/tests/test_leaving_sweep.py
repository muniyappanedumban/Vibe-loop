"""tests/leaving_sweep.py in fixed slices (each far under the 120 s of a case) and one case that the slices together are every GET. A route that answers 5xx is red, not hidden.
GET only: what a POST answers is the static list's (tests/leaving_doors.py), not proved by calling it. POST answers: NOT COVERED here."""
import pytest
from tests import leaving_sweep as L

@pytest.mark.timeout(300)   # each slice also harvests every GET once; with the merged app (2 Dec) a slice takes ~110-130 s, past the global 120 s
@pytest.mark.parametrize("n", L.part(0))
def test_slice(client, n):
    from app.db import SessionLocal
    r = L.run(SessionLocal, n); case(r, n)

def case(r, n):
    here = L.MUST_SHOW & (set(r["ordinary"]) | set(r["uncovered"]))      # the named routes that fall in this slice
    assert here <= set(r["ordinary"]), (n, [f"{x} ({L.where(x)}) no longer shows the ordinary person: its test data, or take it off MUST_SHOW" for x in sorted(here - set(r["ordinary"]))])   # each still shows the ordinary person, so its hiding is really tested
    assert not r["crashed"], r["crashed"]
    for state in ("leaving", "erased"):
        for path, who in r[state].items():
            assert L.ST not in who and L.FL not in who, (state, path, L.where(path), who)      # a stranger and a mere follower: nowhere
            assert L.allowed(path), (state, path, L.where(path), who, "hide them there, or add the path to SHOWN in tests/leaving_sweep.py with a reason")
            assert L.FR not in who or L.SHOWN.get(path) in (L.FRIEND, L.PAIR), (state, path, L.where(path), who)

def test_the_slices_are_everything():
    from app import main
    assert sorted(n for k in range(L.FILES) for n in L.part(k)) == list(range(L.SLICES))      # the four files together run every slice once
    rs = L.gets(main.app.router); parts = [r.path for n in range(L.SLICES) for r in L.slice_of(rs, n)]
    assert sorted(parts) == sorted(r.path for r in rs) and len(parts) > 500 and len(L.MUST_SHOW) >= 160 and L.MUST_SHOW <= set(parts), (len(parts), len(L.MUST_SHOW), sorted(L.MUST_SHOW - set(parts))[:5])
