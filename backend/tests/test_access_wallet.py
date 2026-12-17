"""R136 items 1 and 2: the 5-layer access resolver (inside the §6 entitlement system) and wallet credits (append-only, never negative,
idempotent, not cash)."""
import pytest
from app import models as M, access as AC, wallet as W, entitlements as EN
from app.config_resolver import BASE
from app.db import SessionLocal


pytestmark = pytest.mark.usefixtures("dated")      # wallet credits go only to known adults; the seed has no birth dates


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()


def on(monkeypatch, *keys):
    from app.cache import cache
    for k in keys: monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()


def grant(client, admin, **b):
    r = client.post("/admin/access/grants", headers=admin, json={"reason": "test grant reason", **b}); assert r.status_code == 200, r.text; return r.json()


def test_off_by_default(client, riya):
    assert BASE["features"]["access_v2"] is False and BASE["features"]["wallet"] is False
    assert client.get("/me/access", headers=riya).status_code == 404 and client.get("/me/wallet", headers=riya).status_code == 404


def test_the_five_layers_in_order(client, riya, admin, monkeypatch):
    on(monkeypatch, "access_v2")
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); assert AC.access(db, u, "hd_export")["why"] == "not_entitled"
    g = grant(client, admin, subject="user", subjectId="usr_riya", feature="hd_export", model="free")
    with SessionLocal() as db: r = AC.access(db, db.get(M.User, "usr_riya"), "hd_export"); assert (r["allowed"], r["layer"], r["why"]) == (True, 3, "granted")
    grant(client, admin, subject="zone", subjectId="IN-TN", feature="hd_export", model="denied")         # less specific: the user grant still wins
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.state = "TN"; db.commit(); assert AC.access(db, u, "hd_export")["allowed"]
    grant(client, admin, subject="user", subjectId="usr_riya", feature="hd_export", model="denied")       # same level: deny beats allow
    with SessionLocal() as db: r = AC.access(db, db.get(M.User, "usr_riya"), "hd_export"); assert (r["allowed"], r["layer"]) == (False, 3)
    cur = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    client.put("/admin/config/base", headers=admin, json={**cur, "entitlements": {"off": ["hd_export"]}})
    from app.cache import cache; cache.clear()
    with SessionLocal() as db: assert AC.access(db, db.get(M.User, "usr_riya"), "hd_export")["layer"] == 2          # the global switch comes first
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.suspended = True; db.commit(); assert AC.access(db, u, "hd_export")["layer"] == 1


def test_a_preference_only_narrows(client, riya, admin, monkeypatch):
    on(monkeypatch, "access_v2")
    assert client.put("/me/access/hd_export", headers=riya, json={"mode": "glow", "on": True}).json()["allowed"] is False   # can't widen
    grant(client, admin, subject="user", subjectId="usr_riya", feature="hd_export", model="free")
    r = client.put("/me/access/hd_export", headers=riya, json={"mode": "glow", "on": False}).json(); assert (r["allowed"], r["layer"], r["why"]) == (False, 5, "pref_off")
    items = {i["feature"]: i for i in client.get("/me/access?mode=glow", headers=riya).json()["items"]}; assert items["hd_export"]["pref"] is False


def test_admin_rules(client, riya, admin, monkeypatch):
    on(monkeypatch, "access_v2")
    bad = lambda **b: client.post("/admin/access/grants", headers=admin, json={"reason": "test grant reason", "subject": "user", "subjectId": "u1", "feature": "hd_export", **b}).status_code
    assert bad(model="partial") == 400 and bad(model="paid") == 400 and bad(model="free", startAt=10, endAt=5) == 400
    assert bad(model="free", subjectId="usr_admin") == 403 and bad(model="free", reason="x") == 422
    assert client.post("/admin/access/grants", headers=riya, json={}).status_code in (401, 403, 422)
    g = grant(client, admin, subject="user", subjectId="u1", feature="hd_export", model="free")
    assert client.delete(f"/admin/access/grants/{g['id']}?reason=no%20longer%20needed", headers=admin).json()["revokedAt"]
    ex = client.get("/admin/access/explain?user=u1&feature=hd_export", headers=admin).json(); assert ex["allowed"] is False and len(ex["order"]) == 5
    assert client.post("/admin/access/lookup", headers=admin, json={"mobile": "0000000000"}).json() == {"found": False}
    from app.db import SessionLocal
    from app import models as M
    from tests.conftest import login
    with SessionLocal() as db: db.get(M.User, "u6").role = "analyst"; db.commit()      # reads people, answers nobody: whose number it is isn't theirs to find out
    r = client.post("/admin/access/lookup", headers=login(client, "u6@demo.vibeloop.app"), json={"mobile": "0000000000"}); assert r.status_code == 403


