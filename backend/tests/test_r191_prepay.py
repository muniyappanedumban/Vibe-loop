"""R191 addendum: with adsPrepayFull on, a per-impression campaign (made through /business/campaigns) starts only when the wallet covers its
whole remaining budget."""
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_ad_creatives import fake_provider, go_live, pytestmark, setup  # noqa: F401


def test_pay_before_start(client, admin, riya, monkeypatch):
    _, cp = setup(client, admin, riya); go_live(client, admin, riya, cp)       # approved; wallet 500000
    from app.routes_advertisers import A
    with SessionLocal() as db: c = db.get(A.Campaign, cp["id"]); assert c.status == "approved"; c.budget = 10_000_000; db.commit()   # more than the wallet
    monkeypatch.setitem(BASE["features"], "adsPrepayFull", True); from app.cache import cache; cache.clear()
    v = login(client, "u5@demo.vibeloop.app")
    assert client.get("/ads/slot?place=feed", headers=v).json()["ad"] is None
    with SessionLocal() as db: assert db.get(A.Campaign, cp["id"]).status == "approved"           # waits, nothing charged
    with SessionLocal() as db: db.get(A.Campaign, cp["id"]).budget = 300_000; db.commit()         # now the wallet covers it
    assert client.get("/ads/slot?place=feed", headers=v).json()["ad"] is not None
    with SessionLocal() as db: assert db.get(A.Campaign, cp["id"]).status == "active"
