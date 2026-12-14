"""R192 self-service: GET /rji/support/account shows only the signed-in person's OWN account, plan, orders and
tickets, and names the sources it read. OFF unless features.rji + features.rjiSupport are on. No other user's data."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("rji", "rjiSupport"): monkeypatch.setitem(BASE["features"], k, True)


def _seed_for(handle_email, other_email):
    from sqlalchemy import select
    with SessionLocal() as db:
        me = db.scalar(select(M.User).where(M.User.email == handle_email))
        other = db.scalar(select(M.User).where(M.User.email == other_email))
        db.add(M.Order(user_id=me.id, kind="rji", ref_id="plus:month", amount=19900, currency="INR", provider="test", status="paid", note="RAJI Plus"))
        db.add(M.Ticket(code="SUP-ME01", reporter_id=me.id, category="payment", details="my payment question", status="open"))
        # another person's rows — must never appear for me
        db.add(M.Order(user_id=other.id, kind="rji", ref_id="pro:month", amount=49900, currency="INR", provider="test", status="paid", note="SOMEONE ELSE"))
        db.add(M.Ticket(code="SUP-OT01", reporter_id=other.id, category="payment", details="other person", status="open"))
        db.commit()
        return me.id


def test_account_off_without_switch(client, riya):
    assert client.get("/rji/support/account", headers=riya).status_code == 404


def test_account_shows_only_my_own(client, riya, admin, on):
    _seed_for("riya@vibeloop.app", "admin@vibeloop.app")
    r = client.get("/rji/support/account", headers=riya); assert r.status_code == 200, r.text
    d = r.json()
    assert d["account"]["handle"] and d["account"]["status"] in ("active", "suspended")
    assert d["plan"]["tier"] in ("free", "plus", "pro", "business")
    codes = [t["code"] for t in d["tickets"]]; notes = [o["note"] for o in d["orders"]]
    assert "SUP-ME01" in codes and "SUP-OT01" not in codes          # never another person's ticket
    assert "SOMEONE ELSE" not in notes                               # never another person's order
    assert "RAJI Plus" in notes
    assert "your account" in d["sources"] and "your orders" in d["sources"] and "your support tickets" in d["sources"]
    assert d["openTickets"] >= 1


def test_amount_text_is_formatted_not_raw(client, riya, admin, on):
    _seed_for("riya@vibeloop.app", "admin@vibeloop.app")
    d = client.get("/rji/support/account", headers=riya).json()
    assert all("amountText" in o and isinstance(o["amountText"], str) for o in d["orders"])
