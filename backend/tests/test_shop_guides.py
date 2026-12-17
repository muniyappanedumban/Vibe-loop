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
def only(client, h): return next(r["id"] for r in client.get(URL, headers=h).json()["rows"] if r["id"].startswith("sgu"))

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
    act(client, admin, "new", "add", **{**NEW, "title": "Second"}); two = next(r["id"] for r in client.get(URL, headers=admin).json()["rows"] if r["id"].startswith("sgu") and r["id"] != i); assert act(client, admin, two, "on").status_code == 409
    assert act(client, admin, i, "change", **{**NEW, "law": True}).status_code == 409      # also not by changing one that is on

def test_the_picture(client, admin, riya, monkeypatch):
    assert client.get("/shop/picture", headers=riya).json() == {"picture": None} and client.put(URL, headers=admin, json={"values": {"image": "/media/nothere.jpg"}, "reason": R}).status_code == 422 and client.put(URL, headers=admin, json={"values": {"slow": False}, "reason": R}).status_code == 400

def test_the_guides_of_the_start(client, admin, riya, monkeypatch):
    """The 29 written guides stand there, off; only what the admin changed is kept; their scenes come with the mark of a rule; a store is held until it saw its own."""
    rows = {r["id"]: r for t in ("store", "driver", "buyer") for r in client.get(f"{URL}?tab={t}", headers=admin).json()["rows"] if r["id"] != "new"}
    assert len(rows) == 29 and not any(r["cells"][-1] for r in rows.values())
    for k in ("shop", "shopGuides"): monkeypatch.setitem(BASE["features"], k, True)
    get = lambda q: {g["id"]: g for g in client.get(f"/shop/guides?{q}", headers=riya).json()["guides"]}  # noqa: E731
    assert get("side=store&kind=kitchen") == {} and all(act(client, admin, i, "on").status_code == 200 for i in ("store.start", "store.kitchen", "store.print", "store.pack"))
    assert act(client, admin, "store.money", "on").status_code == 409      # waits for the lawyer
    g = get("side=store&kind=kitchen"); assert set(g) == {"store.start", "store.kitchen", "store.pack"} and set(get("side=store&kind=street,print")) == {"store.start", "store.print", "store.pack"}
    s = g["store.start"]; assert (s["scene"], s["scenes"][1]["kind"], s["scenes"][2]["kind"], len(s["scenes"]), len(s["answers"])) == ("store-start", "do", "not", 5, 2) and s["answers"][0].startswith("It is cancelled")
    with SessionLocal() as db: assert db.get(M.KV, ("shop", "guides")).value["items"] == {i: {"on": True} for i in ("store.start", "store.kitchen", "store.print", "store.pack")}
    me = client.get("/me", headers=riya).json()["id"]
    def held(**kw):
        with SessionLocal() as db:
            try: G.must_see(db, db.get(M.User, me), "store", **kw); return []
            except HTTPException as e: return e.detail["guides"]
    assert held(before="open", kind="kitchen") == ["store.start"] and held(before="first", kind="kitchen") == ["store.pack"] and held(before="first", only="print") == ["store.print"]
    # words in a language: all scenes, the same rules, then read by a person
    v = {"lang": "ta", "title": "முதல் நாள்", "ask": "என்ன ஆகும்?", "answers": "ரத்து | காத்திருக்கும்"}
    assert act(client, admin, "store.start", "say", **v, says="ஒன்று | இரண்டு").status_code == 422 and act(client, admin, "store.start", "say", **v, says="ஒன்று | இரண்டு | மூன்று | நான்கு | ஐந்து").status_code == 200
    with SessionLocal() as db: w = G._box(db)["items"]["store.start"]["words"]["ta"]; assert [x["kind"] for x in G.scenes(w["says"])] == ["say", "do", "not", "do", "say"] and w["checked"] is None
    assert act(client, admin, "store.start", "remove").status_code == 200 and "store.start" not in get("side=store")      # as at the start: off, its words are back

def test_a_step_waits_for_its_guide(client, admin, riya, monkeypatch):
    from app import models_shop as S
    for k in ("shop", "shopGuides"): monkeypatch.setitem(BASE["features"], k, True)
    me = client.get("/me", headers=riya).json()["id"]; act(client, admin, "store.pack", "on")
    with SessionLocal() as db: s = S.ShopStore(owner_id=me, name="Guide test", kind="street", state="open", services=[], order_ways=["loopvib"], hours={}, settings={}); db.add(s); db.commit(); sid = s.id
    try:
        add = lambda: client.post(f"/shop/stores/{sid}/products", headers=riya, json={"name": "Soap", "key": "guide-test-1"})  # noqa: E731
        r = add(); assert r.status_code == 409 and r.json()["detail"]["code"] == "guides" and r.json()["detail"]["guides"] == ["store.pack"]
        assert [g["id"] for g in client.get(f"/shop/guides?side=store&store={sid}", headers=riya).json()["guides"]] == ["store.pack"] and client.get("/shop/guides?side=store&store=nobody", headers=riya).status_code == 404
        assert client.post("/shop/guides/store.pack/seen", headers=riya, json={"answer": 0}).status_code == 200 and add().status_code == 200
    finally:
        with SessionLocal() as db:
            for m in (S.ShopItem, S.ShopStock) if hasattr(S, "ShopStock") else (S.ShopItem,): db.execute(delete(m).where(m.store_id == sid)) if hasattr(m, "store_id") else None
            s = db.get(S.ShopStore, sid); s.state = "closed"; db.commit()

def test_the_first_guides_are_whole():
    g = G.start(); assert len(g) == 29 and all(G._fits(x["says"]) and len(G._answers(x)) >= 2 and x["title"] and 5 <= x["seconds"] <= 120 for x in g.values())
    assert all(G._clean({f["key"]: x[f["key"]] or ("any" if f["key"] == "before" else x[f["key"]]) for f in G.FIELDS}) for x in g.values())      # the admin can open and save each one

def test_a_film_to_save(client, admin, riya, monkeypatch):
    import base64
    from app import render, shop_guide_film as V
    for k in ("shop", "shopGuides"): monkeypatch.setitem(BASE["features"], k, True)
    url = "/shop/guides/buyer.pay/film"; assert client.post(url, headers=riya).status_code == 404 and act(client, admin, "buyer.pay", "on").status_code == 200
    got = {}; monkeypatch.setattr(V, "make", lambda g, tags, path: (got.update(g), open(path, "wb").write(b"mp4"), 30)[-1]); monkeypatch.setattr(render, "FFMPEG", "ffmpeg")
    r = client.post(url, headers=riya); assert r.status_code == 200 and base64.b64decode(r.json()["mp4"]) == b"mp4" and got["scene"] == "buyer-pay" and got["scenes"][1]["kind"] == "not"

def test_the_film_is_drawn():
    """Every thing of every scene has its picture; one short film drawn to the end, without ffmpeg."""
    from app import shop_guide_film as V
    F = V._films(); assert {x["scene"] for x in G.start().values()} <= set(F["films"])
    for n in {l["name"] for f in F["films"].values() for s in f for l in s["layers"]} | {F["do"]["name"], F["no"]["name"]}: assert V._thing(n, 40).getbbox(), n
    got = list(V.frames({"scene": "made-by-admin", "seconds": 5, "scenes": [{"kind": "do", "words": "Wash your hands. " * 9}]}, V.TAG)); assert got[0][0].size == (V.W, V.H) and sum(n for _, n in got) >= 5 * V.FPS
