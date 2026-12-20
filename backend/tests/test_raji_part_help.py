"""RAJI 24/7 help on every part (vibeloop10, 19 Dec): with no help page that fits, RAJI answers from the part's own plain line, only for parts on for that person."""
from app import models as M, rji_support as R
from tests.test_shop_ads import sw  # noqa: F401
from app.config_resolver import BASE
from app.db import SessionLocal
from sqlalchemy import select

def test_part_line_answers_only_when_on(client, riya, monkeypatch):
    from app.cache import cache
    with SessionLocal() as db:
        u = db.scalar(select(M.User).where(M.User.email == "riya@vibeloop.app"))
        monkeypatch.setitem(BASE["features"], "lookCompact", False); cache.clear()
        assert "part:lookCompact" not in {p["slug"] for p in R.part_pages(db, u)}
        monkeypatch.setitem(BASE["features"], "lookCompact", True); cache.clear()
        ps = R.part_pages(db, u); t = next(p for p in ps if p["slug"] == "part:lookCompact")
        assert t["title"] == "Compact" and "pill tabs" in t["summary"]
        assert not any(w in (p["title"] + " " + p["summary"]).lower().split() for p in ps for w in ("ai", "model", "llm", "gpt"))
        r = R.answer_for(db, u, "what does the compact look change", "en", None, rephrase=False)
        assert r["answer"] and r["sources"][0]["slug"] == "part:lookCompact"

def test_how_to_video_only_when_uploaded(client, riya, admin, sw):
    sw("appTour")
    with SessionLocal() as db:
        u = db.scalar(select(M.User).where(M.User.email == "riya@vibeloop.app"))
        assert R.how_to_video(db, u, "studio") is None                      # no video uploaded: nothing shows
    assert client.put("/admin/tours", headers=admin, json={"module": "studio", "value": {"video": {"en": "/media/h1.mp4"}}}).status_code == 200
    with SessionLocal() as db:
        u = db.scalar(select(M.User).where(M.User.email == "riya@vibeloop.app"))
        assert R.how_to_video(db, u, None, "how do I add a clip in studio", "ta")["video"] == "/media/h1.mp4"   # Tamil falls back to English
        assert R.answer_for(db, u, "studio help", "en", None, rephrase=False)["howTo"]["module"] == "studio"
    client.put("/admin/tours", headers=admin, json={"module": "studio", "value": {"on": False}})
    with SessionLocal() as db:
        u = db.scalar(select(M.User).where(M.User.email == "riya@vibeloop.app"))
        assert R.how_to_video(db, u, "studio") is None

def test_make_me_a_design_only_when_on(client, riya, admin, monkeypatch):
    from app.cache import cache
    from app import maker as K
    with SessionLocal() as db:
        u = db.scalar(select(M.User).where(M.User.email == "riya@vibeloop.app"))
        monkeypatch.setitem(BASE["features"], "designLibrary", False); cache.clear()
        assert R.design_ideas(db, u, "make me a wedding invitation") == []
    for k in ("designMaker", "designLibrary"): assert client.put("/admin/maker/switch", headers=admin, json={"key": k, "on": True}).status_code == 200
    cache.clear()
    with SessionLocal() as db:
        u = db.scalar(select(M.User).where(M.User.email == "riya@vibeloop.app"))
        got = R.design_ideas(db, u, "make me a wedding invitation"); assert got and all(x["set"] == "invite" for x in got)
        assert R.design_ideas(db, u, "what time is it") == []
    client.put("/admin/maker/sets", headers=admin, json={"set": "invite", "on": False})
    with SessionLocal() as db:
        u = db.scalar(select(M.User).where(M.User.email == "riya@vibeloop.app"))
        assert all(x["set"] != "invite" for x in R.design_ideas(db, u, "make me a wedding invitation"))
    client.put("/admin/maker/sets", headers=admin, json={"set": "invite", "on": True})
    for k in ("designMaker", "designLibrary"): client.put("/admin/maker/switch", headers=admin, json={"key": k, "on": False})
    cache.clear()
