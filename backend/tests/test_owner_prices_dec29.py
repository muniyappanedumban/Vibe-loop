"""Amounts the owner allowed on 29 Dec 2026, and the pages of the panel that read them. Allowed isn't live: a second person still publishes."""
import pytest
from fastapi import HTTPException
from app import price_book as PB
from app.db import SessionLocal

CHECK, BUDGET, CPM = "jobs.professional_verification_review", "ads.minimum_campaign_budget", "ads.cpm_per_1000_valid_impressions"


def test_the_check_may_cost_49_and_no_other_service(client):
    PB.check_live("jobs", CHECK, 4900, True); PB.check_live("jobs", CHECK, 900, True)
    for code, n in ((CHECK, 5000), (CHECK, 0), ("jobs.internship_requirement_posting", 4900)):
        with pytest.raises(HTTPException) as e: PB.check_live("jobs", code, n, True)
        assert e.value.status_code == 409


def test_two_ad_amounts_may_be_the_new_or_the_old_one(client):
    for code, ok, no in ((BUDGET, (5000, 10000), (7500, 9900, 20000)), (CPM, (2000, 15000), (5000, 14900, 30000)), ("ads.cpc_per_valid_click", (200,), (300,))):
        for n in ok: PB.check_live("ads", code, n, True); assert PB._in_range("ads", code, n)
        for n in no:
            with pytest.raises(HTTPException): PB.check_live("ads", code, n, True)
            assert not PB._in_range("ads", code, n)


def test_reading_the_book_changes_neither_the_old_nor_the_new_amount(client):
    with SessionLocal() as db:
        PB.ensure(db); was = {c: db.get(PB.PriceItem, c).price for c in (CHECK, BUDGET, CPM)}; assert was == {CHECK: 900, BUDGET: 5000, CPM: 2000}      # an update alone raises no price
        for c, n in ((CHECK, 4900), (BUDGET, 10000), (CPM, 15000)): db.get(PB.PriceItem, c).price = n
        db.flush(); v = PB.ensure(db); assert PB.ensure(db) == v and not PB._bad_lines(db)
        assert [db.get(PB.PriceItem, c).price for c in (CHECK, BUDGET, CPM)] == [4900, 10000, 15000]
        db.get(PB.PriceItem, BUDGET).price = 20000; db.flush(); PB.ensure(db); assert db.get(PB.PriceItem, BUDGET).price == 5000      # what nobody allowed is still put right
        db.rollback()


def test_a_draft_of_49_waits_for_a_second_person(client, admin):
    r = client.put(f"/admin/prices/{CHECK}", headers=admin, json={"price": 4900, "active": True}); assert r.status_code == 200, r.text
    i = next(x for x in client.get("/admin/prices", headers=admin).json()["items"] if x["code"] == CHECK); assert i["canBeLive"] and i["price"] == 900 and i["draft"]["price"] == 4900


def test_the_joining_desk_gives_every_kind_a_name(client, admin):
    ks = client.get("/admin/join", headers=admin).json()["kinds"]
    assert {"join", "second", "creator", "brand"} < {k["kind"] for k in ks} and len(ks) == 12 and all(k["name"] and k["code"] for k in ks)      # the panel stopped at the eight of Catering


def test_site_downloads_are_in_the_price_book(client, admin):
    assert len([x for x in client.get("/admin/prices", headers=admin).json()["items"] if x["section"] == "sites"]) == 5


def test_raji_says_whether_its_prices_are_only_samples(client, admin):
    from app import models as M
    with SessionLocal() as db: (r := db.get(M.KV, ("rji", "plans"))) and db.delete(r); db.commit()
    p = client.get("/admin/rji/plans", headers=admin).json()["plus"]; assert p["month"] == 19900 and p["saved"] is False
    r = client.put("/admin/rji/plans", headers=admin, json={"plus": {"on": True}}).json(); assert r["plus"]["saved"] is False      # a switch is no price
    r = client.put("/admin/rji/plans", headers=admin, json={"plus": {"month": 19900, "year": 199900}}).json(); assert r["plus"]["saved"] is True and r["pro"]["saved"] is False
    from app.pay_open import priced
    with SessionLocal() as db: assert priced(db)["rji"] is True


@pytest.mark.parametrize("desk,rupees", [("fees", 9900), ("driver-fees", 4900)])
def test_a_registration_fee_can_be_prepared_switched_off(client, admin, desk, rupees):
    path = f"/admin/shop/desks/{desk}/new"; d = client.get(path, headers=admin); assert d.status_code == 200, d.text
    a = d.json()["actions"]; assert len(a) == 1 and {"kind", "on", "amount"} <= {f["key"] for f in a[0]["fields"]}      # one thing to do, with its fields: the panel opens them at once
    r = client.post(path, headers=admin, json={"action": "add", "reason": "registration, once", "values": {"kind": "opening", "amount": rupees, "on": False}}); assert r.status_code == 200, r.text
