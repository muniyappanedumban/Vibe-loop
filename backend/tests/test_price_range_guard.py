"""A fee type the owner has not given a range for is refused / switched off, never a KeyError (500)."""
from types import SimpleNamespace as N
import pytest
from fastapi import HTTPException
from app import price_book as PB


def test_fee_type_without_range_fails_closed(monkeypatch):
    monkeypatch.setitem(PB.META, "newsec", {**PB._SVC, "feeType": "no_range_yet"})   # an approved section with no range
    with pytest.raises(HTTPException) as e: PB.check_live("newsec", "newsec.x", 500, True)
    assert e.value.status_code == 409
    i = N(section="newsec", code="newsec.x", price=500, active=True, updated_at=0)
    class DB:
        def scalars(self, *a): return [i]
        def add(self, x): pass
        def flush(self): pass
    monkeypatch.setattr(PB, "_snap", lambda items: {})
    assert PB._reconcile(DB(), 1) == 2 and i.active is False and i.price == 500
