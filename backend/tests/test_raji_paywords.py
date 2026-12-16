"""RAJI names no price, plan or pay page whose kind of payment is off; receipts and refunds always (raji_paywords.py)."""
import pytest
from app import raji_paywords as P

def _with(monkeypatch, *on): monkeypatch.setattr(P, "shown", lambda db, u, k: k in on)

@pytest.mark.parametrize("bad", ["You can upgrade to a paid plan.", "It costs ₹199 a month.", "The joining fee is ₹50, once.", "Open Plans to see which one has it.", "Add money to your ad wallet.", "LoopVib Premium has it."])
def test_nothing_to_buy_is_named_while_it_is_off(monkeypatch, bad):
    _with(monkeypatch); assert P.tidy(None, None, bad) == P.CLOSED and P.tidy(None, None, "Open Settings and tap Chats. " + bad) == "Open Settings and tap Chats."
    _with(monkeypatch, "subscription", "join_fee", "ad_topup"); assert P.tidy(None, None, bad) == bad

@pytest.mark.parametrize("fine", ["Your refund of ₹199 is on its way.", "Your receipt is in My receipts.", "You already paid ₹500 for this plan; it runs until 01-02-2027.", "You can cancel your plan at any time.", "Plan my day by energy.", "Open Festival planner and choose your state."])
def test_what_is_always_allowed_stays(monkeypatch, fine): _with(monkeypatch); assert P.tidy(None, None, fine) == fine

def test_buttons_and_sources_too(monkeypatch):
    a = {"say": "Yes. See a paid plan.", "open": "Subscription", "sources": [{"title": "Help", "says": "A plan costs ₹99."}], "actions": [{"route": "RjiPlans"}, {"route": "MyData"}]}
    _with(monkeypatch); r = P.answer(None, None, a); assert "plan" not in str(r["say"]) and r["open"] is None and r["sources"][0]["says"] == P.CLOSED and [x["route"] for x in r["actions"]] == ["MyData"]
    _with(monkeypatch, "subscription", "rji"); assert P.answer(None, None, a) == a
