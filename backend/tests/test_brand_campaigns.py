"""Creator campaigns (features.brandCampaigns, OFF): invite, offers with numbers, the frozen agreement, rating, dispute, staff first, "Sponsored" on the post."""
import threading
import pytest
from sqlalchemy import delete, select
from app import brand_campaigns as X, marketplace as K, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_adworks import business, on
from tests.test_marketplace import brief
pytestmark = pytest.mark.usefixtures("dated")
DAY = 86_400_000; PITCH = {"pitch": "I review chai every week for my followers"}

def ok(r, code=200): assert r.status_code == code, (r.status_code, r.text[:400]); return r.json()
def at_once(*calls):
    out, gate = [None] * len(calls), threading.Barrier(len(calls))
    def run(i, f): gate.wait(); out[i] = f()
    ts = [threading.Thread(target=run, args=(i, f)) for i, f in enumerate(calls)]; [t.start() for t in ts]; [t.join(60) for t in ts]; return out

@pytest.fixture()
def deal(client, admin, riya, monkeypatch):
    on(client, admin); business(client, admin, riya); monkeypatch.setitem(BASE["features"], "brandCampaigns", True); monkeypatch.setitem(BASE["features"], "partnerships", True)
    with SessionLocal() as db:
        for t in (X.Rating, X.Offer, K.Application, K.Brief): db.execute(delete(t))
        db.execute(delete(M.KV).where(M.KV.ns.in_((X.NS, X.MAY)))); db.commit()
    ok(client.put("/admin/briefs/settings", headers=admin, json={"review": False, "reason": "for the test"}))
    class D: c, a, b, u, u2 = client, admin, riya, login(client, "u4@demo.vibeloop.app"), login(client, "u5@demo.vibeloop.app")
    return D
def opened(x, **k): b = brief(x.c, x.b, **k); ok(x.c.post(f"/briefs/{b['id']}/open", headers=x.b)); return b["id"]
def applied(x, bid, h=None): return ok(x.c.post(f"/briefs/{bid}/apply", headers=h or x.u, json=PITCH))["id"]
def offer(x, aid, h, amount=60000, code=200, what="One reel of 30 seconds", until=None): return ok(x.c.post(f"/applications/{aid}/offers", headers=h, json={"amount": amount, "what": what, "until": until or M.now_ms() + 9 * DAY}), code)
def agree(x, aid, h, n, code=200): return ok(x.c.post(f"/applications/{aid}/agree", headers=h, json={"offer": n}), code)
def see(x, aid, h): return ok(x.c.get(f"/applications/{aid}", headers=h))

def test_off_is_as_before(client, admin, riya, monkeypatch):
    on(client, admin); business(client, admin, riya); assert BASE["features"]["brandCampaigns"] is False; b = brief(client, riya)
    assert "can" not in b and ok(client.post(f"/briefs/{b['id']}/open", headers=riya))["status"] == "open"      # no staff step
    for m, p in (("get", "/briefs/find"), ("get", "/briefs/words"), ("get", f"/briefs/{b['id']}/people"), ("post", f"/briefs/{b['id']}/invite"), ("get", "/me/brief-invites")): assert client.request(m, p, headers=riya, json={} if m == "post" else None).status_code == 404, p

def test_offers_have_numbers_and_the_agreement_never_changes(deal):
    x = deal; bid = opened(x); aid = applied(x, bid); assert {"accept", "reject", "offer"} <= set(see(x, aid, x.b)["can"]) and "agree" not in see(x, aid, x.b)["can"]
    offer(x, aid, x.b, 1, 400); offer(x, aid, x.b, until=1, code=400); assert offer(x, aid, x.b)["offer"]["n"] == 1; agree(x, aid, x.b, 1, 409)      # not one's own
    assert offer(x, aid, x.u, 80000)["offer"] == {**see(x, aid, x.u)["offer"], "n": 2, "by": "creator", "amount": 80000}; agree(x, aid, x.u, 1, 409); agree(x, aid, x.b, 1, 409)      # the old number
    ok(x.c.post(f"/applications/{aid}/accept", headers=x.b, json={}), 409)      # the brief's own fee is no longer the question
    r = agree(x, aid, x.b, 2); assert r["status"] == "accepted" and r["agreement"]["amount"] == 80000 and "800.00" in r["agreement"]["text"] and agree(x, aid, x.b, 2)["agreement"] == r["agreement"]
    offer(x, aid, x.b, code=409); assert see(x, aid, x.u)["agreement"] == r["agreement"]; ok(x.c.get(f"/applications/{aid}", headers=x.u2), 404)

