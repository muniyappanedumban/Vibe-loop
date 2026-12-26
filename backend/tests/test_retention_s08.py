"""India-only admin spec §08: professional-data retention windows in the one retention policy, with module status."""
from app.db import SessionLocal
from app.routes_retention import days


def test_s08_retention_keys(client, admin, riya):
    p = client.get("/admin/retention/policy", headers=admin).json()
    assert (p["leadFormsDays"], p["tempGroupsDays"], p["cvAfterJobCloseDays"], p["meetingRecordsDays"]) == (90, 0, 180, 365)
    assert set(p["modules"]) == {"leadFormsDays", "tempGroupsDays", "cvAfterJobCloseDays", "meetingRecordsDays", "workshopFilesDays"}
    assert all(isinstance(m["live"], bool) and m["module"] for m in p["modules"].values())
    assert client.put("/admin/retention/policy", headers=admin, json={"cvAfterJobCloseDays": 10}).status_code == 400  # < 30
    assert client.put("/admin/retention/policy", headers=admin, json={"cvAfterJobCloseDays": 200}).json()["cvAfterJobCloseDays"] == 200
    with SessionLocal() as db: assert days(db, "cvAfterJobCloseDays") == 200 and days(db, "meetingRecordsDays") == 365
    assert client.get("/admin/retention/policy", headers=riya).status_code == 403
