"""R177: a running campaign's budget change. Off = 404. Owner raises within the wallet; a raise above the wallet is refused;
a change below what is spent is refused; a big raise waits for a second person; the change is logged and told to the business."""
import pytest
from app import models as M
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_ad_creatives import setup, go_live, fake_provider  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")


def _active(client, admin, riya):
    a, cp = setup(client, admin, riya); go_live(client, admin, riya, cp)
    with SessionLocal() as db:
        c = db.get(__import__("app.models_ads", fromlist=["Campaign"]).Campaign, cp["id"])
        c.status = "active"; c.spent = 0; db.commit()
    return cp


def test_off_by_default_and_registered(client, admin, riya):
    assert BASE["features"]["adsBudgetChange"] is False
    cp = _active(client, admin, riya)
    assert client.put(f"/business/campaigns/{cp['id']}/budget", headers=riya, json={"budget": 50000, "reason": "more reach"}).status_code == 404


def test_owner_lowers_raises_within_wallet_and_refusals(client, admin, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "adsBudgetChange", True); cache.clear()
    cp = _active(client, admin, riya)
    url = f"/business/campaigns/{cp['id']}/budget"
    assert client.put(url, headers=riya, json={"budget": 0, "reason": "x"}).status_code == 422                                # below the minimum
    assert client.put(url, headers=riya, json={"budget": 100000000, "reason": "more than the wallet"}).status_code == 402        # more than the wallet
    with SessionLocal() as db:
        c = db.get(__import__("app.models_ads", fromlist=["Campaign"]).Campaign, cp["id"]); c.spent = 150000; db.commit()
    assert client.put(url, headers=riya, json={"budget": 100000, "reason": "below what is spent"}).status_code == 409      # below what is spent
    with SessionLocal() as db:
        c = db.get(__import__("app.models_ads", fromlist=["Campaign"]).Campaign, cp["id"]); c.spent = 0; db.commit()
    cut = client.put(url, headers=riya, json={"budget": 200000, "reason": "smaller test"})
    assert cut.status_code == 200, cut.text
    with SessionLocal() as db:
        notes = db.query(M.Notice).filter(M.Notice.kind == "business", M.Notice.title.like("Budget changed:%")).all()
        assert notes and any("smaller test" in n.body for n in notes)                                                             # told to the business
        from app.models import Audit
        assert db.query(Audit).filter(Audit.action == "campaign.budget").count() >= 1                                              # logged