def test_the_agreed_amount_is_what_pay_asks(deal):
    x = deal; aid = applied(x, opened(x)); offer(x, aid, x.b, 70000); agree(x, aid, x.u, 1)
    with SessionLocal() as db: a = db.get(K.Application, aid); assert X.price(a, db.get(K.Brief, a.brief_id)) == 70000

def test_one_place_is_given_once_and_an_offer_changed_at_the_same_moment_is_not_agreed(deal):
    x = deal; bid = opened(x); a, b = applied(x, bid), applied(x, bid, x.u2); offer(x, a, x.b); offer(x, b, x.b)
    r = at_once(lambda: x.c.post(f"/applications/{a}/agree", headers=x.u, json={"offer": 1}), lambda: x.c.post(f"/applications/{b}/agree", headers=x.u2, json={"offer": 1})); assert sorted(i.status_code for i in r) == [200, 409], [i.text for i in r]
    aid = applied(x, opened(x)); offer(x, aid, x.b)
    r = at_once(lambda: x.c.post(f"/applications/{aid}/agree", headers=x.u, json={"offer": 1}), lambda: x.c.post(f"/applications/{aid}/offers", headers=x.b, json={"amount": 10000, "what": "Now three reels", "until": M.now_ms() + DAY}))
    s = see(x, aid, x.u); assert sorted(i.status_code for i in r) == [200, 409] and (s["agreement"]["amount"] == 60000 if s["agreement"] else s["offer"]["n"] == 2)
    aid = applied(x, opened(x)); r = at_once(*[lambda i=i: x.c.post(f"/applications/{aid}/offers", headers=x.u, json={"amount": 20000 + i * 100, "what": "One reel", "until": M.now_ms() + DAY}) for i in range(6)]); assert {i.status_code for i in r} == {200}
    with SessionLocal() as db: assert sorted(db.execute(select(X.Offer.n, X.Offer.amount).where(X.Offer.application_id == aid)).all())[-1][0] == 6 == len({o.amount for o in db.scalars(select(X.Offer).where(X.Offer.application_id == aid))})      # the answer shows the newest offer, so the rows are counted

def test_many_people_apply_at_the_same_moment_and_one_person_once(deal):
    x = deal; bid = opened(x); r = at_once(*[lambda: x.c.post(f"/briefs/{bid}/apply", headers=x.u, json=PITCH)] * 5); assert sorted(i.status_code for i in r) == [200, 409, 409, 409, 409], [i.text for i in r]

def test_invite_only_who_said_yes_and_one_answer_for_all(deal):
    x = deal; bid = opened(x); ask = lambda code=404, **b: ok(x.c.post(f"/briefs/{bid}/invite", headers=x.b, json=b), code); me = ok(x.c.get("/me", headers=x.u))
    said = {ask(handle="nobody_here_1")["detail"], ask(creatorId=me["id"])["detail"]}; assert ok(x.c.get("/me/brief-invites", headers=x.u)) == {"on": False}; ok(x.c.put("/me/brief-invites", headers=x.u, json={"on": True}))
    with SessionLocal() as db: p = dict(db.get(M.User, me["id"]).profile or {}); db.get(M.User, me["id"]).profile = {**p, "teen": True}; db.commit()
    said.add(ask(creatorId=me["id"])["detail"]); assert len(said) == 1
    with SessionLocal() as db: db.get(M.User, me["id"]).profile = p; db.commit()
    r = ask(200, handle=me["handle"], note="We like your reels"); assert r["status"] == "invited" and r["invited"] and ask(200, creatorId=me["id"])["id"] == r["id"]
    assert see(x, r["id"], x.u)["can"] == ["answer"]; offer(x, r["id"], x.b, code=409); ok(x.c.post(f"/applications/{r['id']}/answer", headers=x.b, json={"yes": True}), 409)
    assert ok(x.c.post(f"/applications/{r['id']}/answer", headers=x.u, json={"yes": True}))["status"] == "applied"; offer(x, r["id"], x.b)

