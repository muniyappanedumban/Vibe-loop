"""EM-06-025 live chat support: OFF by default, only in support hours, only while the ticket is open."""
from tests.test_support_desk import T


def test_live_only_when_on_open_and_in_hours(client, admin, riya, monkeypatch):
    from app import help_center as H
    status = {"s": "available"}; monkeypatch.setattr(H, "availability", lambda db, d=None, *a, **k: {"status": status["s"]})
    tid = client.post("/support/tickets", headers=riya, json=T).json()["id"]
    mine = lambda: client.get(f"/support/tickets/{tid}", headers=riya).json()["live"]  # noqa: E731
    assert mine() is False
    assert client.put("/admin/config/base", headers=admin, json={"features": {"liveSupport": True}}).status_code == 200
    assert mine() is True and client.get(f"/admin/support/tickets/{tid}/view", headers=admin).json()["live"] is True
    status["s"] = "closed"; assert mine() is False
    status["s"] = "available"; client.post(f"/admin/support/tickets/{tid}/set", headers=admin, json={"status": "actioned"}); assert mine() is False
