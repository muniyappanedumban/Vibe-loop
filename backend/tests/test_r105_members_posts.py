"""R105 members-only posts (vibeloop2): two levels (admin: features.membersPosts + glow side + Earn + the memberships setting; creator:
Earn-approved for memberships with an active tier). The creator always sees the post; a paid-up member at or above minTier sees it; a
non-member, a lapsed member, a member below minTier, or anyone while either level is off, does not (404 / left out)."""
from app import config, models as M, models_earn as E
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_v6 import u


def _admin(mp, on=True):
    mp.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("membersPosts", "glow.membersPosts", "earn"): mp.setitem(BASE["features"], k, on)
    from app import routes_earn as RE
    mp.setitem(RE.EARN_DEFAULTS, "memberships", on)      # the Earn "memberships" admin setting (OFF by default since vibeloop5's 25c40ce2b)


def _creator(db, active=True):
    db.merge(E.CreatorMonetization(creator_id="usr_riya", status="approved", features={"memberships": True}))
    db.merge(E.MembershipTier(id="tier_lo", creator_id="usr_riya", name="Fan", price=4900, perks=[], active=active))
    db.merge(E.MembershipTier(id="tier_hi", creator_id="usr_riya", name="Super", price=19900, perks=[], active=active)); db.commit()


def _post(client, riya, **kw):
    r = client.post("/posts", headers=riya, json={"kind": "thought", "text": "for my members", "audience": "members", **kw}); return r


def test_admin_off_creator_cannot(client, riya, monkeypatch):
    with SessionLocal() as db: _creator(db)
    _admin(monkeypatch, False)
    assert _post(client, riya).status_code == 403


def test_creator_off_cannot(client, riya, monkeypatch):
    _admin(monkeypatch)
    with SessionLocal() as db: _creator(db, active=False)
    assert _post(client, riya).status_code == 403


def test_members_see_others_dont(client, riya, monkeypatch):
    _admin(monkeypatch)
    with SessionLocal() as db: _creator(db)
    p = _post(client, riya, minTier="tier_hi"); assert p.status_code == 200, p.text; pid = p.json()["id"]
    assert client.get(f"/posts/{pid}", headers=riya).status_code == 200                      # the creator always
    fan = u(client, "u1"); FAN = client.get("/me", headers=fan).json()["id"]
    assert client.get(f"/posts/{pid}", headers=fan).status_code == 404                       # not a member
    with SessionLocal() as db: db.add(E.Membership(id="mem_lo", tier_id="tier_lo", creator_id="usr_riya", member_id=FAN, status="active", renews_at=M.now_ms() + 86_400_000, order_id="o")); db.commit()
    assert client.get(f"/posts/{pid}", headers=fan).status_code == 404                       # below minTier
    with SessionLocal() as db: db.add(E.Membership(id="mem_hi", tier_id="tier_hi", creator_id="usr_riya", member_id=FAN, status="cancelled", renews_at=M.now_ms() + 86_400_000, order_id="o")); db.commit()
    assert client.get(f"/posts/{pid}", headers=fan).status_code == 200                       # paid up (cancelled, not yet ended)
    with SessionLocal() as db:
        for m in db.query(E.Membership).filter_by(member_id=FAN): m.renews_at = M.now_ms() - 1
        db.commit()
    assert client.get(f"/posts/{pid}", headers=fan).status_code == 404                       # lapsed
    tiers = client.get("/creators/usr_riya/tiers", headers=fan).json(); assert tiers and tiers[0]["memberPosts"] >= 1
    _admin(monkeypatch, False)
    assert client.get(f"/posts/{pid}", headers=riya).status_code == 200                      # the creator still sees their own
    assert client.get("/creators/usr_riya/tiers", headers=fan).json() == [] or all(t["memberPosts"] == 0 for t in client.get("/creators/usr_riya/tiers", headers=fan).json())
