"""Owner row 557 and 12 Dec (#3): India only, rupees only. One check for every order; admin sees the rule."""
import inspect
import pytest
from fastapi import HTTPException
from app import money_pauses as MP, routes_money
from app.db import SessionLocal


def test_inr_only(client, admin):
    assert client.get("/admin/money/currencies", headers=admin).json() == {"indiaOnly": True, "taken": ["INR"], "country": "IN"}
    with SessionLocal() as db:
        MP.check_currency(db, "INR"); MP.check_currency(db, "inr")
        for bad in ("XXX", "", None):
            with pytest.raises(HTTPException) as e: MP.check_currency(db, bad)
            assert e.value.status_code == 400


def test_create_order_asks_the_same_check():
    assert "check_currency(db, currency)" in inspect.getsource(routes_money.create_order)
