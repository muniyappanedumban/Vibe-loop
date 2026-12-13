"""R187 search paging (features.searchPaging, OFF): page=N of one category, each result once across pages, and whether more follow."""
from app import models as M
from app.db import SessionLocal
from tests.test_v5 import set_features


def _seed():
    with SessionLocal() as db:
        for i in range(12):
            uid = f"pg_{i:02d}"
            if not db.get(M.User, uid):
                db.add(M.User(id=uid, email=f"{uid}@t.example", handle=f"@zqpage{i:02d}", name=f"Zqpage Person {i:02d}", role="user", password_hash="!x"))
        db.commit()


def _ask(client, h, **kw):
    return client.get("/search/all", headers=h, params={"q": "zqpage", "cats": "people", "limit": 5, **kw})


def test_pages_of_one_category_never_repeat_and_say_when_more_follow(client, riya, admin):
    _seed()
    set_features(client, admin, unifiedSearch=True, searchPaging=True)
    try:
        pages, flags = [], []
        for p in (0, 1, 2):
            r = _ask(client, riya, page=p); assert r.status_code == 200, r.text
            pages.append([x["id"] for x in r.json()["results"]["people"]]); flags.append(r.json()["more"]["people"])
        ids = [i for pg in pages for i in pg]
        assert [len(pg) for pg in pages] == [5, 5, 2], pages
        assert len(ids) == len(set(ids)) == 12, ids           # no person twice across the pages
        assert flags == [True, True, False], flags
    finally:
        set_features(client, admin, unifiedSearch=False, searchPaging=False)


def test_a_page_is_refused_with_the_switch_off_and_for_more_than_one_category(client, riya, admin):
    set_features(client, admin, unifiedSearch=True)
    try:
        assert _ask(client, riya, page=1).status_code == 404               # searchPaging OFF
        assert "more" not in _ask(client, riya).json()                     # OFF: the answer is as before
        set_features(client, admin, searchPaging=True)
        r = client.get("/search/all", headers=riya, params={"q": "zqpage", "cats": "people,posts", "page": 1})
        assert r.status_code == 400, r.text
    finally:
        set_features(client, admin, unifiedSearch=False, searchPaging=False)


def test_paged_search_is_rate_limited_per_user(client, riya, admin, monkeypatch):
    from app import ratelimit as RL
    monkeypatch.setitem(RL.WRITE_LIMITS, "search_page", (1, 1000, 60))
    _seed()
    set_features(client, admin, unifiedSearch=True, searchPaging=True)
    try:
        assert _ask(client, riya, page=1).status_code == 200
        assert _ask(client, riya, page=2).status_code == 429      # the second page in this minute: refused for this person
    finally:
        set_features(client, admin, unifiedSearch=False, searchPaging=False)


def test_more_counts_what_the_finder_returned_so_a_dropped_repeat_never_hides_a_page():
    from app.search_all import _page_of
    rows = [{"id": "a"}, {"id": "a"}, {"id": "b"}, {"id": "c"}]          # the finder filled the 4 asked, one row twice
    page, more = _page_of(rows, 0, 3, 4)
    assert [x["id"] for x in page] == ["a", "b", "c"] and more is True
    assert _page_of(rows[:2], 0, 3, 4)[1] is False                       # fewer than asked: the end
