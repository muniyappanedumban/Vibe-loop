"""R191: the search-results ad slot (/business/campaigns). A campaign shows there only when its placements include "search", which the
admin's ad policy must allow first; feed campaigns never leak into search."""
from app.db import SessionLocal
from tests.conftest import login
from tests.test_ad_creatives import fake_provider, go_live, pytestmark, setup  # noqa: F401


def test_search_slot(client, admin, riya):
    _, cp = setup(client, admin, riya); go_live(client, admin, riya, cp)
    from app.routes_advertisers import A
    v = login(client, "u5@demo.vibeloop.app")
    assert client.get("/ads/slot?place=search", headers=v).json()["ad"] is None      # feed-only campaign
    with SessionLocal() as db: db.get(A.Campaign, cp["id"]).placements = ["search"]; db.commit()
    assert client.get("/ads/slot?place=search", headers=v).json()["ad"] is None      # the place is closed until staff open it
    assert client.put("/admin/ads/policy", json={"placements": ["feed", "search"]}, headers=admin).status_code == 200
    assert client.get("/ads/slot?place=search", headers=v).json()["ad"] is not None
    assert client.get("/ads/slot?place=nowhere", headers=v).status_code == 422
