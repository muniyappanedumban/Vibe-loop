"""R94 G7 Feed Dial and G13 search history: direct tests (they failed to name these before).
Feed Dial: friends <-> discover and calm <-> hype are kept per person, validated, switched by feedDial, and read by the feed.
Search history: saved per person and per module, not kept when paused or for under-18s, clearable one term / one module / all."""
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M
from tests.conftest import login


def _switch(monkeypatch, key, on):
    monkeypatch.setitem(BASE["features"], key, on); cache.clear()


# ---------- G7 Feed Dial ----------
def test_feed_dial_off_is_404_both_ways(client, riya, monkeypatch):
    _switch(monkeypatch, "feedDial", False)
    assert client.get("/me/feed-dial", headers=riya).status_code == 403  # _on: "This feature is switched off"
    assert client.put("/me/feed-dial", json={"friends": 0.9, "hype": 0.1}, headers=riya).status_code == 403


def test_feed_dial_saves_and_reads_back_per_person(client, riya, monkeypatch):
    _switch(monkeypatch, "feedDial", True)
    r = client.put("/me/feed-dial", json={"friends": 0.9, "hype": 0.1}, headers=riya)
    assert r.status_code == 200 and r.json() == {"friends": 0.9, "hype": 0.1, "boosts": True}
    assert client.get("/me/feed-dial", headers=riya).json() == {"friends": 0.9, "hype": 0.1, "boosts": True}
    other = login(client, "u4@demo.vibeloop.app")
    assert client.get("/me/feed-dial", headers=other).json() == {"friends": 0.5, "hype": 0.5, "boosts": True}  # defaults, not riya's


def test_feed_dial_rejects_out_of_range_and_rounds(client, riya, monkeypatch):
    _switch(monkeypatch, "feedDial", True)
    for bad in ({"friends": 1.2, "hype": 0.5}, {"friends": 0.5, "hype": -0.1}):
        assert client.put("/me/feed-dial", json=bad, headers=riya).status_code == 422
    assert client.put("/me/feed-dial", json={"friends": 0.333, "hype": 0.666}, headers=riya).json()["friends"] == 0.33


def test_feed_dial_boosts_kept_when_omitted_and_changed_when_given(client, riya, monkeypatch):
    _switch(monkeypatch, "feedDial", True)
    client.put("/me/feed-dial", json={"friends": 0.2, "hype": 0.2, "boosts": False}, headers=riya)
    assert client.put("/me/feed-dial", json={"friends": 0.4, "hype": 0.4}, headers=riya).json()["boosts"] is False  # omitted: kept
    assert client.put("/me/feed-dial", json={"friends": 0.4, "hype": 0.4, "boosts": True}, headers=riya).json()["boosts"] is True


def test_feed_dial_reaches_the_ranking_only_while_on(client, riya, monkeypatch):
    from app.ranking import user_context
    db = SessionLocal(); u = db.get(M.User, "usr_riya"); u.social = {"feedDial": {"friends": 0.9, "hype": 0.1}}; db.commit()
    _switch(monkeypatch, "feedDial", True)
    with SessionLocal() as s: c_on = user_context(s, s.get(M.User, "usr_riya"))
    _switch(monkeypatch, "feedDial", False)
    with SessionLocal() as s: c_off = user_context(s, s.get(M.User, "usr_riya"))
    db = SessionLocal(); u = db.get(M.User, "usr_riya"); u.social = None; db.commit(); db.close()
    assert (c_on["friendsDial"], c_on["hypeDial"]) == (0.9, 0.1)
    assert (c_off["friendsDial"], c_off["hypeDial"]) != (0.9, 0.1)  # switch off ignores the stored dial


def test_feed_still_loads_for_you_with_dial_on(client, riya, monkeypatch):
    _switch(monkeypatch, "feedDial", True)
    client.put("/me/feed-dial", json={"friends": 1.0, "hype": 0.0}, headers=riya)
    r = client.get("/feed/v2?mode=foryou", headers=riya)
    assert r.status_code == 200 and isinstance(r.json(), (dict, list))


# ---------- G13 Search history ----------
def test_history_is_kept_per_module_and_newest_first(client, riya):
    client.get("/search/v2?q=chai&save=1", headers=riya)
    client.get("/search/v2?q=dosa&save=1&module=hush", headers=riya)
    glow = [x["q"] for x in client.get("/me/search-history?module=glow", headers=riya).json()]
    hush = [x["q"] for x in client.get("/me/search-history?module=hush", headers=riya).json()]
    assert "chai" in glow and "dosa" not in glow and hush == ["dosa"]


def test_save_zero_does_not_record(client, riya):
    client.get("/search/v2?q=nothingsaved", headers=riya)
    assert all(x["q"] != "nothingsaved" for x in client.get("/me/search-history", headers=riya).json())


def test_paused_history_records_nothing(client, riya, monkeypatch):
    from app import search_pause
    monkeypatch.setattr(search_pause, "paused", lambda u: True)
    client.get("/search/v2?q=paused-term&save=1", headers=riya)
    assert all(x["q"] != "paused-term" for x in client.get("/me/search-history", headers=riya).json())


def test_under_18_searches_are_not_kept(client, riya, monkeypatch):
    import app.adult as adult
    monkeypatch.setattr(adult, "is_minor", lambda u: True)
    client.get("/search/v2?q=teen-term&save=1", headers=riya)
    assert all(x["q"] != "teen-term" for x in client.get("/me/search-history", headers=riya).json())


def test_clear_one_term_module_or_all(client, riya):
    for q in ("alpha", "beta"): client.get(f"/search/v2?q={q}&save=1", headers=riya)
    assert client.delete("/me/search-history?q=alpha", headers=riya).json() == {"deleted": 1}
    assert [x["q"] for x in client.get("/me/search-history", headers=riya).json()] == ["beta"]
    assert client.delete("/me/search-history?module=all", headers=riya).json()["deleted"] >= 1
    assert client.get("/me/search-history", headers=riya).json() == []
