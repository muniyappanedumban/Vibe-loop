"""R132: the admin sets what creators may charge for a membership; a second finance person must agree to a change."""
import pytest
from app.db import SessionLocal
from app import models as M
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")

def test_limits(client, admin, riya):
    client.put("/admin/money/settings", headers=admin, json={"money": True}); client.put("/admin/earn/settings", headers=admin, json={"memberships": True, "requireApproval": False})
    tier = lambda price, **k: {"name": "Fan", "price": price, "perks": [], **k}  # noqa: E731
    t = client.post("/me/earn/tiers", headers=riya, json=tier(5000)); assert t.status_code == 200, t.text; t = t.json()["id"]
    put = lambda b: client.put("/admin/earn/settings", headers=admin, json=b)  # noqa: E731
    for bad in ({"tierMin": 500}, {"tierMin": 9000, "tierMax": 8000}, {"tierMax": "x"}, {"tierMin": True}, {"tierMin": 9900, "gifts": True}): assert put(bad).status_code == 400, bad
    r = put({"tierMin": 9900, "tierMax": 49900}); assert r.status_code == 202
    assert client.post("/me/earn/tiers", headers=riya, json=tier(5000)).status_code == 200                        # nothing changes while it waits
    assert put({"gifts": False}).status_code == 200
    with SessionLocal() as db: db.get(M.User, "u2").role = "owner"; db.commit()
    two = login(client, "u2@demo.vibeloop.app"); ok = client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", headers=two, json={}); assert ok.json()["status"] == "executed", ok.text
    s = client.get("/admin/earn/settings", headers=admin).json(); assert (s["tierMin"], s["tierMax"], s["gifts"]) == (9900, 49900, False)
    assert client.get("/earn/tier-limits", headers=riya).json() == {"tierMin": 9900, "tierMax": 49900}
    for price, code in ((9800, 400), (50000, 400), (9900, 200)): assert client.post("/me/earn/tiers", headers=riya, json=tier(price)).status_code == code, price
    up = lambda **k: client.put(f"/me/earn/tiers/{t}", headers=riya, json=tier(5000, **k)).status_code  # noqa: E731
    assert client.put(f"/me/earn/tiers/{t}", headers=riya, json={**tier(5000), "name": "Fans"}).status_code == 200      # the old price stays while only the name changes
    assert up(active=False) == 200 and up(active=True) == 400                                                     # but it can't be put on sale again outside the limits

def test_a_profession_can_have_narrower_limits(client, admin, riya):
    """R132 screen 58. A range in the price book, member.<profession>; never wider than everybody's."""
    client.put("/admin/money/settings", headers=admin, json={"money": True}); client.put("/admin/earn/settings", headers=admin, json={"memberships": True, "requireApproval": False})
    with SessionLocal() as db: db.add_all([M.KV(ns="priceRanges", key="member.teacher", value={"min": 4900, "max": 149900}), M.KV(ns="priceRanges", key="member.other", value={"min": 100, "max": 99_000_000})]); db.commit()
    lim = lambda: client.get("/earn/tier-limits", headers=riya).json()  # noqa: E731
    def be(p):
        with SessionLocal() as db: db.merge(M.KV(ns="trust_profession", key="usr_riya", value={"id": p})); db.commit()
    wide = lim(); be("teacher"); assert lim() == {"tierMin": 4900, "tierMax": 149900}
    tier = lambda price: client.post("/me/earn/tiers", headers=riya, json={"name": "Fan", "price": price, "perks": []}).status_code  # noqa: E731
    assert tier(4800) == 400 and tier(150000) == 400 and tier(4900) == 200
    be("other"); assert lim() == wide
