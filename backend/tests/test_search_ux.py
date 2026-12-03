"""FSI-6: filters (only applicable ones), private mode, paused history, saved searches, trending, feedback, admin stats."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login

H = 3_600_000


def post(pid, uid, text, age_d=0, kind="thought"):
    db = SessionLocal(); db.add(M.Post(id=pid, author_id=uid, kind=kind, text=text, interest="Food", mood="Happy", tags=[], audience="public", at=M.now_ms() - int(age_d * 24 * H) - H)); db.commit(); db.close()

def test_filters(client, riya):
    post("fx1", "u3", "masala dosa night", age_d=0); post("fx2", "u6", "masala dosa morning", age_d=40)
    r = client.get("/search/v3?q=masala&type=posts", headers=riya).json()
    assert {"since", "following", "kind", "category", "sort"} <= set(r["filters"]["applicable"]) and "verified" not in r["filters"]["applicable"]
    ids = lambda **q: [x["id"] for x in client.get("/search/v3", params={"q": "masala", "type": "posts", **q}, headers=riya).json()["results"]]  # noqa: E731
    assert set(ids()) >= {"fx1", "fx2"} and "fx2" not in ids(since=30)
    assert ids(following=True) == ["fx1"]  # riya follows u3, not u6
    assert ids(sort="recent")[0] == "fx1"
    assert "verified" in client.get("/search/v3?q=zoya&type=people", headers=riya).json()["filters"]["applicable"]

def test_private_mode_paused_history_and_saved(client, riya):
    client.get("/search/v3?q=secretthing&save=1&private=1", headers=riya)
    assert [h["q"] for h in client.get("/me/search-history", headers=riya).json()] == []
    client.put("/me/search-prefs", json={"historyPaused": True}, headers=riya)
    client.get("/search/v3?q=chai&save=1", headers=riya)
    assert client.get("/me/search-history", headers=riya).json() == []
    client.put("/me/search-prefs", json={"historyPaused": False}, headers=riya)
    client.get("/search/v3?q=chai&save=1", headers=riya)
    assert [h["q"] for h in client.get("/me/search-history", headers=riya).json()] == ["chai"]
    # /me/saved-searches: since the 2 Dec merge the app's API is routes_saved_search (Mac line, behind features.savedSearches, its own tests);
    # it is registered first, so the older search_ux saved-search routes no longer answer here.
    db = SessionLocal(); from app.search_ux import SearchLog
    assert db.query(SearchLog).filter_by(q="secretthing").count() == 0; db.close()  # private searches are never logged

def test_trending_feedback_and_admin_stats(client, admin, riya):
    for email in ("riya@vibeloop.app", "u3@demo.vibeloop.app", "u4@demo.vibeloop.app", "u5@demo.vibeloop.app"):
        client.get("/search/v3?q=zoya", headers=login(client, email))
    client.get("/search/v3?q=nothingmatcheshere", headers=riya)
    # Everybody sees what trends: 50 people at least, with results, and never a private person's name (searched for by a whole school, say).
    with SessionLocal() as db:
        from app.search_ux import SearchLog
        from app import models as M
        name = db.get(M.User, "u3").name.lower(); db.get(M.User, "u3").verified = False
        db.add_all([SearchLog(module="glow", q=q, who=f"p{i}", results=r) for q, n, r in (("monsoon recipes", 51, 3), ("too few", 49, 3), ("no results", 60, 0), (name, 60, 3), (f"{name} class 10", 60, 3), ("9876543210", 60, 3)) for i in range(n)]); db.commit()
    assert client.get("/search/trending", headers=riya).json() == [{"q": "monsoon recipes", "people": 51}]
    with SessionLocal() as db: db.query(SearchLog).filter(SearchLog.who.like("p%")).delete(); db.commit()
    assert client.post("/search/feedback", json={"q": "zoya", "kind": "wrong", "note": "expected the cafe"}, headers=riya).json()["ok"]
    st = client.get("/admin/search/stats", headers=admin).json()
    assert st["searches"] == 5 and st["zeroResultRate"] == 0.2 and st["zeroResultQueries"][0]["q"] == "nothingmatcheshere" and st["latencyMs"]["p50"] is not None
    assert client.get("/admin/search/feedback", headers=admin).json()[0]["kind"] == "wrong"
    assert client.get("/admin/search/stats", headers=riya).status_code == 403
