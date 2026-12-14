"""Gap L331: a job ad promotes one open job of the business; OFF until marketing turns the format on; 18+; stops when the job closes."""
from app.db import SessionLocal
from app import models as M
from app.models_hiring import Job
from tests.conftest import login
from tests.test_ad_creatives import setup, go_live, upload, fake_provider  # noqa: F401
from tests.test_r90_ad_formats import _approve
import pytest
pytestmark = pytest.mark.usefixtures("dated")
DAY = 86_400_000


def test_job_ad(client, admin, riya):
    a, cp = setup(client, admin, riya); go_live(client, admin, riya, cp)
    base = f"/business/campaigns/{cp['id']}/creatives"; img = upload(client, riya)
    with SessionLocal() as db:
        db.add(Job(id="job_ad1", poster_id="usr_riya", org_id=a["id"], title="Dosa master", category="food", description="x", work_mode="onsite", location="Kovai",
                   deadline_at=M.now_ms() + 9 * DAY, platform="both", status="open"))
        db.add(Job(id="job_other", poster_id="u2", title="Not hers", category="food", description="x", work_mode="onsite", deadline_at=M.now_ms() + DAY, platform="both", status="open"))
        db.commit()
    body = {"format": "job_ad", "cta": "See the job", "media": [{"mediaId": img}], "jobId": "job_ad1"}
    assert client.post(base, json={**body, "jobId": "job_other"}, headers=riya).status_code == 400      # someone else's job
    assert client.post(base, json={**body, "cta": "Learn more"}, headers=riya).status_code == 400       # its own button
    assert client.post(base, json={"format": "image", "media": [{"mediaId": img}], "cta": "See the job", "url": "https://x.in"}, headers=riya).status_code == 400
    _approve(client, admin, riya, cp, body)
    v = login(client, "u5@demo.vibeloop.app")
    assert client.get("/ads/slot?place=feed", headers=v).json()["ad"] is None          # format still OFF
    assert client.get("/admin/promotions/settings", headers=admin).json()["formats"]["job_ad"] is False
    client.put("/admin/promotions/settings", json={"formats": {"job_ad": True}}, headers=admin)
    s = client.get("/ads/slot?place=feed", headers=v).json()["ad"]; assert s and s["creative"]["job"]["title"] == "Dosa master"
    with SessionLocal() as db: db.get(Job, "job_ad1").status = "closed"; db.commit()
    assert client.get("/ads/slot?place=feed", headers=login(client, "u6@demo.vibeloop.app")).json()["ad"] is None   # closed: stops
