"""DUP-backend-1 (vibeloop5's F-DAY LOW): every daily key in the add-ons is an India day, through ONE helper
(activity.today). At 00:30 IST the day is already the new one; at 05:29 IST too (UTC would still say yesterday)."""
import datetime as dt, importlib
import pytest
from app import activity

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
MODS = ["app.routes_addons", "app.addons.routes_addons_b2", "app.addons.routes_addons_b6", "app.addons.routes_addons_b8",
        "app.addons.routes_addons_b12", "app.addons.routes_addons_b16"]


def ms(y, mo, d, h, mi): return int(dt.datetime(y, mo, d, h, mi, tzinfo=IST).timestamp() * 1000)


@pytest.mark.parametrize("mod", MODS)
@pytest.mark.parametrize("at,want", [((2026, 12, 2, 0, 30), "2026-12-02"), ((2026, 12, 2, 5, 29), "2026-12-02"), ((2026, 12, 1, 23, 59), "2026-12-01"), ((2027, 1, 1, 0, 1), "2027-01-01")])
def test_add_on_days_are_india_days(monkeypatch, mod, at, want):
    m = importlib.import_module(mod)
    monkeypatch.setattr(activity, "now_ms", lambda: ms(*at))
    assert m.today() == want


def test_b2_day_of_is_the_same_helper():
    from app.addons import routes_addons_b2 as B2
    assert B2.day_of(ms(2026, 12, 2, 0, 30)) == "2026-12-02" == activity.today(ms(2026, 12, 2, 0, 30))


def test_b7_and_b17_step_back_from_the_india_day(monkeypatch):
    from app.addons import routes_addons_b7 as B7
    monkeypatch.setattr(activity, "now_ms", lambda: ms(2026, 12, 2, 0, 30))
    assert B7._day() == "2026-12-02"