def test_wallet_append_only_never_negative_idempotent(client, riya, admin, monkeypatch):
    on(monkeypatch, "wallet")
    adj = lambda **b: client.post("/admin/wallet/usr_riya/adjust", headers=admin, json={"reason": "welcome credits", **b})
    assert adj(kind="credit", amount=100, idemKey="k-credit-1").json()["balance"] == 100
    assert adj(kind="credit", amount=100, idemKey="k-credit-1").json()["balance"] == 100        # same key: nothing new
    assert adj(kind="debit", amount=500, idemKey="k-debit-1").status_code == 409                # never negative
    assert adj(kind="debit", amount=30, idemKey="k-debit-2").json()["balance"] == 70
    assert client.post("/admin/wallet/usr_admin/adjust", headers=admin, json={"kind": "credit", "amount": 5, "reason": "own credit", "idemKey": "k-own-0001"}).status_code == 403
    me = client.get("/me/wallet", headers=riya).json(); assert me["balance"] == 70 and me["notCash"] and len(me["history"]) == 2
    eid = me["history"][0]["id"]
    assert client.post(f"/admin/wallet/entries/{eid}/correct", headers=admin, json={"amount": -10, "reason": "typed too much", "idemKey": "k-cor-0001"}).json()["balance"] == 60
    with SessionLocal() as db:
        from sqlalchemy import func, select
        assert W.balance(db, "usr_riya") == db.scalar(select(func.sum(W.WalletEntry.amount)).where(W.WalletEntry.user_id == "usr_riya")) == 60
    paths = {getattr(r, "path", "") for r in __import__("app.main", fromlist=["app"]).app.routes}
    assert not [p for p in paths if "wallet" in p and any(w in p for w in ("withdraw", "transfer", "send", "cashout", "payout"))]


def test_expiry_takes_only_the_unspent_part(client, riya, monkeypatch):
    on(monkeypatch, "wallet")
    with SessionLocal() as db:
        W.post(db, "usr_riya", "credit", 100, "promo", "system", "e-1", expires_at=M.now_ms() - 1)
        W.post(db, "usr_riya", "credit", 50, "gift", "system", "e-2")
        W.post(db, "usr_riya", "debit", -70, "used", "usr_riya", "e-3"); db.commit()
        assert W.expire_due(db, "usr_riya") == 30; db.commit(); assert W.balance(db, "usr_riya") == 50       # the oldest credit was used first
        assert W.expire_due(db, "usr_riya") == 0


def test_spend_only_for_eligible_categories(client, riya, admin, monkeypatch):
    on(monkeypatch, "wallet")
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); W.post(db, u.id, "credit", 20, "promo", "system", "s-1"); db.commit()
        from fastapi import HTTPException
        with pytest.raises(HTTPException): W.spend(db, u, 5, "hd_export", "ord1", "s-2")
    cur = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    assert client.put("/admin/config/base", headers=admin, json={**cur, "wallet": {"eligible": ["hd_export"]}}).status_code == 200
    from app.cache import cache; cache.clear()
    with SessionLocal() as db: W.spend(db, db.get(M.User, "usr_riya"), 5, "hd_export", "ord1", "s-2"); db.commit(); assert W.balance(db, "usr_riya") == 15


def test_the_same_key_for_two_people_credits_both(client, admin, monkeypatch):
    on(monkeypatch, "wallet")
    adj = lambda uid: client.post(f"/admin/wallet/{uid}/adjust", headers=admin, json={"kind": "credit", "amount": 10, "reason": "goodwill credit", "idemKey": "refund-0001"})
    assert adj("u1").json()["balance"] == 10 and adj("u2").json()["balance"] == 10       # vibeloop5 MED-1: per person


