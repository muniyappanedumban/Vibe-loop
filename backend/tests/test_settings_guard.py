"""An old admin page never undoes somebody else's save, and only finance changes the money switches, whichever way is used (vibeloop1, 3 Dec 2026)."""
from concurrent.futures import ThreadPoolExecutor
import pytest
from app import models as M
from app.db import SessionLocal
from tests.test_admin_roles import as_role

def get(c, h): return c.get("/admin/config/layers", headers=h).json()
def base(c, h): return get(c, h)["layers"].get("base") or {}
def put(c, h, body, layer="base", **q): return c.put(f"/admin/config/{layer}", headers=h, json=body, params=q)
def feats(b, **kw): return {**b, "features": {**(b.get("features") or {}), **kw}}
def money(c, admin, on): r = c.put("/admin/money/settings", headers=admin, json={"money": on}); assert r.status_code == 200, r.text
def refused(r): assert r.status_code == 403 and r.json()["detail"]["code"] == "money_switch", r.text; return r.json()["detail"]["switches"]

def test_old_page_cannot_undo(client, admin):
    money(client, admin, True); old = get(client, admin); money(client, admin, False)
    r = put(client, admin, feats(old["layers"]["base"], blog=False), was=old["tags"]["base"])
    assert r.status_code == 409 and r.json()["detail"]["code"] == "settings_changed" and base(client, admin)["features"]["money"] is False
    now = get(client, admin); assert r.json()["detail"]["tag"] == now["tags"]["base"]
    assert put(client, admin, feats(now["layers"]["base"], blog=False), was=now["tags"]["base"]).status_code == 200

def test_same_content_same_tag_and_other_layers_do_not_matter(client, admin):
    t = get(client, admin); b = t["layers"]["base"]
    assert put(client, admin, dict(reversed(list(b.items())))).status_code == 200 and get(client, admin)["tags"]["base"] == t["tags"]["base"]
    assert put(client, admin, {"features": {"blog": False}}, layer="role:moderator", was="none").status_code == 200
    assert put(client, admin, {"features": {"blog": True}}, layer="role:moderator", was="none").status_code == 409
    assert put(client, admin, b, was=t["tags"]["base"]).status_code == 200

def test_two_saves_at_once_only_one_passes(client, admin):
    t = get(client, admin)
    with ThreadPoolExecutor(6) as ex: codes = list(ex.map(lambda i: put(client, admin, feats(t["layers"]["base"], blog=bool(i % 2), news=i > 2, live=i in (0, 5)), was=t["tags"]["base"]).status_code, range(6)))
    assert codes.count(200) == 1 and codes.count(409) == 5, codes

@pytest.mark.parametrize("how", ["put", "left_out", "country", "role", "user", "draft", "rollback", "delete"])
def test_config_staff_cannot_change_money_by_any_way(client, admin, how):
    money(client, admin, how == "left_out"); h = as_role(client, "ops_admin"); b = base(client, admin)
    if how == "put": r = put(client, h, feats(b, money=True))
    elif how == "left_out": r = put(client, h, {**b, "features": {k: v for k, v in b["features"].items() if k != "money"}})
    elif how in ("country", "role", "user"): r = put(client, h, {"features": {"money": True}}, layer={"country": "country:IN", "role": "role:moderator", "user": "user:u2"}[how])
    elif how == "draft":
        assert client.put("/admin/config/base/draft", headers=admin, json=feats(b, money=True)).status_code == 200
        r = client.post("/admin/config/base/publish", headers=h, json={"reason": "go live now"})
    elif how == "rollback":
        assert put(client, admin, feats(b, money=True)).status_code == 200; assert put(client, admin, b).status_code == 200
        v = client.get("/admin/config/base/history", headers=admin).json()[0]["version"]; r = client.post(f"/admin/config/base/rollback/{v}", headers=h)
    else:
        assert put(client, admin, {"features": {"money": False}}, layer="country:IN").status_code == 200; r = client.delete("/admin/config/country:IN", headers=h)
    assert refused(r) == ["money"] and base(client, admin)["features"]["money"] is (how == "left_out")

def test_config_staff_still_save_the_rest(client, admin):
    money(client, admin, True); h = as_role(client, "ops_admin"); r = put(client, h, feats(base(client, h), blog=False)); assert r.status_code == 200, r.text
    assert base(client, admin)["features"]["money"] is True and base(client, admin)["features"]["blog"] is False

