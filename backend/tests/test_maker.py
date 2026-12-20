"""Design maker + Story maker (owner 13 Dec 2026): OFF by default; free ones a day, plans and slab prices are admin settings; a pasted link gives words only."""
import pytest
from app import maker as K
from app import link_preview as LP
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal


@pytest.fixture
def on(client, admin):
    for k in K.KEYS: assert client.put("/admin/maker/switch", headers=admin, json={"key": k, "on": True}).status_code == 200
    cache.clear(); yield
    for k in K.KEYS: client.put("/admin/maker/switch", headers=admin, json={"key": k, "on": False})
    cache.clear()

def put_rules(client, admin, design, story):
    """Saves the rules; a price waits, and a second finance person approves it."""
    from tests.test_makerchecker import finance_staff
    r = client.put("/admin/maker", headers=admin, json={"design": design, "story": story})
    if r.status_code != 202: return r
    d = client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", headers=finance_staff(client), json={}); assert d.status_code == 200 and d.json()["status"] == "executed", d.text
    return d

RULE = {"freePerDay": 2, "paid": False, "slab": None, "ads": False, "plans": []}


def test_off_by_default(client, riya):
    assert not any(BASE["features"][k] for k in K.KEYS)
    m = client.get("/maker", headers=riya).json()
    assert m["design"]["on"] is False and m["story"]["on"] is False and m["fromLink"] is False
    assert client.post("/maker/use", headers=riya, json={"tool": "design"}).status_code == 403
    assert client.post("/maker/from-link", headers=riya, json={"url": "https://blog.example.com/p", "tool": "story"}).status_code == 403
    assert client.get("/maker").status_code == 401 and client.get("/admin/maker", headers=riya).status_code == 403


def test_free_ones_a_day_then_tomorrow(client, riya, admin, on):
    assert client.put("/admin/maker", headers=admin, json={"design": RULE, "story": {**RULE, "freePerDay": 0}}).status_code == 200
    assert client.post("/maker/use", headers=riya, json={"tool": "design"}).json()["freeLeft"] == 1
    assert client.post("/maker/use", headers=riya, json={"tool": "design"}).json()["freeLeft"] == 0
    assert client.post("/maker/use", headers=riya, json={"tool": "design"}).status_code == 429
    assert client.post("/maker/use", headers=riya, json={"tool": "story"}).status_code == 429        # each tool has its own count and rule
    assert client.get("/maker", headers=riya).json()["design"]["usedToday"] == 2
    assert client.post("/maker/use", headers=admin, json={"tool": "story"}).json()["unlimited"] is True   # free for the admin


def test_paid_shows_the_slab_price_and_charges_nothing(client, riya, admin, on, monkeypatch):
    from app import routes_money
    monkeypatch.setattr(routes_money, "settings", lambda db, _f=routes_money.settings: {**_f(db), "money": False})
    slab = {"type": "graduated", "tiers": [{"from": 1, "to": 2, "unit": 500}, {"from": 3, "unit": 300}]}
    bad = client.put("/admin/maker", headers=admin, json={"design": {**RULE, "paid": True}, "story": RULE})
    assert bad.status_code == 422                                                                      # paid needs a price
    assert client.put("/admin/maker", headers=admin, json={"design": {**RULE, "slab": {"type": "nope"}}, "story": RULE}).status_code == 422
    assert put_rules(client, admin, {**RULE, "freePerDay": 1, "paid": True, "slab": slab}, RULE).status_code == 200
    one = client.post("/maker/use", headers=riya, json={"tool": "design"}).json()
    assert one["buyReady"] is False and one["nextPaise"] == 0                                          # money is off: nothing is sold, no price is shown
    assert client.post("/maker/use", headers=riya, json={"tool": "design"}).status_code == 429
    from app import maker_pay
    monkeypatch.setattr(maker_pay, "ready", lambda db, u: True)
    r = client.post("/maker/use", headers=riya, json={"tool": "design"})
    assert r.status_code == 402 and r.json()["detail"]["paise"] == 500 and client.get("/maker", headers=riya).json()["design"]["nextPaise"] == 500
    assert client.get("/maker", headers=riya).json()["design"]["usedToday"] == 1                       # a refused use is not counted
    rule = K.rules(SessionLocal())["design"]
    assert [K.price_of_next(rule, n) for n in range(4)] == [500, 500, 300, 300]                       # each step at its own slab