def test_a_big_adjustment_needs_a_second_person(client, admin, monkeypatch):
    on(monkeypatch, "wallet")
    r = client.post("/admin/wallet/u1/adjust", headers=admin, json={"kind": "credit", "amount": 501, "reason": "big goodwill", "idemKey": "big-00001"})
    assert r.status_code == 202 and r.json()["approvalRequired"]
    with SessionLocal() as db: assert W.balance(db, "u1") == 0
    assert client.post("/admin/wallet/u1/adjust", headers=admin, json={"kind": "credit", "amount": 500, "reason": "small goodwill", "idemKey": "small-0001"}).status_code == 200
    r = client.post("/admin/wallet/u1/adjust", headers=admin, json={"kind": "credit", "amount": 1, "reason": "one more step", "idemKey": "small-0002"}); assert r.status_code == 202      # the same in small steps
    assert client.post("/admin/wallet/u1/adjust", headers=admin, json={"kind": "credit", "amount": 500, "reason": "small goodwill", "idemKey": "small-0001"}).status_code == 200      # a retry asks nobody


def test_a_paid_grant_shows_the_price_books_price(client, riya, admin, monkeypatch):
    on(monkeypatch, "access_v2")
    from app.price_book import PriceItem
    with SessionLocal() as db:
        i = PriceItem(code="test.hd", section="test", audience="users", name="HD", price=4900); db.add(i); db.commit()
    def g(code):
        with SessionLocal() as db: return AC._price(db, db.get(M.User, "usr_riya"), AC.AccessGrant(price_code=code, renew="none"))
    assert g("test.hd") == {"code": "test.hd", "amount": 4900, "currency": "INR", "period": "once"} and g("gone")["amount"] is None


def test_the_database_refuses_an_edited_wallet_entry(client):
    """Postgres only: the trigger. Deleting stays possible, because account erasure deletes these rows."""
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError
    with SessionLocal() as db:
        if db.get_bind().dialect.name != "postgresql": pytest.skip("needs Postgres")
        W.post(db, "usr_riya", "credit", 10, "t", "usr_admin", "k-lock-1"); db.commit()
        with pytest.raises(DBAPIError, match="append-only"): db.execute(text("UPDATE wallet_entries SET amount = 99"))
        db.rollback(); db.execute(text("DELETE FROM wallet_entries")); db.commit()


def test_erasure_takes_access_rows_too(client):
    from app import erase_extra as X
    with SessionLocal() as db:
        db.add_all([AC.AccessGrant(subject=s, subject_id=i, feature="hd_export", model="free", start_at=1, reason="r", by_admin="usr_admin") for s, i in (("user", "u1"), ("user", "u2"), ("zone", "IN-TN"))])
        db.add_all([M.KV(ns=n, key="u1", value={}) for n in ("ent", "access_pref", "access_groups")]); db.commit()
        X.run(db, "u1"); db.commit()
        assert {g.subject_id for g in db.query(AC.AccessGrant)} == {"u2", "IN-TN"}
        assert not [n for n in ("ent", "access_pref", "access_groups") if db.get(M.KV, (n, "u1"))]


def test_who_may_receive_wallet_credits_and_how_many(client, monkeypatch):
    from fastapi import HTTPException
    from app import credits as C
    n = iter(range(99)); give = lambda db, uid, x=10: W.post(db, uid, "credit", x, "t", "usr_admin", f"r-{next(n)}")
    with SessionLocal() as db:
        give(db, "u1"); db.commit()
        u = db.get(M.User, "u1"); u.profile = {**u.profile, "birthDate": None}; db.commit()
        with pytest.raises(HTTPException): give(db, "u1")                                    # age not known
        db.rollback(); assert W.post(db, "u1", "debit", -10, "t", "usr_admin", "r-d").new_balance == 0; db.commit()       # taking back stays possible
        u = db.get(M.User, "u2"); u.suspended = True; db.commit()
        with pytest.raises(HTTPException): give(db, "u2")
        db.rollback(); give(db, "u3", 100_000)
        with pytest.raises(HTTPException, match="409"): give(db, "u3", 1)                    # the most one person can hold
        db.rollback()


def test_points_and_wallet_credits_never_mix():
    """vibeloop1's decision: points would become spendable money. Neither module writes, reads or converts the other's balance."""
    import inspect
    from app import credits as C
    w, c = inspect.getsource(W), inspect.getsource(C)
    assert "CreditEntry" not in w and "credit_entries" not in w and "credits import _may_receive" in w and w.count("credits import") == 1
    assert "WalletEntry" not in c and "wallet_entries" not in c and "wallet import" not in c


