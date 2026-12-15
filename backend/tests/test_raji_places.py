"""RAJI answers a place asked in plain words (owner 15 Dec 2026): only with travelAsk on, from the saved map, and general questions are left alone."""
from app.cache import cache
from app.db import SessionLocal
from tests.test_raji_zero import raji  # noqa: F401
from tests.test_travel import on  # noqa: F401
from tests.test_travel_search import _sw, map_  # noqa: F401

def test_a_place_near_a_named_area(client, riya, admin, raji, map_, monkeypatch):  # noqa: F811
    me = {"lat": 11.017, "lng": 76.967}; bg = {"url": "https://t.test/{z}/{x}/{y}.png", "credit": "c"}; monkeypatch.setattr("app.map_shapes.map_tiles", lambda db: bg)
    ask = lambda q, **at: client.post("/raji/ask", headers=riya, json={"text": q, **at}).json()
    for q in ("A quiet place to study near DB Road?", "find a place to study in DB Road please"):
        r = ask(q); assert r["kind"] == "places" and [p["name"] for p in r["places"]] == ["Test Library", "Old Library"] and r["bg"] == bg and r["at"]["lat"] == 11.01, q
    assert "does not say if a place is quiet" in ask("A quiet place to study near DB Road")["say"]
    r = ask("library near Nowhere Nagar"); assert r["places"] == [] and "could not find" in r["say"] and r["bg"] is None
    assert ask("food near me")["kind"] == "needPoint" and ask("a place to study near me")["kind"] == "needPoint" and ask("library nearby open now")["kind"] == "needPoint"
    assert [p["name"] for p in ask("library nearby open now", **me)["places"]] == ["Test Library"]
    assert [p["name"] for p in ask("a place to study near me", **me)["places"]] == ["Old Library", "Test Library"]      # nearest first
    for q in ("Which bank is best in India", "how do I read faster in English", "what is a metro"): assert ask(q)["kind"] not in ("places", "needPoint"), q
    _sw(client, admin, "travelAsk", False); cache.clear()
    r = ask("A quiet place to study near DB Road"); assert r["kind"] not in ("places", "needPoint") and "bg" not in r


def test_notify_why_answer():
    from app.rji_zero import why_answer
    a = why_answer("Hush:messages:message")
    assert a["from"] == "Hush" and a["category"] == "messages" and "System > LoopVib notifications" in a["say"]
    assert why_answer("bad") is None and why_answer(None) is None and why_answer("a::b") is None
