"""Every place that asks for a second person is really called once, with the allowed case: a wrong argument there is a crash only when the line runs."""
import ast, inspect, pathlib
import pytest
import app
from app import makerchecker as MC
from app.db import SessionLocal
from tests.test_ad_creatives import fake_provider  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")   # payouts are for known adults (39 sweep); the seed people have no date

def _calls():
    for p in pathlib.Path(app.__file__).parent.rglob("*.py"):
        for n in ast.walk(ast.parse(p.read_text())):
            f = getattr(n, "func", None)
            if isinstance(n, ast.Call) and ((isinstance(f, ast.Attribute) and f.attr == "gate" and getattr(f.value, "id", "") in ("MC", "_MC", "makerchecker")) or (p.name == "makerchecker.py" and getattr(f, "id", "") == "gate")): yield p.name, n
def test_every_call_binds_to_the_signature():
    found = list(_calls()); assert len(found) >= 12
    for f, n in found:
        try: inspect.signature(MC.gate).bind(*[0] * len(n.args), **{k.arg: 0 for k in n.keywords})
        except TypeError as e: raise AssertionError(f"{f}:{n.lineno} {e}")
TARGETS = {n.args[3].value for _, n in _calls() if len(n.args) > 3 and isinstance(n.args[3], ast.Constant)}

@pytest.fixture()
def asked(monkeypatch):
    out, real = [], MC.gate
    def spy(db, who, action, target, *a, **k): out.append(target); return real(db, who, action, target, *a, **k)
    monkeypatch.setattr(MC, "gate", spy); return out

def _the_shop(client, admin, monkeypatch):
    """The shop's money desks and the company's account (16 Dec): fees, banner prices, money back to a wallet, money that went out."""
    from app import legal_settings as LS, models as M, models_shop as S, shop_pay as SP
    from app.cache import cache; from app.config_resolver import BASE
    from app.models_shop_drivers import ShopJob
    for k in ("shop", "shopWallet", "shopDrivers", "shopSettle", "cancelRules", "lift", "rideFares"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); monkeypatch.setattr(LS, "business_name", lambda db: "Gate Calls Pvt Ltd")
    r = client.put("/admin/company/account", headers=admin, json={"holder": "Gate Calls Pvt Ltd", "bank": "Sample Bank", "number": "998877665544", "again": "998877665544", "ifsc": "ABCD0123456", "reason": "gate calls"}); assert r.status_code == 202, r.text      # always a second person
    with SessionLocal() as db:
        s = S.ShopStore(owner_id="usr_riya", name="Gate store", kind="grocery", state="open", state_code="TN"); db.add(s); db.flush(); o = S.ShopOrder(number="LV-gate", buyer_id="u4", key="gate", way="loopvib", total=100, pay_way="cash", pay_state="none"); db.add(o); db.flush()
        p = S.ShopOrderPart(order_id=o.id, store_id=s.id, seller_id="usr_riya", state="delivered", service="quick", total=100, state_at=1); db.add(p); db.flush()
        x = S.ShopSettlement(part_id=p.id, store_id=s.id, amount=100, state="ready", sums={}); j = ShopJob(order_ref=p.id, work="stores", store_id=s.id, driver_id="u3", state="delivered", pay_paise=500, cash_taken=100, over_at=1); db.add_all([x, j, M.KV(ns=SP.BACK, key=p.id, value={"refunds": [{"key": "gate", "gross": 50, "tax": 0, "why": "gate calls", "at": 1, "state": "by hand"}]})]); SP.take(db, "u3", "driver", "penalty", 500, 0, "penalty:gate", "gate calls", "usr_admin", "gate"); db.merge(M.User(id="usr_gatewallet", handle="@gatewallet", name="Gate", email="gatewallet@example.com", password_hash="!")); db.flush(); SP.put(db, "usr_gatewallet", "driver", "add", 300, "gate"); SP.leave(db, "usr_gatewallet", "driver", "usr_gatewallet"); db.commit(); sid, pid, gone = s.id, p.id, [(M.KV, (SP.BACK, p.id)), (ShopJob, j.id), (S.ShopSettlement, x.id), (S.ShopOrderPart, p.id), (S.ShopOrder, o.id), (S.ShopStore, s.id)]
        line = SP.wallet(db, "u3", "driver")[-1]["key"]
    try:
        for desk, rid, action, v in (("fees", "new", "add", {"kind": "checking", "amount": 5000}), ("banner-prices", "new", "add", {"unit": "day", "amount": 10000}), ("wallets", "driver:u3", "back", {"line": line, "amount": 100}), ("wallets", "driver:usr_gatewallet", "sent", {"ref": "UTR-GATE"}), ("to-stores", sid, "sent", {"ref": "UTR-GATE"}), ("to-stores", sid, "back", {"ref": "UTR-GATE"}), ("to-stores", sid, "fix", {"way": "more", "amount": 100}), ("to-drivers", "u3", "sent", {"ref": "UTR-GATE"}), ("to-drivers", "u3", "cash", {"ref": "SLIP-GATE", "amount": 100}),
                                     ("cash-back", pid, "paid", {"which": "gate", "amount": 50, "by": "loopvib", "how": "cash", "day": SP.PA.dt.datetime.now(SP.PA.IST).date().isoformat()}), ("lift-prices", "bike|TN", "price", {"start": 1000, "least": 100, "most": 900}), ("lift-prices", "bike|TN", "same", {}), ("ride-fares", "bike|TN", "price", {"floor": 5000}), ("ride-fares", "bike|TN", "same", {}), ("cancel-rules", "new", "add", {"kind": "food", "place": "IN", "backBps": 5000}), ("cancel-rules", "food~IN", "end", {})):
            r = client.post(f"/admin/shop/desks/{desk}/{rid}", headers=admin, json={"action": action, "reason": "gate calls", "values": v}); assert r.status_code in (200, 202), (desk, r.text)
    finally:
        with SessionLocal() as db:
            for t, i in gone: db.delete(db.get(t, i)); db.flush()
            for r in db.query(S.ShopFeeRule): r.until_at = 1
            db.commit()

