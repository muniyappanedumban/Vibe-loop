"""EM-16-063: pushes that were never attempted are counted by reason; stats separate sent / delivered / failed / uninstalled
and never claim every device was reached."""
from app import push


def test_outcomes_counted_and_reported(client, admin, riya):
    push._outcomes.clear()
    with __import__("app.db", fromlist=["x"]).SessionLocal() as db:
        from app import models as M
        uid = db.query(M.User).filter_by(handle="@riya.makes").one().id
    push._send(uid, "message", "t", "b", {})                 # riya has no push token → never attempted
    push._send(uid, "message", "t", "b", {})
    s = client.get("/admin/push/stats", headers=admin).json()
    assert s["notAttemptedToday"].get("no_device") == 2
    assert set(s["last24h"]) >= {"sent", "delivered", "failed", "uninstalled"} and "not seen" in s["honesty"]
    assert client.get("/admin/push/stats", headers=riya).status_code == 403
