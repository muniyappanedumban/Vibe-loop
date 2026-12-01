"""Curated #039: weekend quiet hours differ from weekdays; overnight windows belong to the evening they start."""
from datetime import datetime, timezone, timedelta
from app.push import in_quiet_hours

IST = timedelta(minutes=330)
def at(y, mo, d, h): return datetime(y, mo, d, h, 30, tzinfo=timezone.utc) - IST  # local IST time → UTC

S = {"quietHours": {"on": True, "from": 22, "to": 7, "tzOffsetMin": 330, "weekend": {"on": True, "from": 23, "to": 9}}}


def test_weekday_vs_weekend():
    # 2026-12-03 is a Thursday
    assert in_quiet_hours(S, at(2026, 12, 3, 22))          # Thu 22:30 — weekday window
    assert not in_quiet_hours(S, at(2026, 12, 4, 7))       # Fri 07:30 — Thursday night ended at 7
    assert not in_quiet_hours(S, at(2026, 12, 4, 22))      # Fri 22:30 — weekend window starts at 23
    assert in_quiet_hours(S, at(2026, 12, 4, 23))          # Fri 23:30
    assert in_quiet_hours(S, at(2026, 12, 5, 8))           # Sat 08:30 — tail of Friday's weekend window
    assert in_quiet_hours(S, at(2026, 12, 6, 8))           # Sun 08:30 — tail of Saturday's
    assert in_quiet_hours(S, at(2026, 12, 6, 22))          # Sun 22:30 — weekday window again
    assert not in_quiet_hours(S, at(2026, 12, 7, 8))       # Mon 08:30
    off = {"quietHours": {**S["quietHours"], "weekend": {"on": False}}}
    assert in_quiet_hours(off, at(2026, 12, 4, 22)) and not in_quiet_hours(off, at(2026, 12, 5, 8))


def test_patch_weekend(client, riya):
    r = client.patch("/me/hush-settings", headers=riya, json={"quietHours": {"on": True, "from": 22, "to": 7, "weekend": {"on": True, "from": 23, "to": 9}}})
    assert r.status_code == 200, r.text
    q = client.get("/me/hush-settings", headers=riya).json()["quietHours"]
    assert q["weekend"] == {"on": True, "from": 23, "to": 9}
    assert client.patch("/me/hush-settings", headers=riya, json={"quietHours": {"weekend": {"on": True, "from": 30}}}).status_code == 422
