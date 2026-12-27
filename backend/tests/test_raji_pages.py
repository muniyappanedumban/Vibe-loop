"""RAJI opens the pages of the menus by name in the chat (owner 27 Dec: "chat based all these things"): each only while its own switches are on. It offers a button and changes nothing."""
import pytest

from app import config_resolver as CR, raji_pages as P, rji_chat
from app.rji_ai import ENGINES


@pytest.fixture
def on(monkeypatch):
    from app import config, rji_models
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setattr(rji_models, "server_reply", lambda cfg, msgs: None)
    def _on(*keys, off=()):
        for k in ("rji", *ENGINES, *keys, *off): monkeypatch.setitem(CR.BASE["features"], k, k not in off)
    return _on


def _ask(client, h, text):
    r = client.post("/rji/chat", headers=h, json={"text": text, "temporary": True}); assert r.status_code == 200, r.text
    return r.json()["reply"]


def _routes(reply): return [a.get("route") for a in reply["actions"]]


def test_every_switch_in_the_list_is_real_and_every_page_has_a_name():
    import app.main  # noqa: F401  (parts add their switches when the server starts)
    f = CR.BASE["features"]; assert len(P.PAGES) > 250
    assert not {k for p in P.PAGES.values() for g in p["needs"] for k in g.split("|") if k not in f}
    assert all(p["t"].strip() and P.bare(p["t"]) for p in P.PAGES.values())
    assert not {"Payments", "MyReceipts", "Payouts", "BoostCreate", "Props", "BackstagePass"} & set(P.PAGES)      # paying has its own rules


def test_a_page_is_offered_only_while_every_switch_side_and_page_is_open():
    f = lambda *k: {"features": {x: True for x in k}}
    assert P.PAGES["ShopGifts"]["needs"] == ["shop", "shopGifts"]
    assert not P.open_for({}, "ShopGifts") and not P.open_for(f("shop"), "ShopGifts") and P.open_for(f("shop", "shopGifts"), "ShopGifts")
    assert not P.open_for({**f("shop", "shopGifts"), "screens": {"ShopGifts": False}}, "ShopGifts")
    glow = next(r for r, p in P.PAGES.items() if p.get("side") == "social" and not p.get("addon")); on_ = f(*(g.split("|")[0] for g in P.PAGES[glow]["needs"]))
    assert P.open_for(on_, glow) and not P.open_for({**on_, "modules": {"social": False}}, glow)
    extra = next(r for r, p in P.PAGES.items() if p.get("addon") and not p["needs"]); side, key = P.PAGES[extra]["addon"].split(".")
    assert P.open_for({}, extra) and not P.open_for({"addons": {side: {key: False}}}, extra)


@pytest.mark.parametrize("text", ["open gift cards", "Show me my gift cards", "where are the gift cards?", "gift cards kholo", "Gift cards", "open gift cards page"])
def test_in_the_chat_off_is_never_offered_and_on_is_a_button(client, riya, on, text):
    on("shop", off=("shopGifts",)); assert "ShopGifts" not in _routes(_ask(client, riya, text))
    on("shop", "shopGifts"); r = _ask(client, riya, text)
    assert r["intent"] == "navigate" and _routes(r) == ["ShopGifts"] and r["actions"][0]["label"] == "Open Gift cards" and "confirm" not in r


def test_the_answers_from_before_stay_first(client, riya, on):
    on("shop", "shopGifts", "myBookings")
    assert _routes(_ask(client, riya, "open notifications")) == ["Notifications"]; assert _routes(_ask(client, riya, "open my bookings")) == ["MyBookings"]
    assert "ShopGifts" not in _routes(_ask(client, riya, "I lost my gift cards yesterday and I am sad"))


def test_the_name_is_read_the_same_in_every_spelling():
    assert P.bare("Privacy & Safety") == P.bare("the privacy and safety page"); assert P.bare("All my bookings") == P.bare("bookings"); assert P.bare("Lift: today’s work") == P.bare("lift todays work")
    assert P.bare("my") == "my"; assert P.find(None, None, "bookings") is None      # one word alone opens nothing


def test_no_page_hides_behind_another_and_the_older_words_win():
    taken = {}
    for r, p in P.PAGES.items(): taken.setdefault(P.bare(p["t"]), []).append(r)
    assert {k: v for k, v in taken.items() if len(v) > 1} == {"store": ["ShopStoreHome", "ShopStores"]}      # "my store": the menu's own page is opened
    assert rji_chat.NAV["trips"][0] == "Trips"
