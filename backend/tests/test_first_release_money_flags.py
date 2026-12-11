"""Under NO_PAYMENTS the payout and paid-Loop switches read as off, whatever the stored settings say."""
from app import first_release as F


def test_payouts_and_paid_loops_are_forced_off_when_payments_are_closed(monkeypatch):
    monkeypatch.setenv("NO_PAYMENTS", "1")
    cfg = F.overlay({"features": {"payouts": True, "paidLoops": True, "money": True}})
    assert cfg["features"]["payouts"] is False and cfg["features"]["paidLoops"] is False and cfg["features"]["money"] is False


def test_payouts_and_paid_loops_keep_their_setting_when_payments_are_open(monkeypatch):
    monkeypatch.delenv("NO_PAYMENTS", raising=False)
    cfg = F.overlay({"features": {"payouts": True, "paidLoops": True}})
    assert cfg["features"]["payouts"] is True and cfg["features"]["paidLoops"] is True
