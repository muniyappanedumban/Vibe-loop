import pytest
from app.db import SessionLocal
from app import models as M
from app import models_earn as E
from app import ledger as L
from app.routes_money import mark_paid
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")   # adults' features; the seed's people have no date


@pytest.fixture(autouse=True)
def fake_provider(monkeypatch):
    from app.providers import razorpay
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/" + k["order_id"]})

def on(c, admin):
    c.put("/admin/money/settings", json={"money": True, "tips": True, "platformFees": True, "holdDays": 0}, headers=admin)
    c.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_test_x", "keySecret": "s", "webhookSecret": "w"}}, headers=admin)
    c.post("/admin/commission/defaults", headers=admin)
    c.put("/admin/earn/settings", json={"memberships": True}, headers=admin)   # R105 (CE 3 Dec, vibeloop5): creator memberships are OFF by default now; the admin turns them on

def adult(uid):
    db = SessionLocal(); u = db.get(M.User, uid); u.profile = {**(u.profile or {}), "birthDate": "1990-01-01", "teen": False}; db.commit(); db.close()

def pay(oid):
    db = SessionLocal(); mark_paid(db, oid, "razorpay"); db.commit(); db.close()

def approve(c, admin, h, uid, *features):
    c.post("/me/earn/apply", json={"features": list(features)}, headers=h)
    return c.post(f"/admin/earn/creators/{uid}", json={"status": "approved"}, headers=admin).json()


def test_monetization_needs_approval(client, admin, riya):
    on(client, admin); adult("usr_riya")
    fan = login(client, "u4@demo.vibeloop.app")
    gifts = client.post("/admin/earn/gifts/defaults", headers=admin).json()
    assert len(gifts) == 5 and client.post("/admin/earn/gifts/defaults", headers=admin).status_code == 409
    assert client.post("/earn/gifts/send", json={"to": "usr_riya", "giftId": gifts[0]["id"]}, headers=fan).status_code == 403  # not approved
    st = client.get("/me/earn/status", headers=riya).json()
    assert st["status"] == "none" and "never switched on automatically" in st["explain"]
    assert client.get("/admin/earn/creators", headers=riya).status_code == 403
    r = approve(client, admin, riya, "usr_riya", "gifts", "memberships")
    assert r["status"] == "approved" and r["features"] == {"gifts": True, "memberships": True}
    row = next(x for x in client.get("/admin/earn/creators", headers=admin).json() if x["creatorId"] == "usr_riya")
    assert row["adult"] is True and "followers" in row


def test_gift_paid_creates_gift_and_ledger_split(client, admin, riya):
    on(client, admin); adult("usr_riya"); adult("u4"); approve(client, admin, riya, "usr_riya", "gifts")
    fan = login(client, "u4@demo.vibeloop.app")
    gifts = client.post("/admin/earn/gifts/defaults", headers=admin).json()
    rocket = next(g for g in gifts if g["name"] == "Rocket")
    assert client.post("/earn/gifts/send", json={"to": "u4", "giftId": rocket["id"]}, headers=fan).status_code == 400  # self
    o = client.post("/earn/gifts/send", json={"to": "usr_riya", "giftId": rocket["id"], "message": "love it"}, headers=fan).json()
    db = SessionLocal(); assert db.query(E.Gift).count() == 0; db.close()  # nothing until the webhook says paid
    pay(o["orderId"]); pay(o["orderId"])
    got = client.get("/me/gifts", headers=riya).json()
    assert len(got) == 1 and got[0]["message"] == "love it" and got[0]["gift"]["name"] == "Rocket"
    assert client.get("/me/gifts?direction=sent", headers=fan).json()[0]["to"] == "usr_riya"
    db = SessionLocal(); e = db.query(L.LedgerEntry).filter_by(order_id=o["orderId"], account="creator").one(); db.close()
    assert e.kind == "gift" and e.net == 8000 and e.commission == 2000  # gifts 80/20
    client.put("/admin/earn/settings", json={"maxGiftSpendPerDay": 12000}, headers=admin)
    assert client.post("/earn/gifts/send", json={"to": "usr_riya", "giftId": rocket["id"]}, headers=fan).status_code == 429


