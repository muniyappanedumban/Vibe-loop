"""R187 search: on /search/all a query in an Indian script also finds posts written in its Latin spelling, only while features.indicSearch is ON."""
from app import models as M
from app.db import SessionLocal
from tests.test_v5 import set_features


def _post():
    with SessionLocal() as db:
        if not db.get(M.Post, "ix_post"): db.add(M.Post(id="ix_post", author_id="usr_riya", kind="thought", text="riya 2026 zqindic walk")); db.commit()


def _ids(client, h):
    r = client.get("/search/all", headers=h, params={"q": "रिया 2026", "cats": "posts", "limit": 20}); assert r.status_code == 200, r.text
    return {x["id"] for x in r.json()["results"]["posts"]}


def test_an_indian_script_query_finds_the_latin_spelling_only_with_indic_search_on(client, riya, admin, monkeypatch):
    from app import routes_search2 as R2
    monkeypatch.setattr(R2, "has_trgm", lambda db: False)      # the trigram fallback would match the shared "2026"; this test is about the Indic switch
    _post()
    set_features(client, admin, unifiedSearch=True)
    try:
        assert "ix_post" not in _ids(client, riya)                  # OFF: only what the query itself says
        set_features(client, admin, indicSearch=True)
        assert "ix_post" in _ids(client, riya)                      # ON: "रिया 2026" also asks "riya 2026"
    finally:
        set_features(client, admin, unifiedSearch=False, indicSearch=False)


def test_alternate_spellings_never_repeat_a_result():
    from app.search_all import _with_alts
    out = _with_alts([{"id": "a"}], ([{"id": "a"}, {"id": "b"}], [{"id": "b"}, {"id": "c"}]), 5)
    assert [x["id"] for x in out] == ["a", "b", "c"]
    assert len(_with_alts([], ([{"id": str(i)} for i in range(9)],), 3)) == 3


def test_a_hashtag_found_by_two_spellings_is_listed_once():
    from app.search_all import _with_alts, _page_of
    out = _with_alts([{"tag": "#chai"}], ([{"tag": "chai"}, {"tag": "Chai"}, {"tag": "masala"}],), 5)
    assert [x["tag"] for x in out] == ["#chai", "masala"]
    assert [x["tag"] for x in _page_of([{"tag": "chai"}, {"tag": "#CHAI"}, {"tag": "tea"}], 0, 5, 3)[0]] == ["chai", "tea"]