def test_a_group_rule_reaches_the_people_staff_put_in_it(client, riya, admin, monkeypatch):
    """R132 screen 57."""
    on(monkeypatch, "access_v2"); url = "/admin/access/people/usr_riya/groups"
    may = lambda: client.get("/me/access", headers=riya).json()["items"]
    hd = lambda: next(i for i in may() if i["feature"] == "hd_export")["allowed"]
    put = lambda g, uid="usr_riya", h=admin: client.put(f"/admin/access/people/{uid}/groups", headers=h, json={"groups": g, "reason": "licence seen by staff", "was": client.get(f"/admin/access/people/{uid}/groups", headers=admin).json().get("groups") or []})
    grant(client, admin, subject="group", subjectId="doctors", feature="hd_export", model="free"); assert hd() is False
    assert put(["doctors"]).json()["groups"] == ["doctors"] and hd() is True and client.get(url, headers=admin).json()["groups"] == ["doctors"]
    assert put([]).json()["groups"] == [] and hd() is False
    assert put(["Not A Group"]).status_code == 422 and put(["doctors"], uid="usr_admin").status_code == 403 and put(["doctors"], uid="nobody").status_code == 404
    old = {"groups": ["doctors"], "was": ["lawyers"], "reason": "an old open page"}
    assert client.put(url, headers=admin, json=old).status_code == 409 and client.get(url, headers=admin).json()["groups"] == []
    assert put(["doctors"], h=riya).status_code == 403 and client.get(url, headers=riya).status_code == 403


def test_joining_a_group_with_a_paid_feature_asks_for_the_money_permission(client, admin, monkeypatch):
    from fastapi import HTTPException
    on(monkeypatch, "access_v2"); asked = []
    def no(db, a, feature, model, req): asked.append((feature, model)); raise HTTPException(403, "finance")
    grant(client, admin, subject="group", subjectId="doctors", feature="hd_export", model="free")
    monkeypatch.setattr(AC, "may_give", no)
    r = client.put("/admin/access/people/usr_riya/groups", headers=admin, json={"groups": ["doctors"], "was": [], "reason": "licence seen by staff"})
    assert r.status_code == 403 and asked == [("hd_export", "free")]
    assert client.get("/admin/access/people/usr_riya/groups", headers=admin).json()["groups"] == []


def test_a_group_rule_fits_its_people_and_is_never_for_yourself(client, admin, monkeypatch):
    on(monkeypatch, "access_v2")
    add = lambda g: client.post("/admin/access/grants", headers=admin, json={"subject": "group", "subjectId": g, "feature": "hd_export", "model": "free", "reason": "test grant reason"}).status_code
    assert add("Doctors") == 400 and add("doctors") == 200
    with SessionLocal() as db: db.add(M.KV(ns="access_groups", key="usr_admin", value={"groups": ["doctors"]})); db.commit()
    assert add("doctors") == 403 and add("lawyers") == 200


def test_the_rules_count_where_a_paid_feature_is_used(client, riya, admin, monkeypatch):
    """Was: shown on My access, and refused at the export."""
    def may():
        with SessionLocal() as db: return EN.export_allowed(db, db.get(M.User, "usr_riya"), "1080p") is None
    on(monkeypatch, "access_v2"); assert may() is False
    grant(client, admin, subject="user", subjectId="usr_riya", feature="hd_export", model="free"); assert may() is True
    client.put("/me/access/hd_export", headers=riya, json={"mode": "glow", "on": False}); assert may() is False
    client.put("/me/access/hd_export", headers=riya, json={"mode": "glow", "on": True}); assert may() is True
    grant(client, admin, subject="user", subjectId="usr_riya", feature="ad_free_glow", model="free")
    assert client.get("/me/features", headers=riya).json()["features"]["ad_free_glow"] is True
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "access_v2", False); cache.clear()
    assert may() is False and client.get("/me/features", headers=riya).json()["features"]["ad_free_glow"] is False      # off = today


def test_ending_a_rule_is_never_for_yourself_and_asks_the_money_permission(client, admin, monkeypatch):
    from fastapi import HTTPException
    on(monkeypatch, "access_v2")
    with SessionLocal() as db:
        db.add(M.KV(ns="access_groups", key="usr_admin", value={"groups": ["doctors"]}))
        db.add_all([AC.AccessGrant(id=f"ag_{i}", subject=s, subject_id=i, feature="hd_export", model="denied", start_at=1, reason="test", by_admin="u1") for s, i in (("user", "usr_admin"), ("group", "doctors"), ("user", "u2"))]); db.commit()
    end = lambda i: client.delete(f"/admin/access/grants/ag_{i}?reason=no%20longer%20needed", headers=admin).status_code
    assert end("usr_admin") == 403 and end("doctors") == 403
    def no(db, a, feature, model, req): raise HTTPException(402, f"{feature} {model}")
    with monkeypatch.context() as m:
        m.setattr(AC, "may_give", no); assert end("u2") == 402
    assert end("u2") == 200