def test_teen_cannot_gift_or_monetize(client, admin, riya):
    on(client, admin); adult("usr_riya"); approve(client, admin, riya, "usr_riya", "gifts")
    db = SessionLocal(); u = db.get(M.User, "u5"); u.profile = {**(u.profile or {}), "teen": True}; db.commit(); db.close()
    teen = login(client, "u5@demo.vibeloop.app")
    g = client.post("/admin/earn/gifts/defaults", headers=admin).json()[0]
    assert client.post("/earn/gifts/send", json={"to": "usr_riya", "giftId": g["id"]}, headers=teen).status_code == 403
    assert client.post("/me/earn/apply", json={"features": ["gifts"]}, headers=teen).status_code == 403


def test_memberships_join_renew_cancel_expire(client, admin, riya):
    on(client, admin); adult("usr_riya"); approve(client, admin, riya, "usr_riya", "memberships")
    fan = login(client, "u4@demo.vibeloop.app")
    t = client.post("/me/earn/tiers", json={"name": "Inner Circle", "price": 9900, "perks": ["Early Loops"]}, headers=riya).json()
    assert client.post("/me/earn/tiers", json={"name": "X", "price": 10}, headers=riya).status_code == 422
    tiers = client.get("/creators/usr_riya/tiers", headers=fan).json()
    assert tiers[0]["id"] == t["id"] and tiers[0]["joined"] is False
    o = client.post("/earn/memberships/join", json={"tierId": t["id"]}, headers=fan).json(); pay(o["orderId"])
    mine = client.get("/me/memberships", headers=fan).json()
    assert mine[0]["status"] == "active" and client.get("/creators/usr_riya/tiers", headers=fan).json()[0]["joined"]
    first = mine[0]["renewsAt"]
    o2 = client.post("/earn/memberships/join", json={"tierId": t["id"]}, headers=fan).json(); pay(o2["orderId"])
    assert client.get("/me/memberships", headers=fan).json()[0]["renewsAt"] == first + 30 * 86_400_000  # renewal extends, no duplicate
    assert client.get("/me/earn/members", headers=riya).json()[0]["memberId"] == "u4"
    assert client.get("/me/earn/tiers", headers=riya).json()[0]["members"] == 1
    db = SessionLocal(); e = db.query(L.LedgerEntry).filter_by(order_id=o["orderId"], account="creator").one(); db.close()
    assert e.kind == "membership" and e.net == 9900 * 85 // 100
    # Staff pause new members: who is one renews, nobody else joins; applying again doesn't end the pause
    new = login(client, "fan2@demo.vibeloop.app"); stop = lambda on: client.post("/admin/earn/creators/usr_riya/members", json={"paused": on, "reason": "too many complaints"}, headers=admin).status_code  # noqa: E731
    assert stop(True) == 200 and client.get("/creators/usr_riya/tiers", headers=new).json() == [] and client.get("/creators/usr_riya/tiers", headers=fan).json()[0]["joined"]
    assert client.post("/earn/memberships/join", json={"tierId": t["id"]}, headers=new).status_code == 403 and client.post("/earn/memberships/join", json={"tierId": t["id"]}, headers=fan).status_code == 200
    approve(client, admin, riya, "usr_riya", "memberships"); row = next(c for c in client.get("/admin/earn/creators", headers=admin).json() if c["creatorId"] == "usr_riya")
    assert row["pausedNew"] is True and row["members"] == 1 and "pausedNew" not in row["features"]
    assert client.get("/admin/earn/members", headers=admin).json()["paused"] == 1 and stop(False) == 200 and client.get("/creators/usr_riya/tiers", headers=new).json()
    m = client.post(f"/me/memberships/{mine[0]['id']}/cancel", headers=fan).json()
    assert m["status"] == "cancelled"
    db = SessionLocal(); mm = db.get(E.Membership, mine[0]["id"]); mm.renews_at = M.now_ms() - 1; db.commit(); db.close()
    assert client.get("/me/memberships", headers=fan).json()[0]["status"] == "expired"
    assert client.post("/earn/memberships/join", json={"tierId": t["id"]}, headers=riya).status_code == 400  # own tier


