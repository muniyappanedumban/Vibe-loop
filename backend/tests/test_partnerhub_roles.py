"""R169 §9 PartnerHub: Marketing Manager and Customer Support, given only while features.partnerHubRoles is on; their own permissions."""
import pytest
from app.biz_access import GRANTS, NEW_ROLES
from app.config_resolver import BASE
from tests.conftest import login
from tests.test_org import biz, me
pytestmark = pytest.mark.usefixtures("dated")


def test_permissions():
    mm, cs = GRANTS["marketing_manager"], GRANTS["customer_support"]
    assert {"campaigns.write", "creatives.write", "reports.export"} <= mm and not {"billing.read", "billing.write", "leads.write", "leads.export"} & mm
    assert {"leads.read", "leads.write"} <= cs and not {"billing.read", "reports.read", "campaigns.write", "leads.export"} & cs
    assert set(NEW_ROLES) == {"marketing_manager", "customer_support"}


def test_given_only_while_on(client, admin, riya, monkeypatch):
    from app.cache import cache
    biz(client, admin, riya); u1 = login(client, "u1@demo.vibeloop.app")
    ask = lambda role: client.post("/org/members", headers=riya, json={"handle": me(client, u1)["handle"], "role": role})
    assert ask("marketing_manager").status_code == 400
    monkeypatch.setitem(BASE["features"], "partnerHubRoles", True); cache.clear()
    assert ask("customer_support").status_code == 200
