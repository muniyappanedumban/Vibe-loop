"""Lists of money work are filtered and sorted by the database before they are cut off (26 Dec): with many rows the newest problem, UTR or odd move used to be able to drop out. And the GST rate of 40 per cent can be typed everywhere a rate is typed."""
from app import models as M, pay_orders as PO
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
DAY = 86_400_000


def _on(monkeypatch, *keys):
    for k in keys: monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()

def _kv(ns, rows):
    db = SessionLocal(); [db.merge(M.KV(ns=ns, key=k, value=v)) for k, v in rows.items()]; db.commit(); db.close()


def test_problems_in_the_right_order_and_only_my_own(client, admin, riya, monkeypatch):
    _on(monkeypatch, "payHelpDesk"); arjun = login(client, "u4@demo.vibeloop.app"); me, him = (client.get("/me", headers=h).json()["id"] for h in (riya, arjun)); now = M.now_ms(); p = lambda uid, state, at: {"uid": uid, "way": "company", "amount": 100, "what": "paid_not_seen", "state": state, "at": at, "log": []}
    _kv("pay_problem", {"ml1": p(me, "open", now - 3 * DAY), "ml2": p(him, "open", now - 5 * DAY), "ml3": p(me, "open", now), "ml4": p(me, "solved", now - 2 * DAY), "ml5": p(him, "solved", now - DAY)})
    mine = [x["orderId"] for x in client.get("/me/pay-problems", headers=riya).json()["items"] if x["orderId"].startswith("ml")]; assert mine == ["ml3", "ml4", "ml1"]
    staff = lambda s: [x["orderId"] for x in client.get(f"/admin/money/pay-problems?state={s}", headers=admin).json()["items"] if x["orderId"].startswith("ml")]
    assert staff("open") == ["ml2", "ml1", "ml3"] and staff("solved") == ["ml5", "ml4"]      # work: the oldest first; done: the newest first


def test_the_daily_check_counts_all_of_them(client, admin, riya, monkeypatch):
    _on(monkeypatch, "payDailyChecks"); uid = client.get("/me", headers=riya).json()["id"]; now = M.now_ms()
    look = lambda: {x["check"]: x["count"] for x in client.get("/admin/money/daily-checks", headers=admin).json()["items"]}; a = look()
    u = lambda state, at: {"uid": uid, "utr": "800000000077", "amount": 100, "kind": "service", "state": state, "at": at}
    _kv("utr_check", {"ml6": u("waiting", now - 2 * DAY), "ml7": u("waiting", now), "ml8": u("paid", now - 2 * DAY)})
    db = SessionLocal(); o = M.Order(user_id=uid, kind="service", ref_id="ml9", amount=100, currency="INR", provider="razorpay", status="created", note="ml"); db.add(o); db.commit(); oid = o.id; o.status = "refunded"; db.commit()      # never paid, so that is no allowed move
    assert [(x["from"], x["to"]) for x in PO.odd_moves(db) if x["orderId"] == oid] == [("created", "refunded")] and not PO.odd_moves(db, M.now_ms() + DAY); db.close()
    b = look(); assert b["unmatched_upi_over_a_day"] == a["unmatched_upi_over_a_day"] + 1 and b["unexpected_status_moves_24h"] == a["unexpected_status_moves_24h"] + 1
    assert oid in [x["orderId"] for x in client.get("/admin/money/order-history/unexpected", headers=admin).json()["items"]]
    assert [x["orderId"] for x in client.get("/admin/money/utr-checks", headers=admin).json()["items"] if x["orderId"] in ("ml6", "ml7")] == ["ml6", "ml7"]
    j = client.get("/admin/money/utr-checks?limit=1", headers=admin).json(); assert len(j["items"]) == 1 and j["total"] >= 2 and j["total"] == len(client.get("/admin/money/utr-checks", headers=admin).json()["items"])      # the count without the list
    assert client.get("/admin/money/utr-checks?limit=0", headers=admin).status_code == 422


def test_forty_per_cent_can_be_typed():
    from app import biz_quotes, leads_next, routes_ad_billing as B
    assert 40 in biz_quotes.GST and leads_next.QuoteIn.model_fields["gstPct"].metadata and any(getattr(x, "le", None) == 40 for x in leads_next.QuoteIn.model_fields["gstPct"].metadata)
    assert any(getattr(x, "le", None) == 4000 for c in vars(B).values() if isinstance(c, type) and hasattr(c, "model_fields") and "rateBps" in c.model_fields for x in c.model_fields["rateBps"].metadata)
