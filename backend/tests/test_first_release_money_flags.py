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


def test_the_switch_page_shows_what_is_saved_while_the_lock_holds(client, admin, monkeypatch):
    """Owner, 27 Dec: before the payment lock goes, every money switch must be seen and turned off. The page used to show OFF for one that was saved as ON."""
    page = lambda: {i["id"]: i for i in client.get("/admin/features/center", headers=admin).json()["items"]}  # noqa: E731
    monkeypatch.setenv("NO_PAYMENTS", "1"); was = page()
    for k in ("earn", "payouts", "paidLoops"): assert was[k]["switchOn"] is True and was[k]["locked"] is True, k
    for k in ("earn", "payouts", "paidLoops"):
        r = client.put(f"/admin/features/center/{k}/switch", headers=admin, json={"on": False, "reason": "off before the lock goes"}); assert r.status_code == 200, r.text
        x = page()[k]; assert x["switchOn"] is False and x["locked"] is True, k
    assert client.get("/app-config").json()["features"]["earn"] is False
    monkeypatch.setenv("NO_PAYMENTS", "0"); now = page()      # the lock is gone: still off, and no note any more
    for k in ("earn", "payouts", "paidLoops"): assert now[k]["switchOn"] is False and "locked" not in now[k], k
