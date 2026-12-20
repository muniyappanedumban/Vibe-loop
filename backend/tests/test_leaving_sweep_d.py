"""Part 4 of 4 of the leaving sweep (tests/test_leaving_sweep.py holds the rules and the check that the slices are every GET)."""
import pytest
from tests import leaving_sweep as L
from tests.test_leaving_sweep import case

@pytest.mark.timeout(300)
@pytest.mark.parametrize("n", L.part(3))
def test_slice(client, n):
    from app.db import SessionLocal
    case(L.run(SessionLocal, n), n)