def test_config_staff_cannot_make_paid_things_free_but_can_stop_them(client, admin):
    h = as_role(client, "ops_admin"); b = base(client, admin)
    assert refused(put(client, h, {**b, "entitlements": {"free": ["hd_export"]}})) == ["entitlements.free"]
    assert put(client, h, {**b, "entitlements": {"off": ["hd_export"]}}).status_code == 200
    assert put(client, admin, {**b, "entitlements": {"free": ["hd_export"]}}).status_code == 200

FINANCE_KEYS = ["bookingReports", "salesSplit", "playBilling", "affiliatePayout", "finalLabels", "reportFiles", "refundSend", "myServiceCredits", "payoutTax", "taxCare", "taxHanded", "platformGst", "gstPriceSteps", "payDailyChecks", "payStrictApprovals", "payConfigGuard", "payHelpDesk", "payBankTransfer", "utrStatementMatch", "utrStatementOnly", "payReminder", "upiAppMemory", "counterQr", "payDoctor", "savedPayees", "payPauseDays", "trustBadge", "gstinCheck", "hsnFinder", "eInvoicePack", "gstMismatch", "yearPack", "rcmBook", "supplySplit", "taxSchedule", "cashForecast", "budgetActual", "vendorBills", "settleTracker", "feeExplorer", "sellerStatement", "refundCost", "financeScore", "walletGoals", "familySpends", "selfSpendLimit", "cashbackList", "walletFreeze", "moneyStatement", "spendCategories", "creatorTaxDocs", "affiliateUpiDirect", "madeWithFooter", "splitBill", "groupBuy", "autoRenew", "savedPay", "liveTickets", "money", "subscriptions", "store", "tips", "ads", "platformFees", "adAutoTopup", "payouts", "paidLoops", "earn", "wallet", "creatorFees", "personBilling", "creatorBooks", "creatorSales", "storeRevoke", "bizPay", "financeClose", "rewardCash", "rewardCoupon", "rewardGift", "productReviews", "areaPlans", "creatorAffiliate", "streamMargin", "placePayouts", "adsPrepayFull", "earlyAccess", "invoiceNotice", "invoicePdf", "invoiceRegister", "shopShipping", "taxRules", "buyerGstin", "creditsLow", "debitNotes", "payMail", "payNotDone", "planPause", "proformaInvoice",
                "adsManagerPlan", "billHush", "billPhoto", "billSend", "brandCampaigns", "brandFigures", "transactions",
                "adShare", "upiIntent", "payDirectUpi", "paySellerUpi", "memberTerms", "memberGifts", "moneyBook", "moneyTogether", "brandBooks", "viewIncome", "incomePage", "creatorLevels", "creatorMilestones", "creatorSeasons", "bizBills", "bizBillsMail",
                "txLines", "payMatch", "payParts", "payStatuses", "planAgreed", "planGrace", "planLengths", "planSeatSteps", "planTransfer", "ruleChanges"]      # UX gap 19: the lines of one payment (price, discount, delivery, tax) on its page (money group, OFF)
@pytest.mark.parametrize("key", FINANCE_KEYS)
def test_each_money_switch_is_locked(client, admin, key):
    from app.settings_guard import money_switches
    assert money_switches() == set(FINANCE_KEYS); h = as_role(client, "ops_admin"); b = base(client, admin)
    from app.config_resolver import BASE
    now = (b.get("features") or {}).get(key, BASE["features"][key]); assert refused(put(client, h, feats(b, **{key: not now}))) == [key]
    r = put(client, admin, feats(b, **{key: not now}))
    if key in ("platformFees", "adAutoTopup"): assert refused(r) == [key]      # read from Money settings only: here it would do nothing
    else: assert r.status_code == 200

def test_automatic_top_up_is_switched_in_money_settings(client, admin):
    client.put("/admin/approvals/settings", headers=admin, json={"enabled": False})
    assert client.put("/admin/money/settings", headers=admin, json={"adAutoTopup": True}).status_code == 200
    assert base(client, admin)["features"]["adAutoTopup"] is True and client.get("/admin/money/settings", headers=admin).json()["adAutoTopup"] is True
    assert put(client, admin, feats(base(client, admin), blog=False)).status_code == 200      # an ordinary save keeps it

