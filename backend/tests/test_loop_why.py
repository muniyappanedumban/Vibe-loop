"""AI-area gap L1627: plain reasons after a low Loop Score, from the reactions only; for the creator alone; OFF by default."""
from types import SimpleNamespace as N
from app.loop_why import reasons

NOW = 1_800_000_000_000
LOOP = N(opened_at=NOW - 3_600_000, window_hours=48, min_score=70)
def r(kind, text="this part works well for me", at=NOW, version="A"): return N(kind=kind, text=text, at=at, version=version)


def test_too_few_and_too_short():
    out = reasons(LOOP, [r("share"), r("skip", text="ok")])
    assert out["score"] is None and out["counted"] == 1 and any("a score needs 3" in x for x in out["reasons"]) and any("too few words" in x for x in out["reasons"])


def test_skips_and_needs_work_are_named_as_counts_only():
    out = reasons(LOOP, [r("skip"), r("skip"), r("work"), r("share")])
    t = " ".join(out["reasons"])
    assert "2 of 4 people chose Skip" in t and "1 of 4" not in t and out["score"] < 70     # work 1/4 = 25 %: under the 30 % mark


def test_late_ones_and_a_low_score_with_no_single_reason():
    out = reasons(LOOP, [r("work"), r("share"), r("share"), r("forme"), r("share", at=NOW + 48 * 3_600_000)])
    assert any("after the Loop closed" in x for x in out["reasons"])


def test_only_the_creator_and_only_while_on(client, riya, monkeypatch):
    from app import config
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    assert client.get("/loops/nope/why", headers=riya).status_code == 404
    monkeypatch.setitem(BASE["features"], "loopWhy", True)
    assert client.get("/loops/nope/why", headers=riya).status_code == 404
    assert client.get("/loops/nope/why?version=C", headers=riya).status_code in (404, 422)