def test_switches_and_tip_history(client, admin, riya):
    on(client, admin); adult("usr_riya"); approve(client, admin, riya, "usr_riya", "gifts", "memberships")
    client.put("/admin/earn/settings", json={"gifts": False, "memberships": False}, headers=admin)
    fan = login(client, "u4@demo.vibeloop.app")
    assert client.get("/earn/gifts", headers=fan).json() == []
    assert client.post("/me/earn/tiers", json={"name": "Club", "price": 5000}, headers=riya).status_code == 403
    assert client.put("/admin/earn/settings", json={"bogus": 1}, headers=admin).status_code == 400
    tip = client.post("/money/tips", json={"to": "usr_riya", "amount": 5000}, headers=fan).json(); pay(tip["orderId"])
    assert client.get("/me/tips", headers=riya).json()[0]["amount"] == 5000
    assert client.get("/me/tips?direction=sent", headers=fan).json()[0]["to"] == "usr_riya"


def test_edit_tier_owner_only_cap_and_switch(client, admin, riya):
    """Editing a tier: owner only; re-activating can't exceed the active-tier cap; refused while memberships are off; audited."""
    on(client, admin); adult("usr_riya"); approve(client, admin, riya, "usr_riya", "memberships")
    cap = client.get("/admin/earn/settings", headers=admin).json()["maxTiersPerCreator"]
    tiers = [client.post("/me/earn/tiers", json={"name": f"Tier {i}", "price": 4900 + i}, headers=riya).json() for i in range(cap)]
    t0 = tiers[0]
    assert client.put(f"/me/earn/tiers/{t0['id']}", json={"name": "Hijack", "price": 4900}, headers=login(client, "u4@demo.vibeloop.app")).status_code == 404
    assert client.put(f"/me/earn/tiers/{t0['id']}", json={"name": "Tier 0", "price": 4900, "active": False}, headers=riya).json()["active"] is False
    extra = client.post("/me/earn/tiers", json={"name": "Extra", "price": 5900}, headers=riya).json()          # back at the cap
    assert extra["active"]
    assert client.put(f"/me/earn/tiers/{t0['id']}", json={"name": "Tier 0", "price": 4900, "active": True}, headers=riya).status_code == 409
    r = client.put(f"/me/earn/tiers/{extra['id']}", json={"name": "Extra plus", "price": 6900}, headers=riya).json()
    assert r["name"] == "Extra plus" and r["price"] == 6900
    from app.db import SessionLocal
    from app import models as M
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "tier.edit").count() >= 2
    client.put("/admin/earn/settings", json={"memberships": False}, headers=admin)
    assert client.put(f"/me/earn/tiers/{extra['id']}", json={"name": "Extra", "price": 6900}, headers=riya).status_code == 403


def test_row1654_a_gift_on_one_post_names_only_a_post_of_theirs_the_sender_can_see(client, admin, riya):
    """ONE LIST 1654: one-time support on a specific post is a gift with postId; the post must be the creator's own and visible to the sender."""
    on(client, admin); adult("usr_riya"); adult("u4"); approve(client, admin, riya, "usr_riya", "gifts")
    fan = login(client, "u4@demo.vibeloop.app")
    rocket = next(g for g in client.post("/admin/earn/gifts/defaults", headers=admin).json() if g["name"] == "Rocket")
    mine = client.post("/posts", json={"kind": "thought", "text": "gift me"}, headers=riya).json()["id"]
    other = client.post("/posts", json={"kind": "thought", "text": "not riya's"}, headers=login(client, "u5@demo.vibeloop.app")).json()["id"]
    send = lambda pid: client.post("/earn/gifts/send", json={"to": "usr_riya", "giftId": rocket["id"], "postId": pid}, headers=fan)  # noqa: E731
    assert send("p_nope").status_code == 404 and send(other).status_code == 404          # missing, or somebody else's post
    with SessionLocal() as db: db.get(M.Post, mine).hidden = True; db.commit()
    assert send(mine).status_code == 404                                                  # hidden
    with SessionLocal() as db: db.get(M.Post, mine).hidden = False; db.commit()
    o = send(mine).json(); pay(o["orderId"])
    got = client.get("/me/gifts", headers=riya).json()
    assert len(got) == 1 and got[0]["postId"] == mine


