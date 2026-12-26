"""Settlements (shopSettle): sending days, holds, corrections by two people, payments that came back, questions and statements. The books add up after every step."""
import threading
import pytest
from sqlalchemy import func, select
from app import makerchecker as MC, models as M, models_shop as S, money_sending as MS, shop_pay as SP
from app.config_resolver import BASE
from app.db import SessionLocal
from app.journal import JournalEntry as E
from app.kvutil import kv_put
from tests.test_shop_pay import N, R, _act, _fresh, bank, books, on, order, shop, step      # noqa: F401

@pytest.fixture
def plus(on): on.setitem(BASE["features"], MS.PART, True); yield on      # noqa: F811

def ready(db, shop):      # noqa: F811
    o, p = order(db, shop); step(db, o, p, "packed", "delivered"); r = db.scalar(select(S.ShopSettlement).where(S.ShopSettlement.part_id == p.id)); r.state = "ready"; db.flush(); return r

def test_sending_days_are_the_next_ones_in_india():
    ms = lambda d, h=0: int(__import__("datetime").datetime(2026, 12, d, h, tzinfo=MS.IST).timestamp() * 1000)      # noqa: E731
    mon, two = MS.read_days("week", "Monday"), MS.read_days("month", "16, 1"); assert MS.read_days("day", "") is None and MS.next_day(None, 5) == 5
    assert MS.next_day(mon, ms(26, 14)) == ms(28) and MS.next_day(mon, ms(28)) == ms(28) and MS.next_day(mon, ms(28, 1)) == ms(28) + 7 * MS.DAY and MS.next_day(two, ms(2)) == ms(16)
    assert MS.next_day(MS.read_days("month", "31"), int(__import__("datetime").datetime(2027, 2, 3, tzinfo=MS.IST).timestamp() * 1000)) == int(__import__("datetime").datetime(2027, 2, 28, tzinfo=MS.IST).timestamp() * 1000)
    for how, w in (("week", "1"), ("week", "monkey"), ("month", "0"), ("month", ""), ("year", "1")):
        with pytest.raises(Exception): MS.read_days(how, w)

def test_off_nothing_is_shown_and_no_rule_works(client, admin, riya, shop):      # noqa: F811
    assert client.get("/admin/shop/desks/money-asks", headers=admin).status_code == 404 and not any(f["key"].endswith("How") for f in client.get("/admin/shop/desks/sending", headers=admin).json()["settings"])
    assert client.put("/admin/shop/desks/sending", headers=admin, json={"reason": R, "values": {"storeHow": "week", "storeOn": "Mon"}}).status_code == 400
    assert client.post(f"/shop/stores/{shop['id']}/money/ask", headers=riya, json={"text": "Where is it?", "key": N("ask")}).status_code == 404 and client.get(f"/shop/stores/{shop['id']}/money/sent", headers=riya).json()["on"] is False
    with SessionLocal() as db: ready(db, shop); assert MS.acts(db, "store", shop["id"]) == [] and MS.facts(db, "store", shop["id"]) == []; db.rollback()

def test_days_for_all_and_for_one_store(client, admin, shop, plus):      # noqa: F811
    put = lambda **v: client.put("/admin/shop/desks/sending", headers=admin, json={"reason": R, "values": v}).status_code      # noqa: E731
    try:
        assert put(storeHow="week", storeOn="frog") == 422 and put(storeHow="week", storeOn="Fri", driverHow="month", driverOn="1, 16") == 200
        with SessionLocal() as db:
            r = ready(db, shop); assert MS.dt.datetime.fromtimestamp(r.sums["comes"] / 1000, MS.IST).weekday() == 4 and MS.words(MS.days_of(db, "driver")) == "On day 1, 16 of the month"
            assert MS.own_days(db, shop["id"], "day", "") == "Every day" and MS.days_of(db, "store", shop["id"]) is None and MS.days_of(db, "store", "other")["on"] == [4]
            assert MS.own_days(db, shop["id"], "all", "") and MS.days_of(db, "store", shop["id"])["on"] == [4]; db.rollback()
    finally:
        with SessionLocal() as db: db.query(M.KV).filter_by(ns="shop", key="sendon").delete(); db.commit()

