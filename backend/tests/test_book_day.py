"""One mixed day in the books (booking27 A1): every kind of money on one day, added up by hand and by the journal. Delivery pay is owed from the moment of delivery, offers LoopVib pays have their own account, refunds are a figure of their own."""
from sqlalchemy import func, select
from app import journal as J, models as M, models_shop as S, money_sending as MS, shop_drivers as D, shop_pay as SP, statements as ST
from app.db import SessionLocal
from app.models_shop_drivers import ShopJob
from tests.test_shop_pay import N, _fresh, bank, books, on, order, shop, step      # noqa: F401

E, L = J.JournalEntry, J.JournalLine
def every(db): return {a: int(n) for a, n in db.execute(select(L.account, func.sum(L.amount)).group_by(L.account)).all()}
def job(db, p, shop, u, pay=700):      # noqa: F811
    j = ShopJob(order_ref=p.id, work="parcels", store_id=shop["id"], driver_id=u, state="picked_up", pay_paise=pay, steps=[]); db.add(j); db.flush(); return j
def done(db, j): SP.earned(db, setattr(j, "state", "delivered") or setattr(j, "over_at", 1) or j, "picked_up"); db.flush()

def test_delivery_pay_is_owed_from_the_moment_of_delivery_and_only_once(shop):      # noqa: F811
    assert SP.earned in D.ON_STEP
    with SessionLocal() as db:
        u = _fresh(db); bank(db, u); _, p = order(db, shop); j = job(db, p, shop, u); SP.earned(db, j, "taken"); assert books(db, u) == {}      # not delivered yet
        done(db, j); done(db, j); assert books(db, u) == {"shop_delivery_cost": 700, "driver_payable": -700} and MS.book_issues(db) == []
        a, b = N("UTR"), N("UTR"); assert SP.send_driver(db, u, a, "anu") == 700; x = books(db, u); assert "driver_payable" not in x and x["shop_delivery_cost"] == 700 and MS.book_issues(db) == []
        assert MS.came_back(db, "driver", u, a, "Wrong account", "anu") == 700 and books(db, u) == {"shop_delivery_cost": 700, "driver_payable": -700} and MS.book_issues(db) == []
        assert SP.send_driver(db, u, b, "anu") == 700 and "driver_payable" not in books(db, u) and MS.book_issues(db) == []; db.rollback()

def test_a_job_from_before_has_its_cost_booked_once_when_it_is_sent(shop):      # noqa: F811
    with SessionLocal() as db:
        u = _fresh(db); bank(db, u); _, p = order(db, shop); j = job(db, p, shop, u); j.state, j.over_at = "delivered", 1; db.flush(); a = N("UTR")
        assert SP.send_driver(db, u, a, "anu") == 700 and books(db, u)["shop_delivery_cost"] == 700 and "driver_payable" not in books(db, u)
        assert MS.came_back(db, "driver", u, a, "Closed", "anu") == 700 and books(db, u) == {} and MS.book_issues(db) == []; db.rollback()

def test_the_daily_check_names_a_store_or_person_whose_sums_differ(client, admin, shop):      # noqa: F811
    from app.routes_recon import ledger_check
    with SessionLocal() as db:
        u = _fresh(db); o, p = order(db, shop); step(db, o, p, "packed", "delivered"); done(db, job(db, p, shop, u)); assert MS.book_issues(db) == []
        r = db.scalar(select(S.ShopSettlement).where(S.ShopSettlement.part_id == p.id)); r.amount += 1; J.post(db, "x", [("driver_payable", u, 5), ("bank", None, -5)], idem=N("x")); db.flush()
        got = {i["kind"]: i for i in ledger_check(db)[1]}; assert got["store_books_differ"]["ref"] == shop["id"] and got["driver_books_differ"]["ref"] == u and "695" in got["driver_books_differ"]["detail"]; db.rollback()