def test_broken_saved_rules_fall_back(client):
    assert K._tool({"freePerDay": True, "paid": True, "slab": {"type": "x"}, "plans": ["gold", "pro"]}) == {"freePerDay": 5, "paid": False, "slab": None, "ads": False, "plans": ["pro"]}
    assert K.day_of(0) == 0 and K.day_of(K.DAY_MS - K.IST_MS) == 1                                    # the day turns at midnight in India


def test_a_link_gives_words_and_the_source_never_a_picture(client, riya, on, monkeypatch):
    read = {"title": "Monsoon trek in Munnar", "description": "Three days in the hills. What to pack. Where to stay.", "image": "https://cdn.example.com/a.jpg",
            "siteName": "Example Travel", "url": "https://blog.example.com/p", "domain": "blog.example.com"}
    monkeypatch.setattr(LP, "fetch", lambda db, url, pool=None: read)
    o = client.post("/maker/from-link", headers=riya, json={"url": "https://blog.example.com/p", "tool": "story"}).json()
    assert o["title"] == "Monsoon trek in Munnar" and o["points"] == ["Three days in the hills.", "What to pack.", "Where to stay."]
    assert o["credit"] == "Source: Example Travel" and o["source"] == "https://blog.example.com/p"
    assert "image" not in o and "cdn.example.com" not in str(o)
    monkeypatch.setattr(LP, "fetch", lambda db, url, pool=None: {"title": None, "description": None, "url": url, "domain": "x.example"})
    assert client.post("/maker/from-link", headers=riya, json={"url": "https://x.example/v", "tool": "design"}).status_code == 422


def test_link_switch_is_its_own(client, riya, admin, on):
    assert client.put("/admin/maker/switch", headers=admin, json={"key": "makerFromLink", "on": False}).status_code == 200
    cache.clear()
    assert client.post("/maker/from-link", headers=riya, json={"url": "https://blog.example.com/p", "tool": "design"}).status_code == 403
    assert client.get("/maker", headers=riya).json()["design"]["on"] is True


def test_a_price_waits_for_a_second_person(client, admin, riya):
    from tests.test_makerchecker import finance_staff
    slab = {"type": "per_unit", "unit": 500}; live = lambda: client.get("/admin/maker", headers=admin).json()["rules"]["design"]      # noqa: E731
    ask = lambda **k: client.put("/admin/maker", headers=admin, json={"design": {**RULE, **k}, "story": RULE})      # noqa: E731
    yes = lambda r, h: client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", headers=h, json={})      # noqa: E731
    assert ask(slab=slab).status_code == 200 and live()["paid"] is False      # a price nobody pays is only a note
    r = ask(slab=slab, paid=True); assert r.status_code == 202 and "₹5" in r.json()["request"]["summary"] and live()["paid"] is False
    two = finance_staff(client); assert yes(r, admin).status_code == 403 and yes(r, two).json()["status"] == "executed" and live()["paid"] is True
    old = ask(slab={"type": "per_unit", "unit": 900}, paid=True); assert old.status_code == 202
    assert ask(slab=slab, paid=True, freePerDay=3).status_code == 200      # the same price: one person
    assert yes(old, two).json()["status"] == "failed" and live()["slab"]["unit"] == 500      # the rules moved on: ask again
    assert ask().status_code == 200 and live()["paid"] is False      # stopping the sale never waits