def test_blocked_people_never_meet(deal):
    x = deal; bid = opened(x); aid = applied(x, bid); uid, me = (ok(x.c.get("/me", headers=h))["id"] for h in (x.b, x.u))
    with SessionLocal() as db: db.add(M.Edge(user_id=me, target=uid, kind="block", at=M.now_ms())); db.commit()
    try:
        offer(x, aid, x.b, code=404); offer(x, aid, x.u, code=404); assert bid not in str(ok(x.c.get("/briefs/find", headers=x.u))) and aid not in str(ok(x.c.get(f"/briefs/{bid}/people", headers=x.b)))
    finally:
        with SessionLocal() as db: db.execute(delete(M.Edge).where(M.Edge.user_id == me, M.Edge.target == uid, M.Edge.kind == "block")); db.commit()

def test_find_filters_and_pages(deal):
    x = deal; a = opened(x, langs=["ta"], places=["Salem"], budget="under_10k"); b = opened(x); get = lambda q="": [i["id"] for i in ok(x.c.get(f"/briefs/find?{q}", headers=x.u))["items"]]
    assert get() == [b, a] and get("lang=ta&place=salem") == [b, a] and get("lang=hi") == [b] and get("budget=under_10k") == [a] and get("q=chai") == [b, a] and get("kind=reel") == []
    ok(x.c.post("/briefs", headers=x.b, json={"title": "Chai launch reel", "body": "Show our new masala chai in a reel.", "fee": 50000, "deadline": M.now_ms() + DAY, "langs": ["xx"]}), 400)
    with SessionLocal() as db:
        r = db.get(K.Brief, a)
        for i in range(45): db.add(K.Brief(owner_id=r.owner_id, advertiser_id=r.advertiser_id, title=f"Many {i}", body="b" * 20, fee=10000, deadline=r.deadline, status="open", at=r.at - 1))      # all in the same moment
        db.commit()
    seen, after = [], ""
    while True:
        p = ok(x.c.get(f"/briefs/find?after={after}", headers=x.u)); seen += [i["id"] for i in p["items"]]; after = p["next"]
        if not after: break
    assert len(seen) == len(set(seen)) == 47

def test_sponsored_is_always_said_and_both_rate(deal):
    x = deal; aid = applied(x, opened(x)); offer(x, aid, x.b); agree(x, aid, x.u, 1); post = ok(x.c.post("/posts", headers=x.u, json={"kind": "thought", "text": "Loving this chai #ad"}))["id"]
    assert "sponsored" not in ok(x.c.get(f"/posts/{post}", headers=x.u2)); ok(x.c.post(f"/applications/{aid}/deliver", headers=x.u, json={"postId": post}))
    with SessionLocal() as db: db.get(M.Post, post).text = "Loving this chai"; db.commit()      # the words are taken off: the label stays, and the brand can't approve it like that
    assert ok(x.c.get(f"/posts/{post}", headers=x.u2))["sponsored"] is True; ok(x.c.post(f"/applications/{aid}/verify", headers=x.b, json={}), 400)
    with SessionLocal() as db: db.get(M.Post, post).text = "Loving this chai #ad"; db.commit()
    ok(x.c.post(f"/applications/{aid}/rate", headers=x.u, json={"stars": 5}), 409); ok(x.c.post(f"/applications/{aid}/verify", headers=x.b, json={}))
    ok(x.c.post(f"/applications/{aid}/rate", headers=x.u, json={"stars": 2, "words": "Slow answers"})); ok(x.c.post(f"/applications/{aid}/rate", headers=x.u, json={"stars": 5}), 409)
    assert see(x, aid, x.b)["ratings"] == {"mine": None, "theirs": None}; r = ok(x.c.post(f"/applications/{aid}/rate", headers=x.b, json={"stars": 4})); assert r["ratings"]["theirs"]["stars"] == 2 and "rate" not in r["can"]

