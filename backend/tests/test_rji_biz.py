"""RAJI for business 1.0: a hub over existing tools + description, reply draft and brief from the business's own records.
OFF unless rji + rajiBusiness; the admin switches each tool, the person can switch one off, nothing is sent and nothing is invented."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.rji_ai import ENGINES


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    def _on(off=()):
        for k in ("rji", "rajiBusiness", *ENGINES): monkeypatch.setitem(BASE["features"], k, k not in off)
    return _on


def _shop():
    with SessionLocal() as db:
        for pid, title, price, stock in (("pb1", "Mysore pak", 32000, 2), ("pb2", "Kaju katli", 78000, 0), ("pb3", "Festival box", 25000, None)):
            db.merge(M.Product(id=pid, creator_id="usr_riya", title=title, desc="", price=price, stock=stock, active=True, kind="physical", at=M.now_ms()))
        db.merge(M.KV(ns="bizorder", key="bo_t1", value={"id": "bo_t1", "shop": "usr_riya", "buyer": "u1", "status": "new", "total": 50000}))
        db.merge(M.KV(ns="bizorder", key="bo_t2", value={"id": "bo_t2", "shop": "u1", "buyer": "usr_riya", "status": "new", "total": 100}))
        db.commit()


def test_off_by_default_and_hub_lists_real_screens(client, riya, on):
    assert client.get("/raji/business", headers=riya).status_code == 404
    on(off=("rji",)); assert client.get("/raji/business", headers=riya).status_code == 404
    on(); h = client.get("/raji/business", headers=riya).json()
    tools = {t["id"]: t for t in h["tools"]}
    assert h["label"] == "RAJI 1.0" and set(tools) == {"describe", "draft", "template", "brief", "video", "photo", "story", "poster", "captions"}
    assert tools["video"]["open"] == "Editor" and tools["poster"]["open"] == "PosterMaker" and tools["story"]["params"] == {"mode": "story"} and tools["describe"]["open"] is None
    assert all(t["on"] for t in tools.values()) and tools["describe"]["left"] == 20 and tools["video"]["left"] is None


def test_marketing_tools_are_listed_only_while_their_own_switch_is_on(client, riya, admin, on, monkeypatch):
    on(); four = {"offer": "OfferMaker", "festival": "FestivalPlanner", "reach": "Business", "versions": "Business"}
    get = lambda: {t["id"]: t for t in client.get("/raji/business", headers=riya).json()["tools"]}      # noqa: E731
    assert not set(four) & set(get())
    monkeypatch.setitem(BASE["features"], "adsManager", True)
    for k in ("adsOffer", "adsFestival", "adsReach", "adsVersions"): monkeypatch.setitem(BASE["features"], k, True)
    h = get(); assert {t: h[t]["open"] for t in four} == four and all(h[t]["on"] for t in four)
    assert client.put("/raji/business/me", headers=riya, json={"tools": {"offer": False}}).status_code == 200      # each person's own choice
    h = get(); assert (h["offer"]["on"], h["offer"]["why"]) == (False, "you") and h["festival"]["on"]
    monkeypatch.setitem(BASE["features"], "adsManager", False); assert not set(four) & set(get())


def test_description_uses_only_the_owners_words(client, riya, on, monkeypatch):
    on(); body = {"name": "Mysore pak", "points": ["made fresh daily", "pure ghee"], "price": 32000}
    monkeypatch.setattr("app.rji_models.generate", lambda *a, **k: None)
    r = client.post("/raji/business/describe", headers=riya, json=body).json()
    assert r["source"] == "words" and r["text"] == "Mysore pak. made fresh daily. pure ghee. Price: ₹320.00." and r["left"] == 19
    monkeypatch.setattr("app.rji_models.generate", lambda *a, **k: {"text": "Fresh Mysore pak in pure ghee, now 20% off at ₹256!", "source": "server"})
    r = client.post("/raji/business/describe", headers=riya, json=body).json()
    assert r["source"] == "words" and "20%" not in r["text"]                                   # the model made up a discount and a price: not used
    monkeypatch.setattr("app.rji_models.generate", lambda *a, **k: {"text": "Our Mysore pak is made fresh daily with pure ghee, for ₹320.00.", "source": "server"})
    r = client.post("/raji/business/describe", headers=riya, json=body).json()
    assert r["source"] == "model" and r["text"].startswith("Our Mysore pak")


def test_reply_draft_comes_from_the_catalogue_and_is_never_sent(client, riya, on):
    on(); _shop()
    r = client.post("/raji/business/draft", headers=riya, json={"question": "Do you have kaju katli? what is the price"}).json()
    assert r["kind"] == "draft" and r["sent"] is False and r["draft"] == "Kaju katli is ₹780.00, but it is out of stock right now." and r["from"][0]["id"] == "pb2" and r["left"] == 19
    r = client.post("/raji/business/draft", headers=riya, json={"question": "can you deliver to Salem by tonight?"}).json()
    assert r["kind"] == "unknown" and r["draft"] is None and r["left"] == 19                    # no delivery promise is invented, and this one is not counted (19 left after the first)


def test_brief_counts_only_this_shops_orders_and_stock(client, riya, on):
    on(); _shop(); b = client.get("/raji/business/brief", headers=riya).json()
    assert b["orders"] == {"new": 1} and b["outOfStock"] == ["Kaju katli"] and b["lowStock"] == ["Mysore pak"]
    assert b["say"] == "Today: 1 new order, 1 product out of stock, 1 low on stock."


def test_admin_and_person_control_each_tool_and_the_limit(client, riya, admin, on):
    on()
    assert client.put("/admin/raji/business", headers=riya, json={"tools": {"draft": {"on": False}}}).status_code in (401, 403)
    r = client.put("/admin/raji/business", headers=admin, json={"tools": {"draft": {"on": False}, "describe": {"perDay": 1}, "poster": {"access": "plan"}}, "plan": {"name": "Shop Plus", "priceMonth": 19900, "on": True}})
    assert r.status_code == 200 and r.json()["plan"] == {"name": "Shop Plus", "priceMonth": 19900, "on": True}
    assert client.put("/admin/raji/business", headers=admin, json={"tools": {"nope": {"on": True}}}).status_code == 422
    tools = {t["id"]: t for t in client.get("/raji/business", headers=riya).json()["tools"]}
    assert tools["draft"]["why"] == "admin" and tools["poster"]["why"] == "plan" and tools["describe"]["left"] == 1
    assert client.post("/raji/business/draft", headers=riya, json={"question": "price?"}).status_code == 403
    assert client.post("/raji/business/describe", headers=riya, json={"name": "Murukku"}).status_code == 200
    assert client.post("/raji/business/describe", headers=riya, json={"name": "Murukku"}).status_code == 429
    assert client.put("/raji/business/me", headers=riya, json={"tools": {"brief": False}}).json()["tools"] == {"brief": False}
    assert client.get("/raji/business/brief", headers=riya).status_code == 403
    assert client.put("/raji/business/me", headers=riya, json={"tools": {"x": False}}).status_code == 422


def test_a_shop_that_never_saved_its_hours_gets_no_invented_ones(monkeypatch):
    from app import rji_biz as B, biz_tools as T
    from app.db import SessionLocal
    from app import models as M
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya")
        monkeypatch.setattr(T, "tools", lambda d, uid: T.DEFAULT); assert B.draft_for(db, u, "when do you open?")["kind"] == "unknown"
        monkeypatch.setattr(T, "tools", lambda d, uid: {**T.DEFAULT, "away": {"on": True, "days": [0], "from": "10:00", "to": "18:00"}}); assert "10:00 to 18:00 (Mon)" in B.draft_for(db, u, "when do you open?")["draft"]


def test_the_shops_own_answers_become_drafts_and_a_weak_match_is_no_match(client, riya, on):
    from app.rji_biz import faq_match
    on(); _shop(); items = [{"q": "Do you deliver to Salem?", "a": "Yes, to Salem in two days. Delivery is ₹60."}, {"q": "Is cash on delivery possible", "a": "No, we take UPI before sending."}]
    assert client.get("/raji/business/faq", headers=riya).json()["items"] == []
    r = client.put("/raji/business/faq", headers=riya, json={"items": items}); assert r.status_code == 200 and len(r.json()["items"]) == 2
    d = client.post("/raji/business/draft", headers=riya, json={"question": "can you deliver to Salem by tonight?"}).json()
    assert d["kind"] == "draft" and d["sent"] is False and d["draft"] == items[0]["a"] and d["from"] == [{"kind": "faq", "q": "Do you deliver to Salem?"}] and "send it yourself" in d["say"]
    assert client.post("/raji/business/draft", headers=riya, json={"question": "do you repair phones?"}).json()["kind"] == "unknown"
    assert faq_match(items, "deliver?") is None and faq_match(items, "cash on delivery possible?")["a"].startswith("No")
    assert client.put("/raji/business/faq", headers=riya, json={"items": [{"q": "x", "a": "y"}]}).status_code == 422
    assert client.put("/raji/business/faq", headers=riya, json={"items": [items[0]] * 31}).status_code == 422
    on(off=("rajiBusiness",)); assert client.get("/raji/business/faq", headers=riya).status_code == 404 and client.put("/raji/business/faq", headers=riya, json={"items": []}).status_code == 404


def test_a_template_draft_keeps_its_fields_and_adds_no_facts(client, riya, on, monkeypatch):
    on(); ask = lambda: client.post("/raji/business/template", headers=riya, json={"about": "Your order {{order}} is ready"}).json()
    plain = "Hi {{name}}, your order {{order}} is ready."
    monkeypatch.setattr("app.rji_models.generate", lambda *a, **k: None); assert ask()["text"] == plain
    for bad in ("Hi {{name}}, your order is ready.", "Hi {{name}}, order {{order}} is ready, 20% off!", "Hi {{name}}, {{order}} is ready: http://x.in"):
        monkeypatch.setattr("app.rji_models.generate", lambda *a, t=bad, **k: {"text": t}); assert ask()["text"] == plain
    monkeypatch.setattr("app.rji_models.generate", lambda *a, **k: {"text": "Hello {{name}}, good news: order {{order}} is ready."}); assert ask()["text"].startswith("Hello {{name}}")
    client.put("/raji/business/me", headers=riya, json={"tools": {"template": False}})
    assert client.post("/raji/business/template", headers=riya, json={"about": "Your order is ready"}).status_code == 403
