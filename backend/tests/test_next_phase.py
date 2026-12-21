"""Next phase (owner 21 Dec): 60 ideas, every new switch OFF, no duplicate of an existing switch, money ones marked money."""
from app import next_phase as N
from app.config_resolver import BASE
from app.feature_registry import META


def test_sixty_ideas_numbered_once():
    assert [i[0] for i in N.IDEAS] == list(range(1, 61))


def test_new_switches_off_and_registered():
    for k in N.NEW_KEYS:
        assert BASE["features"][k] is False, k
        assert k in META, k
    assert len(set(N.NEW_KEYS)) == len(N.NEW_KEYS)


def test_existing_modules_get_no_new_switch():
    for n, k, _m, _l, ext in N.IDEAS:
        assert bool(k) != bool(ext), n


def test_money_ideas_marked_money():
    for k in N.MONEY:
        assert META[k][2] == "money", k