def test_a_hold_stops_all_money_until_it_ends(client, admin, riya, shop, plus):      # noqa: F811
    sid = shop["id"]
    with SessionLocal() as db: ready(db, shop); bank(db, shop["owner"]); db.commit()
    assert _act(client, admin, "to-stores", sid, "stop").status_code == 200; d = client.get(f"/admin/shop/desks/to-stores/{sid}", headers=admin).json(); keys = {a["key"] for a in d["actions"]}; assert "sent" not in keys and "go" in keys
    assert client.get(f"/shop/stores/{sid}/money/sent", headers=riya).json()["hold"]["why"]
    plus.setitem(BASE["features"], MS.PART, False)      # a hold that is there goes on, and can still end
    with SessionLocal() as db:
        with pytest.raises(Exception, match="is held"): SP.send(db, sid, N("UTR"), "anu")
        db.rollback()
    assert _act(client, admin, "to-stores", sid, "go").status_code == 200
    with SessionLocal() as db: assert SP.send(db, sid, N("UTR"), "anu") > 0; db.rollback()

def test_a_payment_that_came_back_is_ready_again_and_the_books_add_up(client, admin, riya, shop, plus):      # noqa: F811
    sid = shop["id"]
    with SessionLocal() as db:
        ref = N("UTR"); bank(db, shop["owner"]); r = ready(db, shop); pid = r.part_id; before = books(db, sid); n = SP.send(db, sid, ref, "anu"); own = r.sums["sent"]; assert MS.came_back(db, "store", sid, ref, "Account closed", "anu") == n
        assert r.state == "ready" and r.amount == own and r.sums["sent"] == 0 and books(db, sid) == before
        with pytest.raises(Exception, match="already"): MS.came_back(db, "store", sid, ref, "Again", "anu")
        with pytest.raises(Exception, match="used before"): SP.send(db, sid, ref, "anu")
        two = N("UTR"); assert SP.send(db, sid, two, "anu") == n and [x["state"] for x in MS.sends(db, "store", sid) if x["ref"] in (ref, two)].count("back") == 1 and MS.statement(db, "store", sid, two)["total"][2] == SP.PA.rupees(n); db.commit()
    for f in ("csv", "pdf", "xlsx"): assert client.get(f"/shop/stores/{sid}/money/statement", headers=riya, params={"ref": two, "format": f}).status_code == 200
    assert client.get(f"/shop/stores/{sid}/money/statement", headers=riya, params={"ref": "nothing"}).status_code == 404 and pid

def test_a_drivers_pay_comes_back_and_goes_again(shop, plus):      # noqa: F811
    from app.models_shop_drivers import ShopJob as J
    with SessionLocal() as db:
        u = _fresh(db); bank(db, u); o, p = order(db, shop); j = J(order_ref=p.id, work="stores", store_id=shop["id"], driver_id=u, state="delivered", pay_paise=700, over_at=1); db.add(j); db.flush(); a, b = N("UTR"), N("UTR"); state = lambda: SP.driver_rows(db, u, 0, M.now_ms())[0]      # noqa: E731
        MS.fix(db, "driver", u, 300, "A job was counted too low", N("fix"), "x", "y"); assert SP.send_driver(db, u, a, "anu") == 1000 and state()["reference"] == a
        assert MS.came_back(db, "driver", u, a, "Wrong account", "anu") == 1000 and state()["state"] == "Ready" and books(db, u) == {"adjustments_expense": 300, "driver_payable": -300}
        assert SP.send_driver(db, u, b, "anu") == 1000 and state()["reference"] == b and "driver_payable" not in books(db, u) and MS.fixes(db, "driver", u) == []
        assert MS.statement(db, "driver", u, b)["rows"][-1][1].startswith("Correction") and {x["ref"]: x["amount"] for x in MS.sends(db, "driver", u)} == {a: 1000, b: 1000}; db.rollback()