def test_every_route_behind_it_works_when_no_second_person_is_needed(client, admin, riya, asked, monkeypatch):
    from app import sandbox
    from app import models_ads as A
    from tests.test_ledger import money_on, _order, _pay
    from tests.test_payouts_kyc import KYC, approve, request_payout, setup
    def ok(r): assert r.status_code == 200, r.text; return r.json()
    P = lambda u, b=None: ok(client.post(u, json=b, headers=admin))  # noqa: E731
    U = lambda u, b: ok(client.put(u, json=b, headers=admin))  # noqa: E731
    money_on(client, admin); P("/admin/commission/defaults"); U("/admin/approvals/settings", {"expiryHours": 48})
    P("/admin/commission/rules/" + P("/admin/commission/rules", {"scope": "global", "creatorSharePct": 70})["id"] + "/end")
    P("/admin/ledger/adjustments", {"creatorId": "usr_riya", "amount": 100, "reason": "test", "idempotencyKey": "gate-calls-1"})
    U("/admin/rights/settings", {"strikeLimit": 20}); U("/admin/promotions/settings", {"nonSkippable": True}); P("/admin/promotions/kill"); P("/admin/promotions/unkill"); U("/admin/gst/settings", {"enabled": False})
    from app.config_resolver import BASE as _B; from app.cache import cache as _c; monkeypatch.setitem(_B["features"], "taxRules", True); _c.clear(); U("/admin/finance/tax-rules", {"tdsBps": 100, "reason": "gate calls"})
    with SessionLocal() as db: x = A.Advertiser(owner_id="u3", business_name="B", email="a@b.co", category="food", status="verified"); db.add(x); db.commit(); aid = x.id
    U(f"/admin/advertisers/{aid}/credit", {"creditLimit": 1000, "reason": "test"})
    with SessionLocal() as db: x = A.Campaign(advertiser_id=aid, name="Gate", budget=1000, start_at=1, end_at=2, spent=500); db.add(x); db.commit(); cmp = x.id
    P(f"/admin/campaigns/{cmp}/refund", {"amount": 100, "reason": "test", "idempotencyKey": "gate-calls-ad"})
    from app import disputes as D
    od = _order(amount=10000); _pay(od)
    with SessionLocal() as db: i = D.open_dispute(db, "razorpay", "gate_1", od, 100, "", "t")["id"]; cid = D._creator(db, D._get(db, i).value); db.commit()
    assert client.post("/admin/ledger/holds", json={"creatorId": cid, "hold": False, "reason": "test"}, headers=admin).status_code == 202   # always a second person
    P(f"/admin/money/disputes/{i}/resolve", {"outcome": "won", "note": "test"})
    o = _order(amount=10000); _pay(o); P("/admin/money/refunds", {"orderId": o, "reason": "test"})
    from app import routes_recon as RC
    with SessionLocal() as db: x = RC.R.Refund(order_id=o, amount=100, status="processing", requested_by="t"); db.add(x); db.commit(); rid = x.id
    monkeypatch.setattr(RC, "_clearly_failed", lambda db, rid: None); assert client.put(f"/admin/money/refunds/{rid}", json={"status": "failed"}, headers=admin).status_code == 202   # always a second person
    setup(client, admin); client.put("/me/kyc", json=KYC, headers=riya); client.post("/admin/kyc/usr_riya", json={"status": "verified"}, headers=admin)
    pid = request_payout(client, riya).json()["id"]; approve(client, admin, pid); P(f"/admin/payouts/{pid}/paid", {"reference": "UTR1"}); P(f"/admin/payouts/{pid}/failed", {"reason": "bounced"})
    ps = request_payout(client, riya).json()["id"]; approve(client, admin, ps); monkeypatch.setattr(sandbox, "SANDBOX_MONEY", True); ok(client.post(f"/admin/payouts/{ps}/send", json={"provider": "sandbox"}, headers=admin))
    from tests.test_makerchecker import finance_staff
    def super_staff():      # staff with every right who is not the owner
        from tests.conftest import login; from app import models as UM
        with SessionLocal() as db: x = db.get(UM.User, "u6"); x.role = "super_admin"; db.commit(); email = x.email
        return login(client, email)
    def approvals_off():      # turning approvals OFF is itself loosening: it waits for a second person (makerchecker.settings), so approve it
        r = client.put("/admin/approvals/settings", json={"enabled": False}, headers=admin)
        if r.status_code == 202: assert client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", json={"note": "gate calls"}, headers=finance_staff(client)).status_code == 200
        assert client.get("/admin/approvals/settings", headers=admin).json()["enabled"] is False
    client.put("/admin/approvals/settings", json={"enabled": True}, headers=admin); approvals_off()
    # money settings, fee-switch resume, Ads Manager price-book switch, plans and the price book (ask once each; those that always wait answer 202)
    client.put("/admin/approvals/settings", json={"enabled": True}, headers=admin); from tests.test_makerchecker import finance_staff
    fin = finance_staff(client); client.put("/admin/money/settings", json={"feePercent": 9}, headers=fin)
    client.put("/admin/kv/kill/payouts", json={"on": True}, headers=admin); client.put("/admin/kv/kill/payouts", json={"on": False}, headers=admin)
    approvals_off()
    assert client.put("/admin/ads/policy", json={"usePriceBook": True}, headers=admin).status_code == 202   # ON always waits
    sup = super_staff()      # owner decision 50 (MC.stop_off): the OWNER may loosen alone; anybody else waits for a second person
    for above, code in ((100_000, 200), (50_000, 200), (200_000, 202), (None, 202)): assert client.put("/admin/ad-review/settings", json={"secondApprovalAbove": above}, headers=sup).status_code == code   # looser waits (not for the owner)
    from app.db import SessionLocal as _S; from app import models as _M      # the two-approval limit back to off (6c61fbce9 called a helper it never added)
    with _S() as _db: _db.query(_M.KV).filter(_M.KV.ns == "adreview", _M.KV.key == "_settings").delete(); _db.commit()
    assert client.put("/admin/earn/settings", headers=admin, json={"tierMin": 2000}).status_code == 202   # membership price limits: always a second person (vibeloop8, 3 Dec)
    doctor = lambda v: {"professions": {"doctor": {"label": "Doctor", "enabled": True, "items": {"selfie": v}}}}; U("/admin/trust/rules", doctor("optional")); assert client.put("/admin/trust/rules", headers=admin, json=doctor("needed")).status_code == 200   # "Needed" waits only while approvals are ON (378ea65ff, trust.put_rules: MC.gate without always); they are off here, for anybody  # noqa: E731, E702
    assert client.put("/admin/trust/rules", headers=admin, json={"docFileKeepDays": 20}).status_code == 202   # R123 retention: always a second person (vibeloop8, CE 4 Dec)
    U("/admin/ad-review/settings", {"secondApprovalAbove": 100}); assert client.put("/admin/ad-review/settings", json={"secondApprovalAbove": None}, headers=super_staff()).status_code == 202   # fewer second looks at ads: a second person (the owner alone may)
    ps = client.get("/admin/money/plans", headers=admin).json(); p0 = ps[0]
    client.put("/admin/money/plans", headers=admin, json=[{**{k: p[k] for k in ("id", "name", "perks", "period", "prices", "sort")}, "active": True,
                                                            "prices": {c: v + 100 for c, v in p["prices"].items()} if p is p0 else p["prices"]} for p in ps])
    client.put(f"/admin/money/plans/{p0['id']}/meta", headers=admin, json={"trialDays": 9})
    from app.config_resolver import BASE as _B; from app.cache import cache as _c; import datetime as _dt      # 27 Dec: the agreed price of a plan, a change of prices by day, pay in parts
    for k in ("planAgreed", "ruleChanges", "payParts"): monkeypatch.setitem(_B["features"], k, True)
    _c.clear(); assert client.put(f"/admin/money/plan-moves/{p0['id']}", headers=admin, json={"day": (_dt.date.today() + _dt.timedelta(days=60)).isoformat(), "reason": "gate calls"}).status_code == 202
    x = client.post("/admin/rule-changes", headers=admin, json={"kind": "plans", "values": {f"{p0['id']}.price": 12300}, "reason": "gate calls"}); assert x.status_code == 200, x.text; assert client.post(f"/admin/rule-changes/{x.json()['items'][0]['id']}/ask", headers=admin).status_code == 202
    assert client.put("/admin/money/parts/subscription", headers=admin, json={"on": True, "least": 5000, "count": 3, "first": 40, "days": 30, "wait": 5, "reason": "gate calls"}).status_code == 202
    from app.models import now_ms
    # staff sweep, 4 Dec: weaker checks, free plan days and what reaches many people (none waits while approvals are off)
    from app import models as M
    with SessionLocal() as db: db.add(M.Subscription(id="sub_gate", user_id="u1", plan_id=p0["id"], renews_at=now_ms() + 86_400_000, order_id="ord_gate")); db.commit()
    assert client.post("/admin/subscriptions/sub_gate/action", headers=admin, json={"action": "extend", "days": 5, "reason": "gate calls"}).status_code == 200      # decided rule (vibeloop4): extending a plan waits for a second person only while approvals are on; they are off here      # extending a paid plan now always waits for a second person (subs.extend)
    U("/admin/earn/settings", {"requireApproval": False}); U("/admin/kyc/settings", {"required": False}); U("/admin/risk/settings", {"autoHoldOnHigh": False})
    P("/admin/announcements", {"title": "Gate", "body": "gate calls", "audience": "staff"})
    U(f"/admin/announcements/{P('/admin/announcements/gated', {'title': 'Gate', 'body': 'gate calls'})['id']}/rules", {"active": True})
    U("/admin/ads", [{"title": "Gate", "url": "https://a.example/x", "sponsor": "Gate"}])
    from app import journal as J; import datetime as _dt; monkeypatch.setitem(_B["features"], "taxHanded", True); _c.clear()
    with SessionLocal() as db: J.post(db, "platform_sale", [("gateway_clearing", None, 11800), ("revenue_subscription", None, -10000), ("tax_payable", None, -1800)], idem="gate:sale"); db.commit()
    P("/admin/finance/tax-handed", {"kind": "gst", "amount": 1800, "day": str(_dt.datetime.now(_dt.timezone(_dt.timedelta(hours=5, minutes=30))).date()), "reference": "GATE0001", "reason": "gate calls"})
    promo = P("/admin/promos", {"title": "Gate", "placement": ["feed"], "target": {"global": True}})["id"]; ok(client.patch(f"/admin/promos/{promo}", json={"title": "Gate 2"}, headers=admin))
    brand = P("/admin/brands", {"name": "Gate brand", "ownership": "own"})["id"]; drop = P(f"/admin/brands/{brand}/drops", {"title": "Gate drop"})["id"]; U(f"/admin/brands/{brand}/drops/{drop}", {"title": "Gate drop 2"})
    assert client.post("/admin/money/coupons", headers=admin, json={"code": "GATE1", "percent": 5, "startAt": now_ms(), "endAt": now_ms() + 86_400_000, "reason": "gate calls"}).status_code == 202   # always a second person
    from tests.test_admin_roles import as_role
    code = "jobs.individual_job_posting"; two = as_role(client, "finance_approver")
    client.put("/admin/prices/ranges/pro.consultation", json={"min": 50000, "max": 100000, "note": "gate calls"}, headers=admin)
    r = client.post(f"/admin/prices/{code}/rules", json={"price": 1500, "note": "gate calls"}, headers=admin)
    rule = client.post(f"/admin/prices/rule-requests/{r.json()['request']['id']}/approve", headers=two, json={}).json()["result"]
    client.delete(f"/admin/prices/{code}/rules/{rule['id']}", headers=admin)
    client.put(f"/admin/prices/{code}", headers=admin, json={"price": 700}); r = client.post("/admin/prices/publish", headers=admin, json={"note": "gate calls"})
    assert client.post(f"/admin/prices/rule-requests/{r.json()['request']['id']}/approve", headers=two, json={}).json()["status"] == "executed"
    assert client.post("/admin/prices/rollback", headers=admin, json={"version": 1}).status_code == 202
    assert client.put("/admin/legal", json={"businessName": "Gate Calls Pvt Ltd"}, headers=admin).status_code == 202   # R111a: the registered name always waits for a second person
    U("/admin/money/methods", {"card": False}); assert client.put("/admin/money/methods", json={"card": True}, headers=super_staff()).status_code == 202      # wider; approvals are still on here: switching them off waits for a second person too
    from app import config; from app.cache import cache; from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "wallet", True); cache.clear()
    r = client.post("/admin/wallet/usr_riya/adjust", headers=admin, json={"kind": "credit", "amount": 501, "reason": "gate calls", "idemKey": "gate-calls-wallet"}); cache.clear()
    assert r.status_code == 202, r.text      # over the limit: always a second person
    client.post("/admin/service-credits/usr_riya/adjust", headers=admin, json={"amount": 100, "reason": "gate calls", "key": "gc1"})   # released: service credits (HGV2-22)
    for k in ("adsManager", "adCoupons"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()      # L1485 (it depends on adsManager) ad credit codes: the whole budget always waits for a second person
    assert client.post("/admin/money/ad-coupons", headers=admin, json={"code": "GATEAD1", "amount": 10000, "max": 2, "startAt": now_ms(), "endAt": now_ms() + 86_400_000, "reason": "gate calls"}).status_code == 202
    from tests.test_r78_rewards import turn_on, winner      # every money move (16 Dec): points and rewards ask too
    turn_on(client, admin, ["gameRewards", "rewardBadge"]); monkeypatch.setitem(BASE["features"], "credits", True)
    cache.clear(); client.post("/admin/credits/grant", headers=admin, json={"userId": "usr_riya", "amount": -1, "reason": "gate calls", "requestId": "gatecalls1"})
    client.put("/admin/r78/rewards/gate-badge", json={"id": "gate-badge", "type": "badge", "name": "Gate"}, headers=admin); client.post("/admin/r78/grants", json={"winnerKey": winner(client, admin), "rewardId": "gate-badge"}, headers=admin)
    monkeypatch.setitem(BASE["features"], "storeRevoke", True); cache.clear()
    with SessionLocal() as db:
        from app import models as M
        p = M.Product(creator_id="usr_riya", title="Gate", price=9900, kind="digital"); db.add(p); db.flush(); pid = p.id
        db.add(M.Order(id=M.nid("ord"), user_id="u4", kind="product", ref_id=pid, creator_id="usr_riya", amount=9900, provider="razorpay", test_mode=False, status="paid")); db.commit()
    r = client.put("/admin/store/access", headers=admin, json={"productId": pid, "userId": "u4", "revoked": True, "reason": "gate calls"}); cache.clear()
    assert r.status_code == 202, r.text      # paid for: always a second person
    v = client.get("/admin/settings-registry", headers=admin).json()["version"]      # R168 VibeGovern: a privacy, safety or money setting rule always waits for a second person
    assert client.put("/admin/settings-registry", headers=admin, json={"rules": {"shield.private": {"default": True}}, "was": v, "reason": "gate calls"}).status_code == 202
    rule = client.get("/admin/features/where/polls", headers=admin).json()      # location rules, the feature stop and the emergency switch: a second person
    assert client.put("/admin/features/where/polls", headers=admin, json={"reason": "gate calls", "version": rule["version"], "state": {"KA": "off"}}).status_code == 202
    assert client.put("/admin/features/where/polls/emergency", headers=admin, json={"off": True, "reason": "gate calls", "version": rule["stopVersion"]}).status_code == 202
    ev = client.get("/admin/features/where-emergency", headers=admin).json()["version"]
    assert client.put("/admin/features/where-emergency", headers=admin, json={"off": True, "reason": "gate calls", "version": ev}).status_code == 202
    evv = client.get("/admin/features/where-events", headers=admin).json()["version"]      # L1533 a safety event, and ending one early
    ev = {"name": "Gate calls", "endsAt": now_ms() + 3_600_000, "keys": ["polls"], "place": {"state": {"KA": "off"}}, "reason": "gate calls", "version": evv}
    assert client.put("/admin/features/where-events", headers=admin, json=ev).status_code == 202
    with SessionLocal() as db:
        from app import location_rules as _LR
        from types import SimpleNamespace as _NS
        _LR.add_event(db, {"event": {**_LR._event_in(db, ev), "id": "ev_gatecalls"}, "reason": "gate calls", "base": None}, _NS(handle="owner"))
    evv = client.get("/admin/features/where-events", headers=admin).json()["version"]
    assert client.request("DELETE", "/admin/features/where-events/ev_gatecalls", headers=admin, json={"reason": "gate calls", "version": evv}).status_code == 202
    from tests.test_campaign_budget import _active      # a running campaign's budget raise: a second person when it is big
    monkeypatch.setitem(BASE["features"], "adsBudgetChange", True); cache.clear()
    cp = _active(client, admin, riya)
    assert client.put("/admin/ads/policy", headers=admin, json={"budgetSecondPersonAbove": 100}).status_code == 200
    assert client.put(f"/business/campaigns/{cp['id']}/budget", headers=riya, json={"budget": 400000, "reason": "gate calls"}).status_code == 202
    assert client.put("/admin/affiliate/settings", headers=admin, json={"percent": 7, "windowDays": 10, "linksPerDay": 20}).status_code == 202      # affiliate commission: always a second person
    assert client.put("/admin/affiliate/payout/settings", headers=admin, json={"categories": {"k1": 8}}).status_code == 202      # affiliate payout rates (vl5): always a second person
    for k in ("payConfigGuard", "payStrictApprovals"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()
    assert client.put("/admin/money/pay-config", headers=admin, json={"upiId": "gate@bank", "reason": "gate calls"}).status_code == 202      # business UPI/bank details (vl5)
    assert client.post("/admin/journal/je_gate/reverse", headers=admin, json={"reason": "gate calls"}).status_code == 202      # journal reversal while payStrictApprovals is on (vl5)
    from app.enterprise_models import EntCompany      # a company's spending limit (a second person while approvals are on) and its price (always)
    for k in ("enterprise", "entSlabs"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()
    with SessionLocal() as db: db.add(EntCompany(id=aid)); db.commit()
    r = client.put(f"/admin/ent/companies/{aid}", headers=admin, json={"limits": {"monthlySpend": 500000}, "reason": "gate calls"}); assert r.status_code in (200, 202), r.text
    assert client.post("/admin/ent/prices", headers=admin, json={"companyId": aid, "charge": "view", "model": {"type": "per_unit", "unit": 9000}, "on": True, "reason": "gate calls"}).status_code == 202
    from tests.test_maker import RULE      # the price of one more design: always a second person
    assert client.put("/admin/maker", headers=admin, json={"design": {**RULE, "paid": True, "slab": {"type": "per_unit", "unit": 500}}, "story": RULE}).status_code == 202
    import app.debit_notes as DN      # a debit note: always a second person
    with monkeypatch.context() as mp:
        mp.setitem(BASE["features"], "debitNotes", True); cache.clear(); mp.setattr(DN, "_sale", lambda db, ref: _NS(ref=ref)); mp.setattr(DN.gst, "on", lambda *a: True)
        assert client.post("/admin/finance/debit-notes", headers=admin, json={"ref": "gate-calls", "amount": 100, "reason": "gate calls", "idemKey": "gatecalls1"}).status_code == 202
    cache.clear()
    assert client.put("/admin/counted-views/rules", json={"values": {"minSec": 30}, "why": "gate calls"}, headers=admin).status_code == 202      # always a second person
    assert client.put("/admin/travel/rental-rules", json={"papers": ["rc"], "why": "gate calls"}, headers=admin).status_code == 202      # fewer papers: always a second person
    _the_shop(client, admin, monkeypatch)
    for u, b in (("money/pay-times/tip", {"page": 30}), ("money/cash/driver", {"most": 500}), ("money/see/paid", {"visible": False}), ("join/settings", {"store": True})):      # who pays, how, and what is hidden: always a second person
        assert client.put(f"/admin/{u}", headers=admin, json={**b, "reason": "gate calls"}).status_code == 202, u
    paid = {"levels": [{"id": "gate", "name": "Gate level", "views": 10, "paise": 100, "budget": "gate"}], "reason": "gate calls"}      # rewards with an amount: always a second person
    assert client.put("/admin/creator-rewards", headers=admin, json=paid).status_code == 202
    from app.brands import Brand      # figures of our own brands: always a second person
    from app import models as _Mo
    from app.money_book import MoneyEntry
    from sqlalchemy import select as _sel
    with SessionLocal() as db: br = Brand(name="Gate brand", slug="gate-" + _Mo.nid("x")[-8:].lower(), ownership="own", status="active"); db.add(br); db.commit(); bb = br.id
    with monkeypatch.context() as mp:
        for k in ("money", "brandBooks"): mp.setitem(BASE["features"], k, True)
        cache.clear(); day = __import__("app.activity", fromlist=["x"]).today(); one = {"rows": [{"day": day, "way": "in", "category": "Sales", "amount": 5}], "reason": "gate calls"}
        q = client.post(f"/admin/brand-books/{bb}/rows", headers=admin, json=one); assert q.status_code == 202, q.text
        from app import brand_books as BB
        with SessionLocal() as db: BB._write(db, db.get(Brand, bb), BB.book(db, db.get(Brand, bb), lock=True), BB.RowsIn(**one), "a", db.get(_Mo.User, "u5")); e = db.scalar(_sel(MoneyEntry.id).order_by(MoneyEntry.at.desc()).limit(1))
        assert client.post(f"/admin/brand-books/{bb}/rows/{e}/void", headers=admin, json={"reason": "gate calls"}).status_code == 202
    with monkeypatch.context() as mp:      # a permanent suspension (account_life): always a second person
        mp.setitem(BASE["features"], "accountLife", True); cache.clear()
        assert client.post("/admin/users/u4/life", headers=admin, json={"to": "suspended_perm", "reason": "gate calls"}).status_code == 202
    with monkeypatch.context() as mp:      # one ad as a gift (ads_free): always a second person
        for k in ("adsManager", "adsGift"): mp.setitem(BASE["features"], k, True)
        cache.clear()
        with SessionLocal() as db: who = db.get(_Mo.User, "u3").handle
        q = client.post("/admin/ads/gift", headers=admin, json={"to": who, "days": 7, "viewsADay": 1000, "places": ["feed"], "useWithinDays": 30, "reason": "gate calls"}); assert q.status_code == 202, q.text
    client.put("/admin/integrations", headers=admin, json={"maps": {"provider": "google", "key": "k-gate"}})      # the second map costs money (vibemap): always a second person
    client.put("/admin/connect/plugs/maps", headers=admin, json={"dailyCallQuota": 2, "callCostPaise": 100, "monthlySpendCapPaise": 100_000, "reason": "gate calls"})
    q = client.put("/admin/vibemap/switch", headers=admin, json={"key": "mapGoogle", "on": True}); assert q.status_code == 202, q.text
    with monkeypatch.context() as mp:      # what a RAJI helper wrote down (raji_helpers): always a second person
        for k in ("rji", "rjiAdmin", "rajiHelpers"): mp.setitem(BASE["features"], k, True)
        cache.clear(); from app import models_shop as _S
        with SessionLocal() as db: db.merge(_S.ShopOffer(id="sof_gate1", name="Over", state="live", until_at=_Mo.now_ms() - 1000)); db.commit()
        q = client.put("/admin/rji/helpers/coupons", headers=admin, json={"on": True, "reason": "gate calls"}); assert q.status_code == 200, q.text
        q = client.post("/admin/rji/helpers/coupons/prepare", headers=admin, json={"check": "over", "note": "End this old offer today, please"}); assert q.status_code == 202, q.text
        with SessionLocal() as db: db.delete(db.get(_S.ShopOffer, "sof_gate1")); db.commit()
    with monkeypatch.context() as mp:      # prices for more people on a plan (plan_seats)
        mp.setitem(BASE["features"], "planSeatSteps", True); cache.clear()
        U("/admin/money/plan-seats", {"items": [{"planId": "plan_backstage", "steps": [{"to": 5, "price": 5000}]}]}); U("/admin/money/plan-seats", {"items": [{"planId": "plan_backstage", "steps": []}]})
    cache.clear()
    assert TARGETS - set(asked) == set()


def test_a_non_owner_loosening_ad_review_waits_for_a_second_person(client, admin):
    """425179bfa rule ("the owner, or two people"): the owner may loosen the two-approval limit alone (above); anybody else with
    config rights waits for a second person (202) and the stored limit stays as it was until that person approves."""
    from app.db import SessionLocal
    from app import models as M, ad_review as AR
    from tests.conftest import login
    assert client.put("/admin/ad-review/settings", json={"secondApprovalAbove": 100}, headers=admin).status_code == 200   # tighter: one person
    with SessionLocal() as db:
        u = db.get(M.User, "u5"); u.role = "config_manager"; db.commit(); email = u.email
    cfg = login(client, email)
    ids = []
    for looser in (200_000, None):
        r = client.put("/admin/ad-review/settings", json={"secondApprovalAbove": looser}, headers=cfg)
        assert r.status_code == 202, r.text
        with SessionLocal() as db: assert AR.limit(db) == 100          # unchanged until a second person approves
        ids.append(r.json()["request"]["id"])
    rid = ids[-1]
    assert client.post(f"/admin/approvals/requests/{rid}/approve", json={"note": "second look"}, headers=admin).status_code == 200
    with SessionLocal() as db: assert AR.limit(db) is None
    st = client.post(f"/admin/approvals/requests/{ids[0]}/approve", json={"note": "stale"}, headers=admin)
    assert st.status_code == 200 and st.json()["status"] == "failed" and st.json()["result"]["status"] == 409   # makerchecker.decide records the executor's 409 (its "from" 100 is no longer the stored limit); nothing changes
    with SessionLocal() as db: assert AR.limit(db) is None


def test_a_newly_needed_certificate_waits_while_approvals_are_on(client, admin):
    """trust.put_rules: making a certificate "Needed" goes through a second person only while maker-checker approvals are ON
    (owner or not); with them off it is saved at once (the sweep above)."""
    doctor = lambda v: {"professions": {"doctor": {"label": "Doctor", "enabled": True, "items": {"selfie": v}}}}
    assert client.put("/admin/trust/rules", headers=admin, json=doctor("optional")).status_code == 200
    assert client.put("/admin/approvals/settings", json={"enabled": True}, headers=admin).status_code == 200      # ON is tighter: one person
    r = client.put("/admin/trust/rules", headers=admin, json=doctor("needed"))
    assert r.status_code == 202, r.text
    got = client.get("/admin/trust/rules", headers=admin).json()
    assert got["professions"]["doctor"]["items"]["selfie"] == "optional"      # not Needed until the second person approves