def test_a_design_becomes_a_one_page_pdf_and_only_a_real_picture_is_taken(client, riya, admin, on):
    import base64, io
    from PIL import Image
    buf = io.BytesIO(); Image.new("RGBA", (420, 594), (37, 99, 235, 255)).save(buf, "PNG"); png = base64.b64encode(buf.getvalue()).decode()
    r = client.post("/maker/design/pdf", headers=riya, json={"kind": "resume", "png": png}); assert r.status_code == 200, r.text
    pdf = base64.b64decode(r.json()["pdf"]); assert pdf[:5] == b"%PDF-" and r.json()["pages"] == 1 and b"595.2" in pdf                # A4
    assert client.post("/maker/design/pdf", headers=riya, json={"kind": "resume", "png": base64.b64encode(b"<script>" * 40).decode()}).status_code == 422
    assert client.post("/maker/design/pdf", headers=riya, json={"kind": "resume", "png": "!" * 200}).status_code == 422
    big = io.BytesIO(); Image.new("RGB", (K.SIDE_MAX + 1, 60), "white").save(big, "PNG")
    assert client.post("/maker/design/pdf", headers=riya, json={"kind": "card", "png": base64.b64encode(big.getvalue()).decode()}).status_code == 422
    assert client.post("/maker/design/pdf", headers=riya, json={"kind": "nope", "png": png}).status_code == 422      # an unknown size; "poster" is a real kind since the design library (design_library adds every set to PAGES_MM)
    assert client.put("/admin/maker/switch", headers=admin, json={"key": "designMaker", "on": False}).status_code == 200; cache.clear()
    assert client.post("/maker/design/pdf", headers=riya, json={"kind": "resume", "png": png}).status_code == 403


def test_a_photo_cards_picture_is_not_too_large_for_the_door(client):
    """A photo card's PNG is 2 to 4 MB as base64: the 1 MB limit for ordinary requests would refuse it before the route. The door itself stays shut without a sign-in."""
    body = {"kind": "photo", "png": "A" * 4_000_000}
    assert client.post("/maker/design/pdf", json=body).status_code == 401
    assert client.post("/maker/design/pdf", json={"kind": "photo", "png": "A" * 8_200_000}).status_code == 413
    assert client.post("/maker/use", json=body).status_code == 413


def test_story_slides_become_one_pdf_with_a_page_each_under_the_story_switch(client, riya, admin, on):
    import base64, io
    from PIL import Image
    buf = io.BytesIO(); Image.new("RGB", (400, 500), "white").save(buf, "PNG"); png = base64.b64encode(buf.getvalue()).decode()
    r = client.post("/maker/design/pdf", headers=riya, json={"kind": "slide", "png": png, "more": [png, png]}); assert r.status_code == 200 and r.json()["pages"] == 3
    assert b"/Count 3" in base64.b64decode(r.json()["pdf"])
    assert client.post("/maker/design/pdf", headers=riya, json={"kind": "resume", "png": png, "more": [png]}).status_code == 422
    assert client.post("/maker/design/pdf", headers=riya, json={"kind": "slide", "png": png, "more": [png] * (K.MORE_PAGES + 1)}).status_code == 422
    assert client.put("/admin/maker/switch", headers=admin, json={"key": "storyMaker", "on": False}).status_code == 200; cache.clear()
    assert client.post("/maker/design/pdf", headers=riya, json={"kind": "slide", "png": png}).status_code == 403
    assert client.post("/maker/design/pdf", headers=riya, json={"kind": "resume", "png": png}).status_code == 200       # the design maker is its own switch


# ---- owner 14 Dec: what a story can become (map, timeline, quiz, comic, video)
def test_story_outputs_each_have_a_switch(client, riya, admin, on):
    m = client.get("/maker", headers=riya).json()["outputs"]; assert m == {"map": True, "timeline": True, "quiz": True, "comic": True}
    client.put("/admin/maker/switch", headers=admin, json={"key": "storyComic", "on": False}); cache.clear()
    assert client.get("/maker", headers=riya).json()["outputs"]["comic"] is False
    client.put("/admin/maker/switch", headers=admin, json={"key": "storyMaker", "on": False}); cache.clear()
    assert not any(client.get("/maker", headers=riya).json()["outputs"].values())
