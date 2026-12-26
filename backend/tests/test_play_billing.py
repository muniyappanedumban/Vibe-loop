"""Google Play payment (playBilling, OFF): the server asks Google about every purchase, books it as an ordinary order, and Google's dates are the plan's dates. Google is played by a stand-in here."""
import base64, json
import pytest
from sqlalchemy import select
from app import models as M, play_billing as P
from app.db import SessionLocal
from app.providers.common import ProviderError
from tests.conftest import login, plans_on
from tests.test_trust_safety import cfg
pytestmark = pytest.mark.usefixtures("dated")

DAY = 86_400_000; TOK = "tok-" + "a" * 40; OFF_ALL = {"playBilling": False, "payments": True, "rji": True, "money": True, "subscriptions": True}
PRODUCTS = {"plan:plan_backstage": {"product": "backstage", "base": "monthly"}, "rji:plus:month": {"product": "raji_plus", "base": "monthly"}}


class Google:
    """What Google would answer. until: days from now."""
    def __init__(self): self.buys, self.bills, self.said_yes, self.stopped, self.back, self.down = {}, {}, [], [], [], False
    def buy(self, tok=TOK, order="GPA.1-1", days=30, state="active", product="backstage", amount=9900, **kw):
        self.buys[tok] = {"state": state, "product": product, "base": "monthly", "until": M.now_ms() + int(days * DAY), "order": order, "auto": state in ("active", "grace"), "test": False, "account": "", "linked": "", "acked": False, **kw}
        if order: self.bills.setdefault(order, {"state": "PROCESSED", "amount": amount, "currency": "INR"})
    def read(self, k, package, tok):
        if self.down: raise ProviderError("down")
        return dict(self.buys[tok]) if tok in self.buys else None
    def order(self, k, package, oid): return self.bills.get(oid)
    def acknowledge(self, k, package, product, tok): self.said_yes.append(tok); self.buys[tok]["acked"] = True
    def voided(self, k, package, since): return list(self.back)
    def stop(self, k, package, tok):
        if self.down: raise ProviderError("down")
        self.stopped.append(tok); self.buys[tok].update(state="cancelled", auto=False)


@pytest.fixture()
def google(client, admin, monkeypatch):
    g = Google()
    for f in ("read", "order", "acknowledge", "voided", "stop"): monkeypatch.setattr(P.GP, f, getattr(g, f))
    monkeypatch.setattr(P, "key", lambda db: {"email": "x@p.iam.gserviceaccount.com", "key": "k", "kid": ""})
    cfg(client, admin, {"features": {"playBilling": True, "payments": True, "rji": True}})      # first: this saves the whole base layer, and the two money switches are then added to it
    r = client.put("/admin/money/settings", json={"money": True, "subscriptions": True, "reason": "test setup"}, headers=admin); assert r.status_code == 200, r.text
    plans_on(client, admin)
    r = client.put("/admin/play", headers=admin, json={"package": "app.loopvib.mobile", "products": PRODUCTS, "reason": "set up for a test"}); assert r.status_code == 200, r.text
    with SessionLocal() as db: db.merge(M.KV(ns="money", key="livePayments", value={"on": True})); db.commit()
    return g

def verify(client, who, tok=TOK): return client.post("/me/play/verify", headers=who, json={"token": tok})
def orders(): 
    with SessionLocal() as db: return [(o.kind, o.ref_id, o.amount, o.status, o.provider_ref, o.test_mode) for o in db.scalars(select(M.Order).where(M.Order.provider == "play").order_by(M.Order.at))]
def sub(client, who): return client.get("/me/subscription", headers=who).json()["subscription"]
def again():
    """The time of the next look has come."""
    with SessionLocal() as db:
        for r in db.scalars(select(M.KV).where(M.KV.ns == P.NS)): r.value = {**r.value, "next": 1}
        db.commit(); return P.look(db)


def test_off_there_is_nothing(client, admin, riya):
    assert client.get("/me/play/plans", headers=riya).status_code == 404 and client.post("/me/play/start", headers=riya, json={"item": "plan:plan_backstage"}).status_code == 404
    assert verify(client, riya).status_code == 404 and client.post("/webhooks/play", json={}).status_code == 404
    d = client.get("/admin/play", headers=admin).json(); assert d["on"] is False and len(d["missing"]) == 3 and d["serviceAccount"] is None
    assert client.get("/admin/play", headers=riya).status_code == 403 and client.get("/admin/money/billing-rules", headers=admin).json()["storeBillingBuilt"] is False