def test_nobody_changes_the_fee_here_not_even_the_owner(client, admin):
    b = base(client, admin); assert refused(put(client, admin, {**b, "fees": {"platformFee": 0.2}})) == ["platformFee"]
    assert refused(put(client, admin, {"fees": {"platformFee": 0.2}}, layer="country:IN")) == ["platformFee"]
    client.put("/admin/approvals/settings", headers=admin, json={"enabled": False})
    assert client.put("/admin/money/settings", headers=admin, json={"feePercent": 10}).status_code == 200
    assert put(client, admin, feats(base(client, admin), blog=False)).status_code == 200      # the fee is in that copy: an ordinary save keeps it
    assert base(client, admin)["fees"]["platformFee"] == 0.1 and refused(put(client, admin, {k: x for k, x in base(client, admin).items() if k != "fees"})) == ["platformFee"]

def test_the_review_fee_switch_is_for_finance(client, admin):
    """companyReviewFee has no page of its own: it is changed here, by finance staff and the owner, like any money switch."""
    b = base(client, admin); on = {**b, "fees": {**(b.get("fees") or {}), "companyReviewFee": True}}
    assert refused(put(client, as_role(client, "ops_admin"), on)) == ["companyReviewFee"]
    assert put(client, admin, on).status_code == 200 and base(client, admin)["fees"]["companyReviewFee"] is True

def test_a_rollback_does_not_bring_an_old_fee_back(client, admin):
    client.put("/admin/approvals/settings", headers=admin, json={"enabled": False})
    assert put(client, admin, feats(base(client, admin), blog=False)).status_code == 200; v = client.get("/admin/config/base/history", headers=admin).json()[0]["version"]
    assert client.put("/admin/money/settings", headers=admin, json={"feePercent": 10}).status_code == 200
    assert refused(client.post(f"/admin/config/base/rollback/{v}", headers=admin)) == ["platformFee"]

def test_money_switch_asks_for_identity_like_money_settings(client, admin, monkeypatch):
    from app import stepup
    assert put(client, admin, {**base(client, admin), "security": {"stepUp": True}}).status_code == 200; b = base(client, admin)
    monkeypatch.setattr(stepup, "fresh", lambda *_: False)
    r = put(client, admin, feats(b, money=True)); assert r.status_code == 401 and r.json()["detail"]["code"] == "step_up_required", r.text
    assert put(client, admin, feats(b, blog=False)).status_code == 200

SEC = {"staffMfaRequired": True, "stepUp": True, "adminIpAllow": "203.0.113.9", "granularRoles": False, "staffSessionHours": 2}
@pytest.mark.parametrize("key", list(SEC))
@pytest.mark.parametrize("layer", ["base", "role:moderator"])
def test_staff_security_is_for_the_owner(client, admin, key, layer):
    from app.user_app import setting
    with SessionLocal() as db: val = SEC[key] if setting(db, f"security.{key}") != SEC[key] else not SEC[key]
    old = base(client, admin) if layer == "base" else {}; new = {**old, "security": {**(old.get("security") or {}), key: val}}
    for role in ("ops_admin", "super_admin"):
        r = put(client, as_role(client, role), new, layer=layer); assert r.status_code == 403 and r.json()["detail"]["switches"] == [key], r.text
    assert put(client, admin, new, layer=layer).status_code == 200

def test_the_owner_is_never_locked_out(client, admin):
    with SessionLocal() as db: o = db.query(M.User).filter_by(email="admin@vibeloop.app").one(); assert o.role == "owner"
    for bad in (0, -1, 1000): assert put(client, admin, {**base(client, admin), "security": {"staffSessionHours": bad}}).status_code == 400      # would end every admin session at once
    assert put(client, admin, {**base(client, admin), "security": {**SEC, "staffSessionHours": 1}}).status_code == 200
    r = client.get("/admin/overview", headers=admin); assert r.status_code == 403 and "two-factor" in r.json()["detail"]
    assert client.get("/me", headers=admin).status_code == 200      # the app still opens, so two-factor can be turned on there
    with SessionLocal() as db: db.query(M.User).filter_by(email="admin@vibeloop.app").one().totp_secret = "enc:test"; db.commit()
    assert client.get("/admin/overview", headers=admin).status_code == 200 and put(client, admin, {**base(client, admin), "security": {}}).status_code == 200

