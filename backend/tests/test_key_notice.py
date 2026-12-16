"""REST_23 K: staff are told once before the last day of a key, on it, and after it. OFF by default, never a value."""
import datetime as dt
from sqlalchemy import select
from app import key_notice as K, models as M
from app.db import SessionLocal


def _to(words):
    with SessionLocal() as db: return [n.user_id for n in db.scalars(select(M.Notice).where(M.Notice.title.contains(words)))]

def _tell():
    with SessionLocal() as db: return K.tell(db)


def test_each_stage_is_told_once(client, admin, riya, monkeypatch):
    me = client.get("/me", headers=admin).json(); her = client.get("/me", headers=riya).json()["id"]; end = K.today() + dt.timedelta(days=60)
    client.put("/admin/integrations", headers=admin, json={"razorpay": {"keyId": "rzp_test_abc", "keySecret": "very-secret-value-9876"}})
    put = lambda kid, day: client.put(f"/admin/keys/{kid}/care", headers=admin, json={"reason": "yearly check", "lastDay": day.isoformat(), "person": me["handle"]}).status_code      # noqa: E731
    assert put("razorpay", end) == 200 and put("payu", end) == 200                              # payu is empty: nothing to say about it
    at = lambda n: monkeypatch.setattr(K, "today", lambda: end - dt.timedelta(days=n))          # noqa: E731
    at(10); off = _tell(); assert off == 0 and not _to("ends in")                              # the switch is OFF
    assert client.put("/admin/config/base", headers=admin, json={"features": {"keyNotices": True}}).status_code == 200
    at(60); early = _tell(); assert early == 0
    for n, words in ((10, "ends in 10 days"), (0, "today is its last day"), (-2, "its last day has passed")):
        at(n); got = (_tell(), _tell()); assert got == (1, 0)
        to = _to(words); assert to.count(me["id"]) == 1 and her not in to
    assert not _to("PayU") and not _to("very-secret")
    end2 = end + dt.timedelta(days=5); assert put("razorpay", end2) == 200                      # a new date starts again
    again = _tell(); assert again == 1