def test_a_mixed_day_adds_up(client, riya, shop):      # noqa: F811
    with SessionLocal() as db:
        was = every(db); start = M.now_ms(); u = _fresh(db); bank(db, u); bank(db, shop["owner"]); day = lambda: {a: n - was.get(a, 0) for a, n in every(db).items() if n != was.get(a, 0)}      # noqa: E731
        pay = lambda kind, n, who=None: (x := M.Order(user_id=u, kind=kind, ref_id="", creator_id=who, amount=n, provider="razorpay", status="paid", paid_at=start), db.add(x), db.flush())[0]      # noqa: E731
        tip = pay("tip", 10_000, "usr_riya"); J.on_creator_sale(db, tip, "tip", 9_200, 800)                                  # a tip: 92 to the creator, 8 for us
        plan = pay("service", 5_000); J.on_platform_sale(db, plan, "service")                                               # a service of ours
        top = pay("ad_topup", 20_000); top.ref_id = "adv_day"; J.on_ad_topup(db, top); J.on_ad_spend(db, "adv_day", 6_000, N("s"), "c1"); J.on_ad_refund(db, "adv_day", 1_000, N("r"), "c1", "shown wrongly")
        J.on_refund(db, plan, N("rf"), 2_000, 0, 2_000, "service")                                                          # a part of the service goes back
        J.on_adjustment(db, "usr_riya", 300, N("adj"), "anu", "goodwill"); J.on_payout(db, N("po"), "usr_riya", 9_000, True, "UTR9")
        o, p = order(db, shop, offers=[{"id": "o", "on": True, "by": "loopvib", "amount": 3000}]); step(db, o, p, "packed", "delivered"); done(db, job(db, p, shop, u))      # an order with our offer, brought by a delivery person
        SP.money_back(db, p.id, {"p1": 1}, "One was spoilt", "day-1", "u1"); SP.send_driver(db, u, N("UTR"), "anu")
        r = db.scalar(select(S.ShopSettlement).where(S.ShopSettlement.part_id == p.id)); r.state = "ready"; db.flush(); left = r.amount; SP.send(db, shop["id"], N("UTR"), "anu")
        J.on_settlement(db, "razorpay", N("setl"), 30_000, 600, 108, "anu")                                                  # the company pays out, less its fee
        d = day(); assert r.sums["gift"] == 1_500      # half of what was bought went back, and half of our offer with it
        assert sum(d.values()) == 0 and "driver_payable" not in d and "shop_payable" not in d and d["offer_funding"] == 1_500 and d["adjustments_expense"] == 300
        assert d["creator_payable"] == -(9_200 + 300 - 9_000) and d["advertiser_wallet"] == -(20_000 - 6_000 + 1_000) and d["revenue_ads"] == -5_000 and d["shop_delivery_cost"] == 700
        job_out = -sum(int(n) for n, in db.execute(select(L.amount).join(E, E.id == L.entry_id).where(E.kind == "shop_job_pay", E.ref == u, L.account == "gateway_clearing"))); assert d["bank"] == -9_000 + 30_000 - 708 - (700 - job_out)
        assert d["gateway_clearing"] == 10_000 + 5_000 + 20_000 - 2_000 + o.total - left - job_out - 30_000 and d["gateway_fees"] == 600 and d["gst_input_credit"] == 108
        pl = ST.profit_and_loss(db, start, M.now_ms() + 1, True); back = {x["account"]: x["amount"] for x in pl["givenBack"]}; assert back["revenue_ads"] == 1_000 and back["revenue_commission"] >= 2_000 and pl["totalGivenBack"] == sum(back.values())
        bs, before = ST.balance_sheet(db, M.now_ms() + 1, True), -sum(n for a, n in was.items() if J.ACCOUNTS[a] in ("revenue", "expense")); assert bs["balanced"] and bs["profitKept"] == before + pl["profit"] and MS.book_issues(db) == []; db.rollback()