def test_a_purchase_becomes_one_paid_order_and_the_plan_has_googles_end(client, admin, riya, google):
    assert [i["item"] for i in client.get("/me/play/plans", headers=riya).json()["items"]] == list(PRODUCTS)
    s = client.post("/me/play/start", headers=riya, json={"item": "plan:plan_backstage"}).json(); assert s["product"] == "backstage" and len(s["account"]) == 40 and "riya" not in s["account"]
    google.buy(days=31, amount=10900, account=s["account"])
    r = verify(client, riya).json(); assert r["open"] and r["until"] == google.buys[TOK]["until"] and google.said_yes == [TOK]
    assert verify(client, riya).status_code == 200 and orders() == [("subscription", "plan_backstage", 10900, "paid", "GPA.1-1", False)]      # Google's amount, once
    m = sub(client, riya); assert m["status"] == "active" and m["renewsAt"] == r["until"] and m["via"] == "play" and "sku=backstage" in m["manageUrl"] and m["renewal"] is None and m["renewsItself"]
    for path, body in (("cancel", None), ("resume", None), ("renew", {}), ("change", {"planId": "plan_creator_pro"})):
        x = client.post(f"/me/subscription/{path}", headers=riya, json=body); assert x.status_code == 409 and "Google Play" in x.json()["detail"], path
    x = client.post("/money/subscribe", headers=riya, json={"planId": "plan_creator_pro"}); assert x.status_code == 409 and "Google Play" in x.json()["detail"]      # nobody pays twice
    assert client.post("/me/play/start", headers=riya, json={"item": "plan:plan_backstage"}).status_code == 409
    with SessionLocal() as db: oid = db.scalar(select(M.Order.id).where(M.Order.provider == "play")); sid = m["id"]
    assert "Play Console" in client.post("/admin/money/refunds", headers=admin, json={"orderId": oid, "reason": "asked for it"}).json()["detail"]
    assert client.post(f"/admin/subscriptions/{sid}/action", headers=admin, json={"action": "cancel_now", "reason": "staff try"}).status_code == 409


def test_google_renews_and_a_missed_period_is_booked_too(client, riya, google):
    google.buy(days=1); verify(client, riya); first = sub(client, riya)["id"]
    google.buy(order="GPA.1-1..0", days=31); assert again()["failed"] == 0
    google.bills["GPA.1-1..1"] = {"state": "PROCESSED", "amount": 9900, "currency": "INR"}
    google.buy(order="GPA.1-1..2", days=91); assert again()["failed"] == 0      # the server was away for one whole period
    assert [o[4] for o in orders()] == ["GPA.1-1", "GPA.1-1..0", "GPA.1-1..1", "GPA.1-1..2"] and all(o[3] == "paid" for o in orders())
    s = sub(client, riya); assert s["id"] == first and s["renewsAt"] == google.buys[TOK]["until"]


