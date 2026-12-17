"""Saving without the watermark (owner's yes 16 Dec): OFF, none free until the admin says so, by plan, by price, by pack, and a rule for one person."""
import pytest
from sqlalchemy import select
from app import maker as K, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_maker import RULE
from tests.test_service_credits import buy_pack, sandbox as _sandbox      # noqa: F401
from tests.test_maker_pay import have
sandbox = _sandbox
pytestmark = pytest.mark.usefixtures("dated")
CLEAN = {**RULE, "freePerDay": 0, "perMonth": 0, "pack": None}; SLAB = {"type": "per_unit", "unit": 500}


@pytest.fixture
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("mediaDownloads", "cleanSaves"): monkeypatch.setitem(BASE["features"], k, True)

@pytest.fixture
def money(monkeypatch, sandbox):      # noqa: F811
    from app import routes_money
    monkeypatch.setattr(routes_money, "settings", lambda db, _f=routes_money.settings: {**_f(db), "money": True})

def rule(client, admin, **k):
    r = client.put("/admin/maker", headers=admin, json={"design": RULE, "story": RULE, "clean": {**CLEAN, **k}})
    if r.status_code == 202:
        from tests.test_makerchecker import finance_staff
        r = client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", headers=finance_staff(client), json={}); assert r.json()["status"] == "executed", r.text
        return
    assert r.status_code == 200, r.text

def post(name="cln1", n=1):
    with SessionLocal() as db:
        p = M.Post(author_id="usr_admin", kind="photo", text="x", media=[{"url": f"/media/{name}{i}.jpg", "kind": "image"} for i in range(n)]); db.add(p); db.flush()
        db.merge(M.KV(ns="mediadl", key=p.id, value={"downloads": True})); db.commit(); return p.id

def save(client, h, pid, item=0, pay=None, idem="clean-0001"): return client.post(f"/posts/{pid}/clean-save", headers=h, json={"item": item, "payPaise": pay, "idem": idem})
def clean(client, h, pid, item=0): return client.get(f"/posts/{pid}/download?clean=1&item={item}", headers=h).status_code
def offer(client, h, pid): return client.get(f"/posts/{pid}/download-settings", headers=h).json().get("cleanOffer")


def test_off_and_then_nothing_until_the_admin_says_so(client, riya, admin, monkeypatch, on):
    pid = post()
    with monkeypatch.context() as m: m.setitem(BASE["features"], "cleanSaves", False); assert save(client, riya, pid).status_code == 403 and offer(client, riya, pid) is None
    r = save(client, riya, pid); assert r.status_code == 429 and "plan" in r.json()["detail"] and offer(client, riya, pid) is None and clean(client, riya, pid) == 402


def test_free_ones_count_once_for_one_file(client, riya, admin, on):
    rule(client, admin, freePerDay=5, perMonth=1); pid = post(n=2); assert offer(client, riya, pid)["freeLeft"] == 1
    assert save(client, riya, pid).status_code == 200 and clean(client, riya, pid) == 200
    assert save(client, riya, pid, idem="clean-0002").json()["clean"] is None      # the same file again: nothing counted
    assert save(client, riya, pid, 1, idem="clean-0003").status_code == 429 and clean(client, riya, pid, 1) == 402      # the month's one is used; a refusal unlocks nothing


def test_paid_at_the_price_they_saw_and_once(client, riya, admin, on, money):
    rule(client, admin, paid=True, slab=SLAB); pid = post(n=2); buy_pack(client, riya); start = have()
    r = save(client, riya, pid); assert r.status_code == 402 and r.json()["detail"]["paise"] == 500 and clean(client, riya, pid) == 402 and have() == start
    assert save(client, riya, pid, pay=300).status_code == 402 and have() == start
    assert save(client, riya, pid, pay=500).status_code == 200 and save(client, riya, pid, pay=500).status_code == 200 and have() == start - 500 and clean(client, riya, pid) == 200


def test_a_pack_is_paid_once_used_one_by_one_and_gone_when_refunded(client, riya, admin, on, money):
    rule(client, admin, paid=True, slab=SLAB, pack={"n": 2, "paise": 800}); pid = post(n=4); buy_pack(client, riya); start = have()
    buy = lambda pay, idem="pack-00001": client.post("/maker/pack", headers=riya, json={"tool": "clean", "payPaise": pay, "idem": idem})      # noqa: E731
    assert buy(700).status_code == 402 and buy(800).json()["credits"] == 2 and buy(800).json()["credits"] == 2 and have() == start - 800
    assert save(client, riya, pid, 0, idem="clean-0001").json()["clean"]["credits"] == 1 and have() == start - 800
    with SessionLocal() as db: o = db.scalar(select(M.Order).where(M.Order.user_id == "usr_riya", M.Order.amount == 800)); o.status = "refunded"; db.commit()
    assert save(client, riya, pid, 1, idem="clean-0002").status_code == 402 and clean(client, riya, pid, 1) == 402


def test_a_rule_for_one_person(client, riya, admin, on):
    pid = post(n=2); u = "/admin/clean-saves/person/usr_riya"; assert client.put(u, json={"rule": "free"}, headers=riya).status_code == 403
    assert client.put(u, json={"rule": "free"}, headers=admin).json()["rule"] == "free" and offer(client, riya, pid)["unlimited"] is True and save(client, riya, pid).status_code == 200
    rule(client, admin, freePerDay=9); client.put(u, json={"rule": "closed"}, headers=admin); assert save(client, riya, pid, 1, idem="clean-0009").status_code == 403 and offer(client, riya, pid) is None
    client.put(u, json={"rule": ""}, headers=admin); assert client.get(u, headers=admin).json()["rule"] == "" and save(client, riya, pid, 1, idem="clean-0009").status_code == 200


def test_the_creator_still_decides(client, riya, admin, on):
    rule(client, admin, freePerDay=9); pid = post()
    with SessionLocal() as db: db.merge(M.KV(ns="mediadl", key=pid, value={"downloads": False})); db.commit()
    assert save(client, riya, pid).status_code == 404 and clean(client, riya, pid) == 403
