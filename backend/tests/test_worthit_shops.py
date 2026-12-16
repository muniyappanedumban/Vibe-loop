"""Find in a shop: the list's rules, and that a shop always needs a second person and never loses Our Apps' own rows."""
import pytest
from fastapi import HTTPException
from app import models as M, worthit_shops as S
from app.db import SessionLocal

OK = "https://shop.example/search?q={q}"
BODY = {"name": "Sample shop", "search": OK, "enabled": True, "reason": "test row"}

def test_only_the_name_goes_in():
    assert S.build(OK, "A & B/c") == ("https://shop.example/search?q=A%20%26%20B%2Fc", "shop.example")
    assert S.build("https://shop.example/s/{q}", "a?b#c")[0] == "https://shop.example/s/a%3Fb%23c"

@pytest.mark.parametrize("bad", ["", "http://shop.example/?q={q}", "https://{q}.example/", "https://shop.example{q}/", "https://shop.example/", "https://shop.example/{q}/{q}", "https://shop.example/#{q}",
                                 "https://shop.example/?q={q}&tag=me-21", "https://shop.example/?q={q}&utm_source=v", "https://u@shop.example/?q={q}", "https://127.0.0.1/?q={q}", "https://bit.ly/{q}", "https://shop.example/{x}?q={q}", "javascript:{q}"])
def test_refused_address(bad):
    with pytest.raises(HTTPException): S.search_address(bad)

def test_a_wrong_row_is_left_out_and_the_others_stay():
    rows = {"a": {"name": "A", "search": OK, "enabled": True, "order": 2}, "b": {"name": "B", "search": "https://b.example/?q={q}", "enabled": True, "order": 1}, "c": {"name": "C", "search": "http://c.example/{q}", "enabled": True},
            "d": {"name": "D", "search": OK}, "e": {"name": "E", "search": OK, "enabled": "yes"}}
    assert [x["id"] for x in S.shops_for(rows, "Thing", lambda s: True)] == ["b", "a"]
    assert S.shops_for(rows, "Thing", lambda s: False) == [] and S.shops_for(rows, "x", lambda s: True) == []

@pytest.fixture()
def kept(client):
    with SessionLocal() as s: old = {r.key: r.value for r in s.query(M.KV).filter(M.KV.ns == "app_family")}
    yield
    with SessionLocal() as s:
        s.query(M.KV).filter(M.KV.ns == "app_family").delete()
        for k, v in old.items(): s.add(M.KV(ns="app_family", key=k, value=v))
        s.commit()

def test_a_shop_always_needs_the_second_person(client, admin, riya, kept):
    with SessionLocal() as s: s.merge(M.KV(ns="app_family", key="policy", value={"secondPerson": False})); s.commit()
    assert client.put("/admin/app-family/shops/sample", headers=riya, json=BODY).status_code == 403
    assert client.put("/admin/app-family/shops/sample", headers=admin, json={**BODY, "search": "https://shop.example/"}).status_code == 400
    c = client.put("/admin/app-family/shops/sample", headers=admin, json=BODY); assert c.status_code == 200 and c.json()["needsSecond"] is True
    assert client.post(f"/admin/app-family/changes/{c.json()['id']}/approve", headers=admin, json={}).status_code == 403
    assert client.get("/admin/app-family", headers=admin).json()["live"]["shops"] == {}

def test_the_other_rows_stay(client, admin, kept):
    """An approved app change must not drop the shops, nor the other way round."""
    from app import routes_app_family as F
    with SessionLocal() as s: s.merge(M.KV(ns="app_family", key="live", value={"section": {}, "apps": {"retired1": {"name": "Retired listing"}}, "shops": {"sample": {**BODY}}})); s.merge(M.KV(ns="app_family", key="policy", value={"secondPerson": False})); s.commit()
    c = client.put("/admin/app-family/apps/nxaride", headers=admin, json={"name": "NXA Ride", "reason": "test row"}).json()
    assert client.post(f"/admin/app-family/changes/{c['id']}/approve", headers=admin, json={}).status_code == 200
    with SessionLocal() as s: v = F.live(s)
    assert set(v["apps"]) == {"retired1"} | {x[0] for x in F.OWN_APPS} and v["apps"]["retired1"]["name"] == "Retired listing" and set(v["shops"]) == {"sample"}
    d = client.request("DELETE", "/admin/app-family/shops/sample?reason=test+row", headers=admin).json(); assert d["needsSecond"] is True and d["kind"] == "shop_remove"
