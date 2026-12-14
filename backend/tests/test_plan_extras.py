"""#175 part 2: plan module/type, admin-enabled trials (once, no auto-charge), team seats with entitlements."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login
from tests.test_subs_lifecycle import setup, buy, fake_provider  # noqa: F401
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # adults' features; the seed's people have no date


def test_meta_and_module_filter(client, admin, riya):
    setup(client, admin)
    assert client.put("/admin/money/plans/plan_backstage/meta", headers=riya, json={"module": "hush"}).status_code == 403
    m = client.put("/admin/money/plans/plan_backstage/meta", headers=admin, json={"module": "glow", "type": "creator", "seats": 2, "trialDays": 7})
    from tests.conftest import plan_approved
    m = plan_approved(client, m)
    assert m == {"module": "glow", "type": "creator", "seats": 2, "trialDays": 7, "areas": [], "offer": None, "tier": ""}   # R54 adds areas/offer (empty); R169 a tier slot (none)
    assert client.put("/admin/money/plans/plan_backstage/meta", headers=admin, json={"trialDays": 90}).status_code == 422
    ids = lambda q: [p["id"] for p in client.get("/money/plans" + q, headers=riya).json()]  # noqa: E731
    assert "plan_backstage" in ids("?module=glow") and "plan_backstage" not in ids("?module=hush")


def test_no_trial_of_a_plan_that_is_not_offered(client, admin, riya, monkeypatch):
    setup(client, admin)
    from tests.conftest import plan_approved
    from app import plan_extras as PX
    plan_approved(client, client.put("/admin/money/plans/plan_backstage/meta", headers=admin, json={"trialDays": 7}))
    monkeypatch.setattr(PX, "offered", lambda *a, **k: False)
    r = client.post("/me/subscription/trial", headers=riya, json={"planId": "plan_backstage"})
    assert r.status_code == 409 and "offered" in r.json()["detail"]
    plan_approved(client, client.put("/admin/money/plans/plan_backstage/meta", headers=admin, json={"trialDays": 0}))


def test_trial_only_when_enabled_and_once(client, admin, riya):
    setup(client, admin)
    assert client.post("/me/subscription/trial", headers=riya, json={"planId": "plan_backstage"}).status_code == 409  # off by default
    from tests.conftest import plan_approved
    plan_approved(client, client.put("/admin/money/plans/plan_backstage/meta", headers=admin, json={"trialDays": 7}))
    t = client.post("/me/subscription/trial", headers=riya, json={"planId": "plan_backstage"}).json()
    assert t["trial"] and t["status"] == "active" and "Nothing is charged" in t["note"]
    assert client.get("/me/entitlements", headers=riya).json()["plan"] == "plan_backstage"
    with SessionLocal() as db:
        for s in db.query(M.Subscription).filter_by(user_id="usr_riya"): s.status = "expired"
        db.commit()
    assert client.post("/me/subscription/trial", headers=riya, json={"planId": "plan_backstage"}).json()["detail"].startswith("You've already had")


def test_seats(client, admin, riya):
    setup(client, admin)
    client.put("/admin/money/plans/plan_backstage/meta", headers=admin, json={"seats": 1})
    buy()
    a, b = login(client, "u4@demo.vibeloop.app"), login(client, "u5@demo.vibeloop.app")
    assert client.get("/me/entitlements", headers=a).json()["plan"] is None
    s = client.post("/me/subscription/seats", headers=riya, json={"userId": "u4"}).json()
    assert s["used"] == 1 and s["members"][0]["id"] == "u4"
    e = client.get("/me/entitlements", headers=a).json(); assert e["plan"] == "plan_backstage" and e["via"] == "seat"
    assert client.post("/me/subscription/seats", headers=riya, json={"userId": "u5"}).status_code == 409  # all seats used
    assert client.post("/me/subscription/seats", headers=a, json={"userId": "u5"}).status_code == 404     # seat holders can't add
    client.delete("/me/subscription/seats/u4", headers=riya)
    assert client.get("/me/entitlements", headers=a).json()["plan"] is None
    assert client.get("/me/entitlements", headers=b).json()["plan"] is None