def test_nobody_is_asked_to_pay_and_only_a_long_silence_ends_it(client, riya, google):
    from app.routes_subs import advance_all, current_sub
    google.buy(days=1); verify(client, riya)
    def notices():
        with SessionLocal() as db: return [n.title for n in db.scalars(select(M.Notice).where(M.Notice.user_id == "usr_riya", M.Notice.kind == "subscription"))]
    def end(ms):
        with SessionLocal() as db: current_sub(db, "usr_riya").renews_at = M.now_ms() + ms; db.commit(); advance_all(db)
    was = notices(); end(DAY // 2); end(-DAY // 2); assert notices() == was and sub(client, riya)["status"] == "active"
    end(-DAY - 60_000); assert sub(client, riya) is None and notices() == was


def test_stopped_held_and_paid_again(client, riya, google):
    google.buy(days=10); verify(client, riya)
    google.buys[TOK].update(state="cancelled", auto=False); again(); s = sub(client, riya); assert s["status"] == "active" and s["cancelAtPeriodEnd"] and not s["renewsItself"]
    google.buys[TOK].update(state="active", auto=True); again(); assert sub(client, riya)["cancelAtPeriodEnd"] is False
    google.buys[TOK].update(state="hold", until=M.now_ms() - 1000); again(); assert sub(client, riya) is None and client.get("/me/play/plans", headers=riya).json()["mine"][0]["state"] == "hold"
    google.buy(order="GPA.1-1..0", days=30, acked=True); again(); assert sub(client, riya)["status"] == "active" and len(orders()) == 2
    kept = google.buys.pop(TOK); assert again()["failed"] == 1 and sub(client, riya)["status"] == "active"      # "unknown" while it runs is a wrong setting of ours, never the end of a plan
    google.buys[TOK] = {**kept, "state": "expired", "until": M.now_ms() - 3 * DAY}; again(); assert sub(client, riya) is None and client.get("/me/play/plans", headers=riya).json()["mine"] == []
    del google.buys[TOK]; assert again()["failed"] == 0      # Google forgets it 60 days after the end


def test_a_purchase_belongs_to_one_account(client, riya, google):
    other = login(client, "u2@demo.vibeloop.app")
    a = client.post("/me/play/start", headers=other, json={"item": "plan:plan_backstage"}).json()["account"]
    google.buy(account=a); r = verify(client, riya); assert r.status_code == 409 and "another LoopVib account" in r.json()["detail"] and orders() == []
    assert verify(client, other).status_code == 200 and verify(client, riya).status_code == 409 and len(orders()) == 1
    assert verify(client, riya, "never-seen-" + "b" * 30).status_code == 404


def test_the_owners_live_lock_holds_and_test_purchases_need_a_yes(client, admin, riya, google):
    with SessionLocal() as db: db.merge(M.KV(ns="money", key="livePayments", value={"on": False})); db.commit()
    assert "aren't open" in client.post("/me/play/start", headers=riya, json={"item": "plan:plan_backstage"}).json()["detail"] and client.get("/me/play/plans", headers=riya).json()["items"] == []
    google.buy(); r = verify(client, riya); assert r.status_code == 409 and "gives the money back" in r.json()["detail"] and google.said_yes == [] and orders() == []
    google.buy(test=True); assert verify(client, riya).status_code == 403
    client.put("/admin/play", headers=admin, json={"testers": True, "reason": "our own testers"})
    assert verify(client, riya).status_code == 200 and orders()[0][5] is True      # a test order: never counted as money


def test_waiting_for_the_bank_opens_nothing_yet(client, riya, google):
    google.buy(state="pending", order="", until=0); r = verify(client, riya).json(); assert r["open"] is False and "waiting" in r["message"] and sub(client, riya) is None and google.said_yes == []
    google.buy(); google.bills["GPA.1-1"]["state"] = "PENDING"; again(); assert sub(client, riya) is None and google.said_yes == []
    google.bills["GPA.1-1"]["state"] = "PROCESSED"; again(); assert sub(client, riya)["status"] == "active" and google.said_yes == [TOK]


def test_bought_again_the_same_plan_goes_on_and_a_late_message_ends_nothing(client, riya, google):
    google.buy(days=5); verify(client, riya); first = sub(client, riya)["id"]
    google.buys[TOK].update(state="cancelled", auto=False); again(); new = "tok-" + "n" * 40
    google.buy(tok=new, order="GPA.9-9", days=30, linked=TOK); assert verify(client, riya, new).json()["open"]
    s = sub(client, riya); assert s["id"] == first and s["renewsAt"] == google.buys[new]["until"] and s["cancelAtPeriodEnd"] is False and len(orders()) == 2
    google.buys[TOK].update(state="expired", until=M.now_ms() - 1000)
    with SessionLocal() as db: P.settle(db, "usr_riya", TOK, "late message")
    assert sub(client, riya)["status"] == "active" and len(client.get("/me/play/plans", headers=riya).json()["mine"]) == 1


def test_an_old_raji_purchase_never_closes_the_new_one(client, riya, google):
    google.buy(product="raji_plus", amount=19900, days=1); verify(client, riya)
    google.buys[TOK].update(state="expired", until=M.now_ms() - 1000); again(); assert client.get("/rji/plans", headers=riya).json()["mine"]["tier"] == "free"
    new = "tok-" + "n" * 40; google.buy(tok=new, product="raji_plus", order="GPA.9-9", amount=19900); assert verify(client, riya, new).json()["open"]
    with SessionLocal() as db: P.settle(db, "usr_riya", TOK, "late message")
    assert client.get("/rji/plans", headers=riya).json()["mine"]["tier"] == "plus"


def test_a_first_time_that_costs_nothing(client, riya, google):
    google.buy(amount=0); assert verify(client, riya).json()["open"] and orders()[0][2:4] == (0, "paid") and sub(client, riya)["status"] == "active"
    google.back = [{"order": "GPA.1-1", "why": "refund"}]
    with SessionLocal() as db: P.sweep_back(db)
    assert orders()[0][3] == "refunded"


def test_only_rupees_and_only_plans_we_know(client, riya, google):
    google.buy(product="something_else"); assert verify(client, riya).status_code == 409
    google.buy(order="GPA.2"); google.bills["GPA.2"]["currency"] = "USD"; assert "rupees" in verify(client, riya).json()["detail"]
    assert orders() == [] and google.said_yes == [] and sub(client, riya) is None


def test_money_that_went_back_ends_the_plan_for_good(client, riya, google):
    google.buy(); verify(client, riya); google.back = [{"order": "GPA.1-1", "why": "chargeback"}, {"order": "GPA.nobody", "why": "refund"}]
    with SessionLocal() as db: assert P.sweep_back(db) == 1 and P.sweep_back(db) == 0
    assert orders()[0][3] == "refunded" and sub(client, riya) is None
    again(); assert sub(client, riya) is None      # Google's dates alone don't open it again
    from app import models_recon as R
    with SessionLocal() as db: x = db.scalars(select(R.Refund)).all(); assert len(x) == 1 and x[0].status == "processed" and x[0].amount == 9900


def test_a_raji_plan(client, riya, google):
    google.buy(product="raji_plus", amount=19900, days=30); assert verify(client, riya).json()["open"]
    mine = client.get("/rji/plans", headers=riya).json()["mine"]; assert mine["tier"] == "plus" and mine["paid"]["endsAt"] == google.buys[TOK]["until"] and mine["via"] == "play" and mine["renewsItself"]
    assert client.post("/rji/cancel", headers=riya).status_code == 409 and client.post("/rji/subscribe", headers=riya, json={"tier": "pro"}).status_code == 409
    google.buy(product="raji_plus", order="GPA.1-1..0", days=60, amount=19900); again(); mine = client.get("/rji/plans", headers=riya).json()["mine"]; assert mine["paid"]["endsAt"] == google.buys[TOK]["until"] and len(orders()) == 2
    google.buys[TOK].update(state="hold", until=M.now_ms() - 5); again(); assert client.get("/rji/plans", headers=riya).json()["mine"]["tier"] == "free"


def test_googles_own_message(client, admin, riya, google, monkeypatch):
    from fastapi import HTTPException
    def msg(**kw): return {"message": {"data": base64.b64encode(json.dumps({"packageName": "app.loopvib.mobile", **kw}).encode()).decode()}}
    note = msg(subscriptionNotification={"notificationType": 4, "purchaseToken": TOK}); H = {"Authorization": "Bearer good"}
    assert client.post("/webhooks/play", json=note).status_code == 404      # not set up
    client.put("/admin/play", headers=admin, json={"push": {"audience": "https://api.example/webhooks/play", "email": "push@p.iam.gserviceaccount.com"}, "reason": "messages"})
    def signed(tok, aud):
        if tok != "good": raise HTTPException(401, "no")
        assert aud == ["https://api.example/webhooks/play"]; return {"email": "push@p.iam.gserviceaccount.com"}
    monkeypatch.setattr("app.google_signin.verify", signed)
    assert client.post("/webhooks/play", json=note).status_code == 401 and client.post("/webhooks/play", json={"message": {"data": "!"}}, headers=H).status_code == 400
    a = client.post("/me/play/start", headers=riya, json={"item": "plan:plan_backstage"}).json()["account"]
    google.buy(account=a); assert client.post("/webhooks/play", json=note, headers=H).json() == {"ok": True} and sub(client, riya)["status"] == "active"      # the app never told us: Google did
    google.down = True; assert client.post("/webhooks/play", json=note, headers=H).status_code == 503; google.down = False      # Google sends it again
    google.back = [{"order": "GPA.1-1", "why": "refund"}]; assert client.post("/webhooks/play", json=msg(voidedPurchaseNotification={"orderId": "GPA.1-1"}), headers=H).json()["back"] == 1 and sub(client, riya) is None
    assert client.post("/webhooks/play", json=msg(subscriptionNotification={"purchaseToken": "x" * 40}, packageName="another.app"), headers=H).json()["ignored"]


def test_google_is_down_nothing_is_lost(client, riya, google):
    google.buy(); google.down = True; r = verify(client, riya); assert r.status_code == 503 and "safe" in r.json()["detail"] and orders() == []
    google.down = False; assert verify(client, riya).status_code == 200
    google.down = True; assert again() == {"asked": 0, "failed": 1} and sub(client, riya)["status"] == "active"


def test_whoever_deletes_the_account_isnt_charged_again(client, riya, google):
    from app.money_settled import unsettled
    from app.routes_subs import current_sub, life
    def look():
        with SessionLocal() as db: return P.look(db)
    def seen():
        with SessionLocal() as db: s = current_sub(db, "usr_riya"); return s.status, life(db, s).cancel_at_period_end, [r.split(":")[0] for r in unsettled(db, "usr_riya")]
    google.buy(days=20); verify(client, riya); assert look() == {"asked": 0, "failed": 0} and seen() == ("active", False, ["play"])
    r = client.post("/me/delete", headers=riya, json={"confirm": client.get("/me", headers=riya).json()["handle"]}).json(); assert "Google Play plan" in r["waits"], r
    google.down = True; assert look() == {"asked": 0, "failed": 1} and seen()[2] == ["play"]      # Google doesn't answer: the account isn't erased yet
    google.down = False; assert look()["asked"] == 1 and google.stopped == [TOK] and seen() == ("active", True, [])      # the paid time stays, and nothing holds the erasure any more
    assert look() == {"asked": 0, "failed": 0}      # once is enough
    with SessionLocal() as db: assert "Google Play won't charge you again" in db.scalar(select(M.Notice.body).where(M.Notice.user_id == "usr_riya", M.Notice.kind == "subscription").order_by(M.Notice.at.desc()))
    google.buys[TOK].update(state="active", auto=True); again(); assert google.stopped == [TOK, TOK]      # turned on again there while the account is still being deleted


def test_a_plan_paid_here_isnt_bought_there_as_well(client, riya, google):
    with SessionLocal() as db: db.add(M.Subscription(user_id="usr_riya", plan_id="plan_creator_pro", status="active", renews_at=M.now_ms() + 20 * DAY, order_id="ord_x")); db.commit()
    assert client.post("/me/play/start", headers=riya, json={"item": "plan:plan_backstage"}).status_code == 409
    google.buy(); assert verify(client, riya).status_code == 409 and google.said_yes == [] and orders() == []


def test_the_store_rule_is_for_the_store_app_only(client, admin, riya, google):
    client.put("/admin/money/billing-rules", headers=admin, json={"enabled": True, "rules": {"subscription": "store"}, "reason": "store app rule"})
    assert client.get("/admin/money/billing-rules", headers=admin).json()["storeBillingBuilt"] is True
    x = client.post("/money/subscribe", headers={**riya, "x-app-channel": "play"}, json={"planId": "plan_backstage"}); assert x.status_code == 409 and "Google Play" in x.json()["detail"]
    x = client.post("/money/subscribe", headers=riya, json={"planId": "plan_backstage"}); assert "Google Play" not in x.text      # our own app file and the website pay directly
    cfg(client, admin, {"features": OFF_ALL}); x = client.post("/money/subscribe", headers=riya, json={"planId": "plan_backstage"}); assert x.status_code == 409 and "isn't available in the app yet" in x.json()["detail"]


def test_off_again_running_plans_are_still_looked_after(client, admin, riya, google):
    google.buy(days=1); verify(client, riya); cfg(client, admin, {"features": OFF_ALL})
    assert client.post("/me/play/start", headers=riya, json={"item": "plan:plan_backstage"}).status_code == 404 and len(client.get("/me/play/plans", headers=riya).json()["mine"]) == 1
    google.buy(order="GPA.1-1..0", days=31); again(); assert sub(client, riya)["renewsAt"] == google.buys[TOK]["until"] and len(orders()) == 2


def test_staff_set_it_up_and_the_key_is_never_shown(client, admin, riya):
    put = lambda body: client.put("/admin/play", headers=admin, json={**body, "reason": "set up"})      # noqa: E731
    assert client.put("/admin/play", headers=riya, json={"testers": True, "reason": "no"}).status_code == 403
    assert put({"package": "not a package"}).status_code == 400 and put({"products": {"plan:nope": {"product": "a", "base": "b"}}}).status_code == 400 and put({"products": {"rji:plus:month": {"product": "BAD", "base": "b"}}}).status_code == 400
    assert put({"products": {"rji:plus:month": {"product": "a", "base": "b"}, "rji:pro:month": {"product": "a", "base": "b"}}}).status_code == 400
    assert client.put("/admin/play/key", headers=admin, json={"serviceAccount": "{}", "reason": "wrong file"}).status_code == 400
    from tests.test_play_client import account_file
    text = account_file(); r = client.put("/admin/play/key", headers=admin, json={"serviceAccount": text, "reason": "the real file"}); assert r.status_code == 200 and r.json()["serviceAccount"] == "play@loop.iam.gserviceaccount.com" and "PRIVATE" not in r.text
    with SessionLocal() as db: v = str(db.get(M.KV, ("integrations", "googlePlay")).value); assert "PRIVATE" not in v and "enc:" in v
    assert client.post("/admin/play/check", headers=admin).json()["ok"] is False      # no package yet: Google isn't asked
