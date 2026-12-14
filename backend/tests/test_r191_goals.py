"""R191: six more objectives, each OFF until the admin offers it; each counts a real result, or says it isn't measured."""
from app import ads_goals as G

NEW = ("sales", "conversions", "products", "app_engagement", "store_visits", "local")


def test_new_goals_are_off_until_offered():
    assert set(NEW) <= set(G.goals_off({}))
    assert "sales" not in G.goals_off({"goalsOn": ["sales"]})
    assert all(k in G.LABEL for k in NEW)


def test_store_visits_is_not_counted_from_nothing():
    import inspect
    src = inspect.getsource(G.results)
    assert '"store_visits"' not in src          # no branch: it falls to "Not measured yet", never a made-up number
