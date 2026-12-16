"""Guides of the shop: off at the start, a must-see one holds the next step until it was seen and answered, a change asks again, the lawyer's words wait."""
import pytest
from fastapi import HTTPException
from sqlalchemy import delete
from app import models as M, shop_guides as G
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_v6 import u  # noqa: F401
R = "checked for the test"; URL = "/admin/shop/desks/guides"
NEW = {"title": "Pack food right", "side": "store", "group": "food", "scene": "pack-food", "seconds": 30, "order": 1, "must": True, "before": "open", "ask": "Where does the slip go?", "answers": "Outside | Inside", "law": False}

@pytest.fixture(autouse=True)
def clean(client):
    def wipe():
        with SessionLocal() as db: db.execute(delete(M.KV).where((M.KV.ns == G.SEEN) | ((M.KV.ns == "shop") & M.KV.key.in_(("guides", "opening"))))); db.commit()
    wipe(); yield; wipe()

def act(client, h, rid, action, **v): return client.post(f"{URL}/{rid}", headers=h, json={"action": action, "reason": R, "values": v})
def only(client, h): return next(r["id"] for r in client.get(URL, headers=h).json()["rows"] if r["id"] != "new")

def test_a_guide_from_the_desk_to_the_store(client, admin, riya, monkeypatch):
    assert client.get("/shop/guides?side=store", headers=riya).status_code == 404
    for bad in ({"seconds": 500}, {"answers": "One"}, {"ask": None}, {"side": "x"}, {"scene": "../x"}, {"more": 1}): assert act(client, admin, "new", "add", **{**NEW, **bad}).status_code == 422, bad
    assert act(client, admin, "new", "add", **NEW).status_code == 200; i = only(client, admin)
    for k in ("shop", "shopGuides"): monkeypatch.setitem(BASE["features"], k, True)
    get = lambda: client.get("/shop/guides?side=store&kind=food", headers=riya).json()["guides"]  # noqa: E731
    assert get() == [] and act(client, admin, i, "on").status_code == 200 and [(g["id"], g["must"], g["seen"]) for g in get()] == [(i, True, False)] and client.get("/shop/guides?side=store&kind=xerox", headers=riya).json()["guides"] == []
    me = client.get("/me", headers=riya).json()["id"]
    def held():
        with SessionLocal() as db:
            try: G.must_see(db, db.get(M.User, me), "store", "open", "food"); return False
            except HTTPException as e: return e.status_code == 409 and e.detail["guides"] == [i]
    assert held() and client.post(f"/shop/guides/{i}/seen", headers=riya, json={"answer": 1}).status_code == 409 and held()
    assert client.post(f"/shop/guides/{i}/seen", headers=riya, json={"answer": 0}).status_code == 200 and not held()
    assert act(client, admin, i, "change", **{**NEW, "title": "Pack food well"}).status_code == 200 and held()      # changed: seen again
    assert client.put(URL, headers=admin, json={"values": {"again": False}, "reason": R}).status_code == 200 and not held()

def test_the_lawyers_words_and_the_most_of_a_group(client, admin):
    act(client, admin, "new", "add", **{**NEW, "law": True}); i = only(client, admin); r = act(client, admin, i, "on"); assert r.status_code == 409 and "lawyer" in r.json()["detail"]
    assert act(client, admin, i, "change", **NEW).status_code == 200 and act(client, admin, i, "on").status_code == 200 and client.put(URL, headers=admin, json={"values": {"most": 1}, "reason": R}).status_code == 200
    act(client, admin, "new", "add", **{**NEW, "title": "Second"}); two = next(r["id"] for r in client.get(URL, headers=admin).json()["rows"] if r["id"] not in ("new", i)); assert act(client, admin, two, "on").status_code == 409
    assert act(client, admin, i, "change", **{**NEW, "law": True}).status_code == 409      # also not by changing one that is on

def test_the_picture(client, admin, riya, monkeypatch):
    assert client.get("/shop/picture", headers=riya).json() == {"picture": None} and client.put(URL, headers=admin, json={"values": {"image": "/media/nothere.jpg"}, "reason": R}).status_code == 422 and client.put(URL, headers=admin, json={"values": {"slow": False}, "reason": R}).status_code == 400
