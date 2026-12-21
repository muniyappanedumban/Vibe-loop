from app.appearance_cfg import validate

def test_schedule_takes_sunset_to_sunrise_and_still_checks_times():
    assert validate({"appearance": {"schedule": {"from": "sunset", "to": "sunrise"}}}) is None
    assert validate({"appearance": {"schedule": {"from": "19:00", "to": "07:00"}}}) is None
    assert validate({"appearance": {"schedule": {"from": "sunset", "to": "07:00"}}})
    assert validate({"appearance": {"schedule": {"from": "dusk", "to": "sunrise"}}})
