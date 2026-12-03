"""Audit E/039 quiet hours per night (features.quietDays) and E/036 Glow pushes in bundles by count (features.pushBundles), both OFF."""
import pytest
from app.config_resolver import BASE
from app.notif_rules import bundle_ready
from app.push import in_quiet_hours
from tests.test_quiet_weekend import at

Q = {"on": True, "from": 22, "to": 7, "tzOffsetMin": 330, "weekend": {"on": True, "from": 23, "to": 9}}


def test_one_night_has_its_own_times():
    s = {"quietHours": {**Q, "days": {"3": {"from": 20, "to": 6}, "4": {"off": True}}}}     # Thursday earlier, Friday none
    assert in_quiet_hours(s, at(2026, 12, 3, 20)) and not in_quiet_hours(s, at(2026, 12, 4, 6))      # Thu 20:30; Fri 06:30: Thursday's night is over
    assert not in_quiet_hours(s, at(2026, 12, 4, 23)) and not in_quiet_hours(s, at(2026, 12, 5, 2))  # Friday's night: none, the weekend times included
    assert in_quiet_hours(s, at(2026, 12, 5, 23)) and in_quiet_hours(s, at(2026, 12, 7, 22))         # the others as before


@pytest.mark.parametrize("bad", [[], "x", {"3": 5}, {"3": None}])
def test_unreadable_days_are_left_out(bad):
    assert in_quiet_hours({"quietHours": {**Q, "days": bad}}, at(2026, 12, 3, 22))


def test_a_bundle_goes_out_by_time_or_count():
    d = {"on": True, "everyMin": 60}
    assert bundle_ready(d, 1, 3_600_000) and not bundle_ready(d, 50, 3_599_999)
    assert bundle_ready({**d, "atCount": 5}, 5, 0) and not bundle_ready({**d, "atCount": 5}, 4, 0) and not bundle_ready({**d, "atCount": "5"}, 9, 0)


def test_routes(client, riya, monkeypatch):
    night = {"quietHours": {"on": True, "days": {"4": {"from": 23, "to": 10}, "5": {"off": True}}}}; bundle = {"digest": {"on": True, "atCount": 5}}
    patch = lambda b: client.patch("/me/hush-settings", headers=riya, json=b)
    assert patch(night).status_code == 403 and client.put("/me/notif-rules", headers=riya, json=bundle).status_code == 403
    for k in ("quietDays", "pushBundles"): monkeypatch.setitem(BASE["features"], k, True)
    from app.cache import cache; cache.clear()
    assert patch(night).json()["quietHours"]["days"] == {"4": {"from": 23, "to": 10}, "5": {"off": True}}
    assert patch({"quietHours": {"days": {"5": None}}}).json()["quietHours"]["days"] == {"4": {"from": 23, "to": 10}}    # the other night stays
    for b in ({"7": {"off": True}}, {"1": {"from": 24}}): assert patch({"quietHours": {"days": b}}).status_code == 422
    assert client.put("/me/notif-rules", headers=riya, json=bundle).json()["digest"]["atCount"] == 5
    assert client.put("/me/notif-rules", headers=riya, json={"digest": {"atCount": 7}}).status_code == 400
    assert "atCount" not in client.put("/me/notif-rules", headers=riya, json={"digest": {"atCount": 0}}).json()["digest"]

def test_a_count_saved_before_the_switch_went_off_is_not_used(monkeypatch):
    import time
    from types import SimpleNamespace as N
    from app import notif_rules as NR, push, realtime, routes_wellbeing
    on = {"v": False}; sent = []; user = N(id="u", settings={})
    class Db:      # no database: two updates wait, for a bundle of two, long before its time
        def scalars(self, *_): return N(all=lambda: [N(key="u", value={"items": ["a", "b"], "since": int(time.time() * 1000)})])
        def get(self, *_): return user
        def merge(self, *_): pass
        def commit(self): pass
    monkeypatch.setattr(realtime, "feature", lambda db, u, k: on["v"]); monkeypatch.setattr(routes_wellbeing, "quiet_now", lambda db, u: False)
    monkeypatch.setattr(NR, "digest_of", lambda db, u: {"on": True, "everyMin": 60, "atCount": 2}); monkeypatch.setattr(push, "queue", lambda *a, **k: sent.append(a))
    assert NR.digest_due(Db()) == 0 and not sent
    on["v"] = True; assert NR.digest_due(Db()) == 1 and len(sent) == 1
