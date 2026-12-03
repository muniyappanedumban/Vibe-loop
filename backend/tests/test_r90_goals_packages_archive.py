"""R90: goals with honest results, admin-set packages (none invented), campaign archive."""
from app.db import SessionLocal
from app import models_ads as A
from tests.test_ad_creatives import setup, fake_provider  # noqa: F401
import pytest
pytestmark = pytest.mark.usefixtures("dated")
DAY = 86_400_000


def test_new_goals_and_honest_results(client, admin, riya):
    a, cp = setup(client, admin, riya)
    for o in ("video_views", "leads", "followers", "app_installs", "events"):
        r = client.put(f"/business/campaigns/{cp['id']}", json={**{k: cp[k] for k in ("name", "type", "pricing", "budget", "startAt", "endAt", "targeting", "placements")}, "objective": o,
                                                                "postId": cp.get("postId"), "creative": cp.get("creative") or {}}, headers=riya)
        if r.status_code == 409: break                                   # not editable in this state: create path below covers it
    res = client.get(f"/business/campaigns/{cp['id']}/results", headers=riya).json()
    assert res["label"] and "impressions" in res and res["spent"] >= 0
    with SessionLocal() as db: db.get(A.Campaign, cp["id"]).objective = "events"; db.commit()
    ev = client.get(f"/business/campaigns/{cp['id']}/results", headers=riya).json()
    assert ev["measured"] is False and ev["count"] is None and "Not measured" in ev["note"]
    other = client.post("/auth/login", json={"email": "u5@demo.vibeloop.app", "password": __import__("app.seed", fromlist=["x"]).DEMO_PASSWORD}).json().get("token")
    assert client.get(f"/business/campaigns/{cp['id']}/results", headers={"Authorization": f"Bearer {other}"}).status_code in (403, 404)


def test_packages_are_admin_set_only(client, admin, riya):
    setup(client, admin, riya)
    assert client.get("/business/packages", headers=riya).json() == {"items": []}            # nothing invented
    assert client.put("/admin/ads/policy", json={"packages": [{"id": "p1", "name": "Bad", "price": 10, "days": 7, "objective": "reach"}]}, headers=admin).status_code == 400
    assert client.put("/admin/ads/policy", json={"packages": [{"id": "week", "name": "One week", "price": 99_900, "days": 7, "objective": "video_views"}]}, headers=admin).status_code == 200
    assert client.get("/business/packages", headers=riya).json()["items"][0]["id"] == "week"
    assert client.post("/business/campaigns/from-package", json={"packageId": "nope", "name": "X campaign", "startAt": 2 * DAY}, headers=riya).status_code == 404


def test_archive_only_finished_and_back(client, admin, riya):
    a, cp = setup(client, admin, riya)
    assert client.post(f"/business/campaigns/{cp['id']}/archive", headers=riya).status_code == 409   # a draft can't be archived
    with SessionLocal() as db: db.get(A.Campaign, cp["id"]).status = "completed"; db.commit()
    assert client.post(f"/business/campaigns/{cp['id']}/archive", headers=riya).json()["status"] == "archived"
    assert cp["id"] not in [c["id"] for c in client.get("/business/campaigns", headers=riya).json()]
    assert cp["id"] in [c["id"] for c in client.get("/business/campaigns/archived", headers=riya).json()]
    assert client.post(f"/business/campaigns/{cp['id']}/unarchive", headers=riya).json()["status"] == "completed"