def test_r105_money_switches_off_by_default(client, admin):
    """R105: platform subscriptions, platform fees and creator memberships each have an admin switch, audited, OFF by default."""
    m = client.get("/admin/money/settings", headers=admin).json()
    assert m["subscriptions"] is False and m["platformFees"] is False and m["money"] is False
    assert client.get("/admin/earn/settings", headers=admin).json()["memberships"] is False


def _more(client, admin, *names):
    c = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base", {})
    assert client.put("/admin/config/base", json={**c, "features": {**c.get("features", {}), **{n: True for n in names}}}, headers=admin).status_code == 200

def test_a_membership_for_longer(client, admin, riya):
    on(client, admin); adult("usr_riya"); approve(client, admin, riya, "usr_riya", "memberships"); fan = login(client, "u4@demo.vibeloop.app")
    t = client.post("/me/earn/tiers", json={"name": "Inner Circle", "price": 9900, "perks": []}, headers=riya).json(); path = f"/me/earn/tiers/{t['id']}/terms"
    assert client.put(path, json={"m3": 25_000}, headers=riya).status_code == 404 and client.post("/earn/memberships/join", json={"tierId": t["id"], "days": 90}, headers=fan).status_code == 409      # OFF
    _more(client, admin, "memberTerms"); assert client.put(path, json={"m3": 29_701}, headers=riya).status_code == 400      # more than three single months
    assert client.put(path, json={"m3": 25_000}, headers=riya).json()["terms"] == [{"days": 90, "price": 25_000}] and client.get("/creators/usr_riya/tiers", headers=fan).json()[0]["terms"] == [{"days": 90, "price": 25_000}]
    assert client.post("/earn/memberships/join", json={"tierId": t["id"], "days": 90, "amount": 24_000}, headers=fan).status_code == 409 and client.post("/earn/memberships/join", json={"tierId": t["id"], "days": 365}, headers=fan).status_code == 409
    now = M.now_ms(); o = client.post("/earn/memberships/join", json={"tierId": t["id"], "days": 90, "amount": 25_000}, headers=fan).json(); pay(o["orderId"]); m = client.get("/me/memberships", headers=fan).json()[0]
    assert abs(m["renewsAt"] - now - 90 * 86_400_000) < 120_000

def test_a_membership_as_a_present(client, admin, riya):
    on(client, admin); adult("usr_riya"); adult("u4"); approve(client, admin, riya, "usr_riya", "memberships"); fan = login(client, "u4@demo.vibeloop.app")
    t = client.post("/me/earn/tiers", json={"name": "Inner Circle", "price": 9900, "perks": []}, headers=riya).json()
    db = SessionLocal(); to = next(u for u in db.query(M.User).order_by(M.User.id) if u.id not in ("usr_riya", "u4") and u.role == "creator" and not u.suspended and not (u.profile or {}).get("private")); tid, handle = to.id, to.handle; db.commit(); db.close(); adult(tid)
    body = {"tierId": t["id"], "to": handle, "days": 30, "message": "Happy birthday"}; give = lambda: client.post("/earn/memberships/gift", json=body, headers=fan)  # noqa: E731
    assert give().status_code == 404; _more(client, admin, "memberGifts")
    db = SessionLocal(); db.query(M.Edge).filter(M.Edge.kind == "follow", M.Edge.user_id == tid, M.Edge.target == "u4").delete(); db.commit(); assert give().status_code == 404      # doesn't follow the giver
    db.add(M.Edge(user_id=tid, target="u4", kind="follow")); db.commit(); r = give(); assert r.status_code == 200, r.text
    assert not db.query(E.Membership).filter(E.Membership.member_id == tid).count(); pay(r.json()["orderId"]); db.expire_all()
    m = db.query(E.Membership).filter(E.Membership.member_id == tid).one(); assert m.creator_id == "usr_riya" and m.status == "active" and not client.get("/me/memberships", headers=fan).json()
    assert db.query(M.Notice).filter(M.Notice.user_id == tid, M.Notice.kind == "gift", M.Notice.body == "Happy birthday").count() == 1
    db.add(M.KV(ns="nogift", key=tid, value={"at": 1})); db.commit(); db.close(); assert give().status_code == 409
