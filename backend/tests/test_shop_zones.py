"""A store's own Quick area: km, PIN codes, hours, and the admin's widest area."""
import datetime as dt
import pytest
from fastapi import HTTPException
from app import models_shop as S, shop_base as B, shop_zones as Z
from app.db import SessionLocal

def test_the_area(monkeypatch):
    s = S.ShopStore(id="t_z", name="T", kind="food", state_code="TN", district="TN:dharmapuri", lat=12.0, lng=78.0, quick_km=3, settings={"quickPins": ["636701"]}); near, off = {"lat": 12.01, "lng": 78.0, "pin": "1"}, {"lat": 12.1, "lng": 78.0}
    with SessionLocal() as db:
        f = lambda at, ms=None: Z.why_not(db, s, at, ms)  # noqa: E731
        assert f(near) is None and "too far" in f(off) and f({**off, "pin": "636701"}) is None and f({}) == "Add your address first" and f({"pin": "636701"}) is None
        real = B.rule; monkeypatch.setattr(B, "rule", lambda db, n, store=None, place=None: 5 if n == "quickMostKm" else real(db, n, store, place)); assert "too far" in f({**off, "pin": "636701"})      # never past the admin's widest area
        s.settings = {"quickHours": ["09:00", "21:00"]}; at = lambda h: int(dt.datetime(2026, 12, 16, h, tzinfo=B.IST).timestamp() * 1000)  # noqa: E731
        assert f(near, at(10)) is None and f(near, at(22)) == "Quick is open from 09:00 to 21:00"; s.settings = {"quickHours": ["20:00", "02:00"]}; assert f(near, at(23)) is None and f(near, at(1)) is None and f(near, at(12))
def test_what_a_store_may_save():
    Z.check({"quickPins": ["636701"], "quickHours": ["09:00", "21:00"]}); Z.check({"quickHours": []})
    for bad in ({"quickPins": ["12"]}, {"quickPins": "636701"}, {"quickPins": ["636701"] * 51}, {"quickHours": ["9", "x"]}, {"quickHours": ["09:00", "09:00"]}):
        with pytest.raises(HTTPException): Z.check(bad)
