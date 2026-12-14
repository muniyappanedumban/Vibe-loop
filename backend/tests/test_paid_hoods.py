"""L196 paid Hoods (features.paidHoods OFF): joining needs the owner's membership tier."""
import pytest
from app import models as M, models_earn as E
from app.config_resolver import BASE
from app.db import SessionLocal


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    return lambda: monkeypatch.setitem(BASE["features"], "paidHoods", True)


def _setup(client, owner, other):
    me = client.get("/me", headers=owner).json()["id"]; you = client.get("/me", headers=other).json()["id"]
    with SessionLocal() as db:
        t = M.Town(name="paid hood test", owner_id=me, open=True); db.add(t); db.flush()
        db.add(M.TownMember(town_id=t.id, user_id=me, role="owner"))
        x = E.MembershipTier(creator_id=me, name="Gold", price=9900, perks=[], active=True); y = E.MembershipTier(creator_id=you, name="Theirs", price=9900, perks=[], active=True)
        db.add_all([x, y]); db.commit(); return t.id, x.id, y.id, me, you


def test_off_no_gate_and_no_setting(client, riya, admin):
    tid, tier, _, _, _ = _setup(client, riya, admin)
    assert client.get(f"/towns/{tid}/paid", headers=admin).json() == {"on": False, "tier": None}
    assert client.put(f"/towns/{tid}/paid", json={"tierId": tier}, headers=riya).status_code == 403
    assert client.post(f"/towns/{tid}/join", json={}, headers=admin).status_code == 200


def test_on_owner_only_own_tier_and_join_needs_membership(client, riya, admin, on):
    on(); tid, tier, theirs, me, you = _setup(client, riya, admin)
    assert client.put(f"/towns/{tid}/paid", json={"tierId": tier}, headers=admin).status_code == 403
    assert client.put(f"/towns/{tid}/paid", json={"tierId": theirs}, headers=riya).status_code == 400
    r = client.put(f"/towns/{tid}/paid", json={"tierId": tier}, headers=riya).json()
    assert r["tier"]["id"] == tier and r["tier"]["access"] is True
    r = client.post(f"/towns/{tid}/join", json={}, headers=admin)
    assert r.status_code == 402 and r.json()["detail"]["tierId"] == tier
    with SessionLocal() as db:
        db.add(E.Membership(member_id=you, creator_id=me, tier_id=tier, status="active", renews_at=M.now_ms() + 86400000, order_id="ord_test_paidhood")); db.commit()
    assert client.get(f"/towns/{tid}/paid", headers=admin).json()["tier"]["access"] is True
    assert client.post(f"/towns/{tid}/join", json={}, headers=admin).status_code == 200
    assert client.put(f"/towns/{tid}/paid", json={"tierId": None}, headers=riya).json()["tier"] is None
