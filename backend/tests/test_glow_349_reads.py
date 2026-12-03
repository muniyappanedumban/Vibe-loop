"""vibeloop5 MEDs on the task/349 restack: with a switch OFF only authors keep read; leaving or erased people are gone from every Glow
list as everywhere else; erasing a person counts their asks' votes again."""
import pytest
from app import config
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M
from app.glow_asks import GlowAsk, GlowAskVote
from app.glow_trails import GlowTrail


@pytest.fixture()
def rows(client, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    now = M.now_ms()
    with SessionLocal() as db:
        db.add_all([GlowAsk(id="ga_r", kind="question", author_id="usr_riya", text="mine", status="open", votes=2, at=now),
                    GlowAsk(id="ga_o", kind="question", author_id="u3", text="theirs", status="open", votes=0, at=now),
                    GlowAskVote(ask_id="ga_r", user_id="u3", at=now), GlowAskVote(ask_id="ga_r", user_id="u4", at=now),
                    GlowTrail(id="gt_r", kind="trail", owner_id="usr_riya", title="t", about="", category="other", items=[], visibility="public", status="live", at=now),
                    GlowTrail(id="gt_o", kind="trail", owner_id="u3", title="t", about="", category="other", items=[], visibility="public", status="live", at=now)])
        db.commit()


def test_off_only_authors_keep_read(client, riya, rows, monkeypatch):
    monkeypatch.setitem(BASE["features"], "communityQuestions", False); monkeypatch.setitem(BASE["features"], "loopTrails", False)
    assert [a["id"] for a in client.get("/asks?kind=question", headers=riya).json()] == ["ga_r"]
    assert [t["id"] for t in client.get("/trails?kind=trail", headers=riya).json()] == ["gt_r"]
    assert client.get("/trails/gt_o", headers=riya).status_code == 403 and client.get("/trails/gt_r", headers=riya).status_code == 200
    monkeypatch.setitem(BASE["features"], "communityQuestions", True); monkeypatch.setitem(BASE["features"], "loopTrails", True)
    assert {a["id"] for a in client.get("/asks?kind=question", headers=riya).json()} == {"ga_r", "ga_o"}


def test_a_leaving_person_is_gone_from_the_lists(client, riya, rows, monkeypatch):
    monkeypatch.setitem(BASE["features"], "communityQuestions", True); monkeypatch.setitem(BASE["features"], "loopTrails", True)
    with SessionLocal() as db:
        x = db.get(M.User, "u3"); x.settings = {**(x.settings or {}), "deleteAt": M.now_ms() + 86_400_000}; db.commit()
    assert "ga_o" not in [a["id"] for a in client.get("/asks?kind=question", headers=riya).json()]
    assert "gt_o" not in [t["id"] for t in client.get("/trails?kind=trail", headers=riya).json()]


def test_erasing_a_voter_counts_again(client, rows):
    from app.erase_extra import _ask_votes
    with SessionLocal() as db: _ask_votes(db, "u3"); db.commit()
    with SessionLocal() as db: assert db.get(GlowAsk, "ga_r").votes == 1 and db.get(GlowAskVote, ("ga_r", "u3")) is None
