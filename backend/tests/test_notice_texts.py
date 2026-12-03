"""C/77: staff change the words of notices; the amount and the date can't be lost."""
import pytest
from app import models as M, models_ads as A, notice_words as NW
from app.db import SessionLocal
from sqlalchemy import select


def test_words_change_and_go_back(client, admin, riya):
    assert client.get("/admin/notice-words", headers=riya).status_code == 403
    with SessionLocal() as db: first = NW.say(db, "plan.soon", date="4 Dec")
    assert first == ("Your plan renews soon", "Renew before 4 Dec to keep your perks.")
    put = lambda **b: client.put("/admin/notice-words/plan.soon", headers=admin, json={"reason": "clearer", **b})  # noqa: E731
    assert put(title="Renew", body="Soon").status_code == 422 and put(title="Renew", body="By {date} {amount}").status_code == 422      # the date is needed; there is no amount
    assert put(title="Renew by {date}", body="").status_code == 200
    with SessionLocal() as db: assert NW.say(db, "plan.soon", date="4 Dec") == ("Renew by 4 Dec", "")
    row = next(x for x in client.get("/admin/notice-words", headers=admin).json()["items"] if x["key"] == "plan.soon")
    assert row["changed"] and row["first"]["title"] == "Your plan renews soon" and row["values"] == ["date"]
    assert client.delete("/admin/notice-words/plan.soon?reason=undo", headers=admin).status_code == 200
    with SessionLocal() as db: assert NW.say(db, "plan.soon", date="4 Dec") == first
    assert client.put("/admin/notice-words/nothing", headers=admin, json={"title": "abc", "reason": "abc"}).status_code == 404


def test_what_a_person_typed_is_not_filled_in_and_a_broken_row_falls_back():
    with SessionLocal() as db:
        assert "{amount}" in NW.say(db, "ads.paused", campaign="{amount}", amount="₹5")[1]
        db.merge(M.KV(ns=NW.NS, key="payout.sent", value={"title": "Sent", "body": "no amount"})); db.flush()
        assert NW.say(db, "payout.sent", amount="₹5", reference=" · ref 1") == ("Payout sent", "₹5 · ref 1"); db.rollback()


def test_the_two_new_notices_are_off_and_told_once(client, admin, monkeypatch):
    from app import realtime
    from app.price_book import ServiceQuote
    with SessionLocal() as db:
        u = db.scalar(select(M.User).where(M.User.role == "creator", M.User.id.not_in(select(A.Advertiser.owner_id))).limit(1)); now = M.now_ms()
        q = lambda i, at, **k: ServiceQuote(id=i, user_id=u.id, book_version=1, lines=[], subtotal=5000, total=5000, expires_at=now + 5 * 60_000, at=at, **k)  # noqa: E731
        db.add_all([q("qte_nw", now), q("qte_nv", now - 5), q("qte_nu", now - 9)])      # looked three times: told once
        db.add(A.Advertiser(id="adv_nw", owner_id=u.id, business_name="NW", email="nw@demo.vibeloop.app", category="other")); db.flush()
        for i, spent in (("a", 80), ("b", 79)): db.add(A.Campaign(id="cmp_nw" + i, advertiser_id="adv_nw", name="NW " + i, budget=100, spent=spent, start_at=now, end_at=now + 10**8, status="active"))
        db.commit(); uid = u.id
        mine = lambda: [n.title for n in db.scalars(select(M.Notice).where(M.Notice.user_id == uid, M.Notice.title.in_([NW.WORDS["quote.ending"][1], NW.WORDS["ads.budget"][1]])))]  # noqa: E731
        NW.remind(db); db.commit(); assert mine() == []      # OFF unless staff turn it on
        real = realtime.feature; monkeypatch.setattr(realtime, "feature", lambda d, p, k, *a: True if k == "moneyReminders" else real(d, p, k, *a))
        NW.remind(db); NW.remind(db); db.commit(); assert sorted(mine()) == sorted([NW.WORDS["quote.ending"][1], NW.WORDS["ads.budget"][1]])
        db.add_all([q("qte_n1", now + 5), q("qte_n2", now + 9, order_id="ord_x")]); NW.remind(db); db.commit(); assert len(mine()) == 2      # paid through a newer one: nothing more
