"""C/8: the holiday list staff keep under Support hours, for anyone choosing a date (features.holidayDates, OFF)."""
import datetime as dt
from app.config_resolver import BASE
from app.holidays import IST, upcoming
from tests.conftest import login

def test_only_real_days_ahead_in_order():
    t = dt.date(2027, 1, 20); row = lambda d, n="X", **k: {"date": d, "name": n, **k}      # noqa: E731
    rows = [row("2027-08-15", "Independence Day"), row("2027-01-26", "Republic Day", kind="festival"), row("2027-01-26", "Republic Day"), row("2027-01-19"), row("2029-01-01"), row("2027-02-31"), row("2027-03-01", " "), row("2027-03-02", None), {"date": "2027-03-03"}, "x"]
    assert [x["name"] for x in upcoming(rows, t)] == ["Republic Day", "Independence Day"]
    assert upcoming([row("2027-01-20")], t) and upcoming(None, t) == [] and upcoming({"a": 1}, t) == []

def test_off_then_the_staffs_own_list(client):
    h = login(client, "riya@vibeloop.app"); a = login(client, "admin@vibeloop.app"); day = (dt.datetime.now(IST).date() + dt.timedelta(days=9)).isoformat()
    assert BASE["features"]["holidayDates"] is False and client.get("/holidays", headers=h).status_code == 404
    was = client.get("/admin/support/hours", headers=a).json()["holidays"]
    try:
        assert client.put("/admin/support/hours", headers=a, json={"holidays": [{"date": day, "name": "Test Day", "kind": "public"}]}).status_code == 200
        assert client.put("/admin/config/base", headers=a, json={"features": {"holidayDates": True}}).status_code == 200
        assert client.get("/holidays", headers=h).json() == {"items": [{"date": day, "name": "Test Day", "kind": "public"}]}
        assert client.get("/holidays").status_code == 401
    finally:
        client.put("/admin/config/base", headers=a, json={"features": {"holidayDates": False}}); client.put("/admin/support/hours", headers=a, json={"holidays": was})
