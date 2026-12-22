"""Attack tests: bills in one list (REST_23 Z3, own_bills.py) and counted views (view_quality.py). What a person may try against them."""
from sqlalchemy import select
from app import models as M
from app.db import SessionLocal
from tests.test_own_bills import AT, bill, put, turn
from tests.test_shop_orders import shop as real  # noqa: F401
from tests.test_view_quality import marks, on, ping, video, back  # noqa: F401


def test_a_bill_cannot_go_on_the_tab_of_a_chat_i_am_not_in(real, monkeypatch):  # noqa: F811
    turn(monkeypatch); x = real; c = x.c; uid, other = (c.get("/me", headers=h).json()["id"] for h in (x.buyer, x.other)); bid = put(uid, total=2000, at=AT + 11)
    with SessionLocal() as db: cv = M.Conv(members=[other, "u_someone"], group=True); db.add(cv); db.commit(); cid = cv.id
    r = c.post(f"/me/all-bills/food/{bid}/share", headers=x.buyer, json={"convId": cid}); assert r.status_code in (403, 404), r.text
    assert next(i for i in c.get("/me/all-bills?month=2031-03", headers=x.buyer).json()["items"] if i["id"] == bid)["shared"] is None      # nothing kept from the refused try
    with SessionLocal() as db: assert db.scalars(select(M.Tab).where(M.Tab.conv_id == cid)).all() == []

def test_a_test_or_money_back_bill_has_nothing_to_share(real, monkeypatch):  # noqa: F811
    turn(monkeypatch); x = real; c = x.c; uid, other = (c.get("/me", headers=h).json()["id"] for h in (x.buyer, x.other)); pid, _ = bill(x, 1000, 3000)      # more back than paid
    with SessionLocal() as db: cv = M.Conv(members=[uid, other], group=False); db.add(cv); db.commit(); cid = cv.id
    assert c.post(f"/me/all-bills/shop/{pid}/share", headers=x.buyer, json={"convId": cid}).status_code == 409

def test_another_persons_bill_by_its_number(real, monkeypatch):  # noqa: F811
    turn(monkeypatch); x = real; c = x.c; uid = c.get("/me", headers=x.buyer).json()["id"]; bid = put(uid, at=AT + 12)
    assert c.get("/me/all-bills/file?month=2031-03&source=food", headers=x.other).status_code == 404
    assert c.put("/me/all-bills/office", headers=x.other, json={"on": True, "ids": [f"food:{bid}"]}).status_code == 404
    assert c.get("/me/all-bills?month=2031-03", headers=x.buyer).json()["items"][0]["office"] is False

def test_a_person_cannot_change_the_rules_or_decide_a_day(client, riya, on):  # noqa: F811
    assert client.get("/admin/counted-views/rules", headers=riya).status_code == 403
    assert client.put("/admin/counted-views/rules", headers=riya, json={"values": {"minSec": 1}, "reason": "make it easy"}).status_code == 403
    assert client.get("/admin/counted-views", headers=riya).status_code == 403
    assert client.post("/admin/counted-views/p/2031-01-01", headers=riya, json={"count": True, "note": "count it please"}).status_code == 403

def test_the_same_video_many_times_in_one_batch_counts_once(client, riya, on):  # noqa: F811
    video("cva1"); back(30); r = client.post("/me/views", headers=riya, json={"items": [{"postId": "cva1", "watchMs": 30_000}] * 5}); assert r.status_code == 200, r.text
    assert len(marks("cva1")) <= 1

def test_a_negative_or_huge_time_counts_nothing(client, riya, on):  # noqa: F811
    video("cva2"); r = client.post("/me/views", headers=riya, json={"items": [{"postId": "cva2", "watchMs": -50_000}]}); assert r.status_code in (200, 422)
    r = client.post("/me/views", headers=riya, json={"items": [{"postId": "cva2", "watchMs": 10**9}]}); assert r.status_code in (200, 422); assert marks("cva2") == []      # a moment is not a day