def test_finance_changes_money_the_proper_way(client, admin):
    money(client, admin, False); h = as_role(client, "finance_admin"); money(client, h, True); assert base(client, admin)["features"]["money"] is True

def test_schedules_modes_holds_and_bulk(client, admin):
    h = as_role(client, "ops_admin"); why = {"reason": "testing this"}; item = {"key": "m1", "feature": "money", "on": True, "startAt": M.now_ms()}
    refused(client.put("/admin/feature-schedules", headers=h, json=[item])); assert client.put("/admin/feature-schedules", headers=admin, json=[item]).status_code == 200
    refused(client.put("/admin/feature-schedules", headers=h, json=[])); other = {**item, "key": "m2", "feature": "blog"}
    assert client.put("/admin/feature-schedules", headers=h, json=[item, other]).status_code == 200
    assert client.put("/admin/features/modes/money", headers=h, json={"mode": "off", **why}).status_code == 200      # stopping is for everybody with the page
    refused(client.put("/admin/features/modes/money", headers=h, json={"mode": "on", **why})); refused(client.post("/admin/features/bulk", headers=h, json={"mode": "on", "keys": ["blog", "money"], **why}))
    refused(client.post("/admin/features/history/money/rollback", headers=h, json={"index": 0, **why}))
    assert client.put("/admin/features/holds/money", headers=h, json={"kind": "legal", **why}).status_code == 200; refused(client.request("DELETE", "/admin/features/holds/money", headers=h, json=why))
    assert client.put("/admin/features/rollouts/money", headers=h, json={"pct": 50, **why}).status_code == 200; refused(client.post("/admin/features/rollouts/money/submit", headers=h, json=why))

def protections():
    """Every protecting setting the app has now: path, its value, a weaker one, a stricter one (None: no stricter value to try)."""
    from app.config_resolver import BASE
    from app.settings_guard import PROTECT
    for p, (need, kind) in PROTECT.items():
        top, k = p.split("."); v = BASE[top].get(k)
        if v is None: continue      # not built here yet
        yield (p, need, *((True, False, True) if kind == "off" else (v + 1, v, v + 2) if kind == "lower" else (v, v - 1, None)))

@pytest.mark.parametrize("p,need,strong,weak,stricter", list(protections()))
def test_settings_staff_may_not_weaken_what_protects_people(client, admin, p, need, strong, weak, stricter):
    top, k = p.split("."); b = base(client, admin); w = lambda v, s=b: {**s, top: {**(s.get(top) or {}), k: v}}
    assert put(client, admin, w(strong)).status_code == 200; h = as_role(client, "config_manager")
    for layer, body in (("base", w(weak)), ("country:IN", {top: {k: weak}})):
        r = put(client, h, body, layer=layer); assert r.status_code == 403 and r.json()["detail"]["code"] == "protects_people" and r.json()["detail"]["switches"] == [k], r.text
    from app.config_resolver import BASE
    if BASE[top][k] is False: assert put(client, h, b).status_code == 403      # leaving the key out falls back to OFF
    assert put(client, admin, w(weak)).status_code == 200
    if stricter is not None: assert put(client, h, w(stricter)).status_code == 200
    assert put(client, admin, w(strong)).status_code == 200
    if need != "roles.manage": assert put(client, as_role(client, "super_admin"), w(weak)).status_code == 200
    else: assert put(client, as_role(client, "super_admin"), w(weak)).status_code == 403

def test_the_other_ways_to_stop_a_protection(client, admin):
    h = as_role(client, "config_manager"); why = {"reason": "testing this"}; item = {"key": "m1", "feature": "hoodWatch", "on": False, "startAt": M.now_ms()}
    for r in (client.put("/admin/feature-schedules", headers=h, json=[item]), client.put("/admin/features/modes/hoodWatch", headers=h, json={"mode": "off", **why}),
              client.post("/admin/features/bulk", headers=h, json={"mode": "off", "keys": ["hoodWatch"], **why}), client.put("/admin/features/holds/hoodWatch", headers=h, json={"kind": "legal", **why})):
        assert r.status_code == 403 and r.json()["detail"]["code"] == "protects_people", r.text