def test_a_rule_never_opens_an_adults_feature_and_a_hush_rule_counts(client, riya, admin, monkeypatch):
    on(monkeypatch, "access_v2")
    def may(key):
        with SessionLocal() as db: return EN.has(db, db.get(M.User, "usr_riya"), key)
    grant(client, admin, subject="user", subjectId="usr_riya", feature="uhd_export", model="free", mode="hush"); assert may("uhd_export") is True
    grant(client, admin, subject="user", subjectId="usr_riya", feature="exclusive_access", model="free"); assert may("exclusive_access") is True
    monkeypatch.setattr("app.adult.is_known_adult", lambda u: False); assert may("exclusive_access") is False


def test_the_reason_for_ending_a_grant_can_be_in_the_body(client, admin, monkeypatch):
    from app import config
    from app.cache import cache
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "access_v2", True); cache.clear()
    new = lambda: client.post("/admin/access/grants", headers=admin, json={"subject": "user", "subjectId": "usr_riya", "feature": "addons.glow.kudos", "model": "denied", "reason": "a test of ending"}).json()["id"]  # noqa: E731
    end = lambda g, **k: client.request("DELETE", f"/admin/access/grants/{g}", headers=admin, **k).status_code  # noqa: E731
    a, b = new(), new(); assert end(a) == 422 == end(a, json={"reason": "no"})
    assert end(a, json={"reason": "a mistake"}) == 200 and end(b, params={"reason": "a mistake"}) == 200


def test_a_gift_for_a_number_of_times(client, riya, admin, monkeypatch):
    """Module 52: each person has the number for themselves; a film that couldn't be made gives its use back; a plan goes first."""
    from app import access_uses as U, studio_jobs as SJ
    from tests.test_studio_jobs import media
    on(monkeypatch, "access_v2", "studioJobs"); src = media()
    film = lambda q="1080p", **b: client.post("/studio/jobs", headers=riya, json={"type": "export", "src": src, "quality": q, "format": "mp4", **b})
    give = lambda **b: client.post("/admin/access/grants", headers=admin, json={"reason": "test grant reason", "subject": "user", "subjectId": "usr_riya", "model": "free", "feature": "hd_export", **b})
    assert film().status_code == 402      # paid HD, and nobody gave it
    assert give(uses=2, feature="exclusive_access").status_code == 400 and give(uses=2, model="denied").status_code == 400 and give(uses=0).status_code == 422      # a number only where it is counted
    g = give(uses=2).json(); assert g["uses"] == 2 and client.get("/admin/access/grants", headers=admin).json()["items"][0]["uses"] == 2
    c = client.get("/admin/access/card/hd_export", headers=admin).json(); assert [x["uses"] for x in c["grants"]] == [2] and c["on"] is None      # the one card shows it too
    left = lambda: next(i for i in client.get("/me/access", headers=riya).json()["items"] if i["feature"] == "hd_export").get("left")
    assert left() == 2 and film("720p").status_code == 200 and left() == 2      # an ordinary film uses nothing
    r = film(); assert r.status_code == 200 and left() == 1
    with SessionLocal() as db:
        row = db.get(M.KV, (SJ.NS, r.json()["id"])); assert row.value["uses"] == [g["id"]]
        row.value = {**row.value, "status": "failed"}; U.settle(db, row); db.commit(); U.settle(db, row); db.commit()      # once, not twice
    assert left() == 2 and film().status_code == 200 and film().status_code == 200 and left() is None
    assert film().status_code == 402      # used up
    with SessionLocal() as db:
        assert U.used(db, "usr_riya") == {g["id"]: 2}
        EN.grant(db, "usr_riya", "hd_export", "ord_x", None, "test"); db.commit()
    assert film().status_code == 200      # what they paid for has no number
    give(uses=1, feature="watermark_free"); assert film("720p", watermark="none").status_code == 200 and film("720p", watermark="none").status_code == 402 and film("720p").status_code == 200
