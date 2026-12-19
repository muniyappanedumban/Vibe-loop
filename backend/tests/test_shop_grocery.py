"""Grocery quick-commerce (owner 19 Dec): delivery slots and "if something is missing", both OFF."""
from datetime import datetime, timedelta
import pytest
from fastapi import HTTPException
from app import shop_orders as OR, shop_base as B, shop_times as T


def test_slot_rules_exist_with_safe_bounds():
    assert T.TIMES["slotMin"][1:3] == (15, 240) and T.TIMES["slotFirst"][3] == "clock" and T.TIMES["slotLast"][3] == "clock"


def test_slot_ok(monkeypatch):
    vals = {"slotMin": 60, "slotFirst": 8 * 60, "slotLast": 21 * 60, "slotDays": 2}
    monkeypatch.setattr(B, "rule", lambda db, k, s=None, place=None: vals[k])
    class St: pass
    monkeypatch.setattr(OR.S, "ShopStore", St)
    d = (datetime.now(B.IST) + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
    ms = lambda t: int(t.timestamp() * 1000)
    OR.slot_ok(None, St(), ms(d))
    for bad in (d.replace(minute=30), d.replace(hour=22), d.replace(hour=7)):
        with pytest.raises(HTTPException): OR.slot_ok(None, St(), ms(bad))
    got = OR.slots(None, St(), 1); assert got and all(x["to"] - x["from"] == 3_600_000 for x in got)
    vals["slotMin"] = None
    with pytest.raises(HTTPException): OR.slot_ok(None, St(), ms(d))
    assert OR.slots(None, St()) == []


def test_if_missing_choices(monkeypatch):
    assert OR.IF_MISSING == ("similar", "call", "remove")
    monkeypatch.setattr(B, "on", lambda db, u, part="shop", store=None: True)
    monkeypatch.setattr(B, "rule", lambda db, k, s=None, place=None: 0 if k == "missCall" else 1)
    assert [k for k in OR.IF_MISSING if OR.miss_ok(None, None, None, k)] == ["similar", "remove"]
    monkeypatch.setattr(B, "on", lambda db, u, part="shop", store=None: False)
    assert not OR.miss_ok(None, None, None, "similar")
