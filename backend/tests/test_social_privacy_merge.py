"""PUT /social-prefs changes only the privacy switches it was sent."""
import pytest
from app import main, models as M

APP = {"privateAccount": False, "teenSpace": False, "hideLikes": True, "commentGuard": True, "guardWords": ["x"], "msgRequests": True}   # useSocial.prefs()
CHOSEN = {k: v for k, v in APP.items() if k not in ("privateAccount", "teenSpace")}   # "off" in an echo is nobody's choice: private_account.echoed


class DB:
    info = {}      # a real session has a per-session dict and can read the rules (the registry caches them there)
    def get(self, *a, **k): return None
    def commit(self): pass
    def refresh(self, *a, **k): pass      # the row lock: tests/test_profile_lock.py


def me(**privacy): return M.User(id="u", handle="@u", email="u", name="u", role="creator", settings={}, social={"privacy": privacy, "keep": 1}, profile={}, suspended=False)
def put(u, **body): return main.put_social(dict(body), u, DB())["privacy"]


@pytest.fixture(autouse=True)
def no_activity(monkeypatch): monkeypatch.setattr("app.routes_security.changed", lambda *a, **k: None)      # "My activity" asks the database; this file is only about what is kept


@pytest.mark.parametrize("on", [True, False])
def test_saving_from_the_app_keeps_the_search_engine_choice(on):
    u = me(searchEngines=on, hideLikes=False); assert put(u, privacy=APP) == {**CHOSEN, "searchEngines": on} and u.social["keep"] == 1


def test_one_switch_alone(): assert put(me(hideLikes=False, commentGuard=True), privacy={"hideLikes": True}) == {"hideLikes": True, "commentGuard": True}
def test_null_and_empty_change_nothing():
    for v in (None, {}): assert put(me(hideLikes=True), privacy=v) == {"hideLikes": True}
def test_search_engines_is_set_only_by_its_own_route():
    assert put(me(), privacy={"searchEngines": True}) == {} and put(me(searchEngines=False), privacy={"searchEngines": True}) == {"searchEngines": False}
def test_lists_are_replaced_not_merged(): assert put(me(guardWords=["a", "b"]), privacy={"guardWords": []}) == {"guardWords": []}
def test_other_keys_do_not_touch_privacy(): u = me(hideLikes=True); main.put_social({"interests": ["Food"]}, u, DB()); assert u.social["privacy"] == {"hideLikes": True}
