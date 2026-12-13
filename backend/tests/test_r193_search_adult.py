"""R193: /search/all drops the post ids adult_posts.hidden_for returns for this viewer (one call per post category; empty while adultBlock is OFF)."""
from tests.test_v5 import set_features
from tests.test_search_all import ask


def test_hidden_posts_leave_search(client, riya, admin, monkeypatch):
    set_features(client, admin, unifiedSearch=True)
    try:
        full = [p["id"] for p in ask(client, riya, "the", cats="posts", limit=20).json()["results"].get("posts", [])]
        assert full, "seed has posts matching 'the' (one or two letters only match the start of a word: routes_search2.has)"
        import app.adult_posts as AP
        seen = []
        monkeypatch.setattr(AP, "hidden_for", lambda db, v, ids: (seen.append(list(ids)), {full[0]})[1])
        got = [p["id"] for p in ask(client, riya, "the", cats="posts", limit=20).json()["results"]["posts"]]
        assert full[0] not in got and set(got) == set(full) - {full[0]} and len(seen) == 1
        monkeypatch.setattr(AP, "hidden_for", lambda db, v, ids: set())
        assert [p["id"] for p in ask(client, riya, "the", cats="posts", limit=20).json()["results"]["posts"]] == full
    finally: set_features(client, admin, unifiedSearch=False)