def test_a_dispute_is_a_ticket_and_stays_private(deal):
    x = deal; aid = applied(x, opened(x)); ask = lambda h, code=200: ok(x.c.post(f"/applications/{aid}/dispute", headers=h, json={"text": "The work was not what we agreed on"}), code); ask(x.b, 409); offer(x, aid, x.b); agree(x, aid, x.u, 1)
    BASE["features"]["brandCampaigns"] = False      # also with the switch off
    r = ask(x.u)["dispute"]; assert r["mine"] and r["code"] and r["state"] == "open"; ask(x.b, 409); o = see(x, aid, x.b)["dispute"]; assert o["code"] is None and not o["mine"] and o["state"] == "open"
    with SessionLocal() as db: t = db.scalar(select(M.Ticket).where(M.Ticket.target_id == aid)); assert t.category == "complaint" and t.target_type == X.KIND

def test_staff_look_first(deal):
    x = deal; ok(x.c.put("/admin/briefs/settings", headers=x.a, json={"review": True, "maxOpen": 1, "reason": "look first"})); ok(x.c.put("/admin/briefs/settings", headers=x.a, json={"maxOpen": 0, "reason": "too small"}), 422); ok(x.c.get("/admin/briefs/settings", headers=x.b), 403)
    b = brief(x.c, x.b)["id"]; assert ok(x.c.post(f"/briefs/{b}/open", headers=x.b))["status"] == "review"; ok(x.c.post(f"/briefs/{b}/apply", headers=x.u, json=PITCH), 409); ok(x.c.get(f"/briefs/{b}", headers=x.u), 404); ok(x.c.post(f"/admin/briefs/{b}/allow", headers=x.b), 403)
    assert ok(x.c.post(f"/admin/briefs/{b}/refuse", headers=x.a, json={"reason": "Say what is paid"}))["status"] == "draft"; ok(x.c.post(f"/briefs/{b}/open", headers=x.b)); assert ok(x.c.post(f"/admin/briefs/{b}/allow", headers=x.a))["status"] == "open"; ok(x.c.post(f"/admin/briefs/{b}/allow", headers=x.a), 409)
    c = brief(x.c, x.b)["id"]; ok(x.c.post(f"/briefs/{c}/open", headers=x.b), 409)

def test_the_campaign_desk_is_the_brand_managers_own(deal):
    """27 Dec: the desk asked for the moderation right, which a Brand Manager hasn't. Now it has a right of its own; moderators keep theirs; the rules stay with config."""
    from tests.test_staff_security import staff
    x = deal; bm, _ = staff(x.c, "u2@demo.vibeloop.app", "brand_manager"); mod, _ = staff(x.c, "u3@demo.vibeloop.app", "moderator"); sup, _ = staff(x.c, "u6@demo.vibeloop.app", "support")
    ok(x.c.put("/admin/briefs/settings", headers=x.a, json={"review": True, "reason": "look first"})); b = brief(x.c, x.b)["id"]; ok(x.c.post(f"/briefs/{b}/open", headers=x.b))
    assert [c["id"] for c in ok(x.c.get("/admin/briefs?status=review", headers=bm))] == [b] and ok(x.c.get("/admin/briefs/settings", headers=bm))["review"] is True
    ok(x.c.put("/admin/briefs/settings", headers=bm, json={"review": False, "reason": "not mine to set"}), 403)
    ok(x.c.post(f"/admin/briefs/{b}/allow", headers=sup, json={"reason": "support reads only"}), 403); assert ok(x.c.get("/admin/briefs", headers=sup))
    assert ok(x.c.post(f"/admin/briefs/{b}/allow", headers=bm, json={"reason": "says what is paid"}))["status"] == "open"
    assert ok(x.c.post(f"/admin/briefs/{b}/remove", headers=mod, json={"reason": "moderators keep the desk"}))["status"] == "removed"
