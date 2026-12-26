"""Many rows at once in the shop desks (adminBulk, OFF): which rows and which words; the change itself goes through the desk's own address."""
from app import shop_admin as SA
from app.config_resolver import BASE
from tests.test_shop_admin import DPI, R, stores, u  # noqa: F401
from tests.test_admin_roles import as_role
C = "/admin/shop/desk-cards/"

def test_only_words_for_many_and_never_money(client, admin, riya, stores, monkeypatch):      # noqa: F811
    monkeypatch.setitem(BASE["features"], "shop", True); ask = lambda k="sellers", ids=("s1", "s2", "gone"), h=admin: client.post(C + k, json={"ids": list(ids)}, headers=h)      # noqa: E731
    assert ask().status_code == 404 and client.get("/admin/shop/desks/sellers", headers=admin).json()["many"] is False      # off
    monkeypatch.setitem(BASE["features"], "adminBulk", True); assert client.get("/admin/shop/desks/sellers", headers=admin).json()["many"] is True
    assert [(x["id"], x["actions"]) for x in ask().json()["items"]] == [("s1", []), ("s2", [])]      # a yes about a store is given one by one
    monkeypatch.setattr(SA.DESKS["sellers"], "one", lambda db, a, rid: {"title": rid, "place": {"state": "TN"}, "actions": [{"key": "yes", "name": "Yes"}, {"key": "off", "name": "Off"}, {"key": "remove", "name": "Remove", "seen": "x"}]})
    assert [x["key"] for x in ask().json()["items"][0]["actions"]] == ["off"]
    assert ask(ids=()).status_code == 422 and ask(ids=[str(i) for i in range(101)]).status_code == 422 and ask("history").status_code == 404 and ask(h=riya).status_code == 403
    monkeypatch.setattr(SA.DESKS["sellers"], "area", "shop_money"); assert ask().status_code == 404

def test_no_money_desk_and_no_yes_or_no_among_many():
    for d in SA.DESKS.values(): assert not (SA.many_ok(d) and (d.area == "shop_money" or d.key in SA.NOT_MANY)), d.key
    assert not SA.MANY & {"yes", "no", "hold", "free", "paid", "warn", "allow", "never", "stop"}
