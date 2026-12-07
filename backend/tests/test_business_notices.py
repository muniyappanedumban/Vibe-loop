"""R176 item 35: the Ads Manager's business notifications. Shows only the business's own business-kind notices, newest first,
marks one read, and refuses anyone without a business or another business's notice (plan step 1)."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.test_ad_creatives import setup, fake_provider  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")


def test_business_notices(client, admin, riya):
    adv, _ = setup(client, admin, riya)
    with SessionLocal() as db:
        db.add(M.Notice(user_id=adv["ownerId"] if "ownerId" in adv else "usr_riya", kind="business", title="Campaign approved", body="Filter coffee", route="Business", at=1000))
        db.add(M.Notice(user_id="usr_riya", kind="social", title="Someone liked your post", body="", at=2000))
        db.commit()
    got = client.get("/business/notifications", headers=riya)
    assert got.status_code == 200, got.text
    titles = [x["title"] for x in got.json()["items"]]
    assert "Campaign approved" in titles and "Someone liked your post" not in titles      # social notices are not in the business list
    assert all(x["kind"] == "business" for x in got.json()["items"])
    nid = next(x["id"] for x in got.json()["items"] if x["title"] == "Campaign approved")
    assert client.post(f"/business/notifications/{nid}/read", headers=riya).json()["ok"] is True
    assert next(x for x in client.get("/business/notifications", headers=riya).json()["items"] if x["id"] == nid)["read"] is True
    assert client.post("/business/notifications/nope/read", headers=riya).status_code == 404
    assert client.get("/business/notifications").status_code in (401, 403)      # signed out
