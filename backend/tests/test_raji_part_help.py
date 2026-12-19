"""RAJI 24/7 help on every part (vibeloop10, 19 Dec): with no help page that fits, RAJI answers from the part's own plain line, only for parts on for that person."""
from app import models as M, rji_support as R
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
