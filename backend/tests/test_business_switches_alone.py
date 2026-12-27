"""Each switch of a business's own tools and of a store's money page by itself: with every other one ON and this one OFF it is closed, with only this one ON it works,
and somebody who isn't of that business or store is refused. test_biz_growth and test_biz_kit turn theirs on together; test_biz_money looks at them only while they are OFF."""
import pytest
from app import models as M, models_shop as S
from app.biz_growth import KEYS as GROW
from app.biz_kit import KEYS as KIT
from app.biz_money import PARTS as STORE
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_biz_web_lists import owner, shop      # noqa: F401  (u4's checked business "Kaapi Kadai")
from tests.test_trust_safety import cfg
pytestmark = pytest.mark.usefixtures("dated")

RULE = {"id": "hi", "when": "referral_joined", "text": "Welcome, show this chat at the counter"}
ORG = {      # switch: (method, path, body, what is right)
    "bizReferral": ("PUT", "/org/referral", {"on": True, "offer": "10% off your first order"}, lambda r: r["on"] is True and r["people"] == []),
    "bizBuyers": ("GET", "/org/buyers", None, lambda r: r["items"] == []),
    "bizAutomation": ("PUT", "/org/automations", {"rules": [RULE]}, lambda r: r["rules"][0]["id"] == "hi" and r["sent"] == 0),
    "bizReorder": ("GET", "/org/reorder", None, lambda r: r["items"] == []),
    "bizHealth": ("GET", "/org/health", None, lambda r: r["of"] == 7),
    "bizSeasonTips": ("GET", "/org/season-tips", None, lambda r: r["tips"] == ["Stock sweets early"]),
    "bizCardKit": ("GET", "/org/card-kit", None, lambda r: r["name"] == "Kaapi Kadai"),
}
AT = "/shop/stores/sa_1"
SHOP = {
    "bizMorning": ("GET", f"{AT}/morning", None, lambda r: r["creditOpen"] == 25_000 and r["waiting"] == 0),
    "bizGstMonth": ("GET", f"{AT}/gst-month?month=2026-12", None, lambda r: r["total"] == {"taxable": 0, "gst": 0}),
    "bizClosing": ("GET", f"{AT}/closing", None, lambda r: r["cashWritten"] == 0 and r["gap"] == 0),
    "bizKhataNudge": ("POST", f"{AT}/khata/u5/remind", None, lambda r: r == {"sent": True, "open": 25_000}),
}


def test_every_switch_of_the_three_files_is_in_a_table(): assert set(ORG) == {*GROW, *KIT} and set(SHOP) == set(STORE)


def _alone(client, admin, key, every, more, call, good, wrong):
    say = lambda h: client.request(call[0], call[1], headers=h, json=call[2])      # noqa: E731
    me = owner(client)
    cfg(client, admin, {"features": {**more, **{k: k != key for k in every}}}); assert say(me).status_code == 404
    cfg(client, admin, {"features": {**more, **{k: k == key for k in every}}}); r = say(me); assert r.status_code == 200 and good(r.json()), r.text
    assert say(wrong).status_code in (403, 404) and say(None).status_code == 401
    return say, me


@pytest.mark.parametrize("key", sorted(ORG))
def test_a_business_switch_by_itself(client, admin, shop, riya, key):      # noqa: F811
    client.put("/admin/biz/season-tips", headers=admin, json={"months": {str(m): ["Stock sweets early"] for m in range(1, 13)}}); *call, good = ORG[key]
    nobody = login(client, "u5@demo.vibeloop.app")      # has no business
    say, me = _alone(client, admin, key, (*GROW, *KIT), {}, call, good, nobody)
    if key == "bizReferral":      # and the friend's side: one's own code is no use to oneself, a friend's works once
        code = client.post(f"/biz-referral/{shop}/code", headers=nobody).json()["code"]; use = lambda h: client.post(f"/biz-referral/use/{code}", headers=h).status_code      # noqa: E731
        assert (use(nobody), use(riya), use(riya)) == (409, 200, 409) and say(me).json()["people"][0]["joined"] == 1
    if key == "bizSeasonTips": assert client.put("/admin/biz/season-tips", headers=me, json={"months": {}}).status_code == 403      # the tips are the admin's


@pytest.mark.parametrize("key", sorted(SHOP))
def test_a_store_switch_by_itself(client, admin, shop, riya, key, monkeypatch):      # noqa: F811
    for k in ("shop", "shopKhata"): monkeypatch.setitem(BASE["features"], k, True)      # the shop itself opens only when its list of must-haves is done
    with SessionLocal() as db:
        db.add(S.ShopStore(id="sa_1", owner_id="u4", advertiser_id=shop, name="Kaapi Kadai", state="open", state_code="TN", district="Salem")); db.merge(M.KV(ns="shop_khata", key="sa_1", value={"u5": [{"amount": 25_000, "at": 1}]})); db.commit()
    assert all(BASE["features"][k] is False for k in SHOP); *call, good = SHOP[key]
    say, me = _alone(client, admin, key, STORE, {}, call, good, riya)
    if key == "bizKhataNudge":
        assert say(me).status_code == 429      # once in three days
        with SessionLocal() as db: n = db.query(M.Notice).filter_by(user_id="u5", title="Kaapi Kadai").all(); assert len(n) == 1 and "₹250.00" in n[0].body