def test_a_correction_needs_a_second_person_and_is_written_once(client, admin, shop, plus):      # noqa: F811
    sid = shop["id"]; r = _act(client, admin, "to-stores", sid, "fix", way="less", amount=500); assert r.status_code == 202, r.text
    with SessionLocal() as db:
        q = db.get(MC.ApprovalRequest, r.json()["request"]["id"]); assert q.target == "shop.moneyfix" and MS.fixes(db, "store", sid) == []
        p = q.payload; row = ready(db, shop); bank(db, shop["owner"]); had = sum(x.amount for x in SP.ready_rows(db, sid)); assert MS.fix(db, "store", sid, p["n"], p["reason"], p["no"], "a", "b") == -500 == MS.fix(db, "store", sid, p["n"], p["reason"], p["no"], "a", "b") and row
        assert db.scalar(select(func.count()).select_from(E).where(E.idem == f"shopfix:{p['no']}")) == 1 and SP.send(db, sid, N("UTR"), "anu") == had - 500 and MS.fixes(db, "store", sid) == []; books(db); db.rollback()
    assert _act(client, admin, "to-stores", sid, "fix", way="more", amount=0).status_code == 422

def test_two_people_send_at_the_same_moment_and_one_does(shop, plus):      # noqa: F811
    with SessionLocal() as db: r = ready(db, shop); rid = r.id; bank(db, shop["owner"]); db.commit()
    out, go = [], threading.Barrier(2)
    def one(i):
        with SessionLocal() as db:
            go.wait()
            try: out.append(SP.send(db, shop["id"], f"{N('UTR')}{i}", "anu")); db.commit()
            except Exception as e: db.rollback(); out.append(getattr(e, "status_code", str(e)))
    ts = [threading.Thread(target=one, args=(i,)) for i in range(2)]; [t.start() for t in ts]; [t.join(30) for t in ts]
    assert len(out) == 2 and out.count(409) == 1
    with SessionLocal() as db: assert db.get(S.ShopSettlement, rid).state == "paid"

def test_a_question_is_asked_once_answered_by_staff_and_goes_with_the_person(client, admin, riya, shop, plus):      # noqa: F811
    sid, k = shop["id"], N("ask"); body = {"text": "Why is it less than last week?", "key": k}; a = client.post(f"/shop/stores/{sid}/money/ask", headers=riya, json=body); assert a.status_code == 200, a.text
    cid = a.json()["id"]; assert client.post(f"/shop/stores/{sid}/money/ask", headers=riya, json=body).json()["id"] == cid and client.post(f"/shop/stores/{sid}/money/ask", headers=admin, json={**body, "key": N("ask")}).status_code in (403, 404)
    assert client.get(f"/shop/cases/{cid}", headers=riya).status_code == 404 and cid not in client.get("/shop/cases", headers=riya).text and client.get(f"/admin/shop/desks/warnings/{cid}", headers=admin).status_code == 404
    assert cid in client.get("/admin/shop/desks/money-asks", headers=admin).text and _act(client, admin, "money-asks", cid, "take").status_code == 200 and _act(client, admin, "money-asks", cid, "note", text="staff only words").status_code == 200
    assert _act(client, admin, "money-asks", cid, "yes").status_code == 200 and _act(client, admin, "money-asks", cid, "yes").status_code == 409
    got = client.get(f"/shop/stores/{sid}/money/sent", headers=riya); assert next(x for x in got.json()["asks"] if x["id"] == cid)["answer"] and "staff only words" not in got.text
    with SessionLocal() as db: MS.erase(db, shop["owner"]); db.flush(); c = db.get(S.ShopCase, cid); assert c.reason == "" and c.notes is None; db.rollback()
