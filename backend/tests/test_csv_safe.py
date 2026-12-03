from app import campaign_reports as CR
from app.csv_safe import row
from app.routes_books import as_csv

def test_formulas_are_text_and_numbers_stay():
    assert row(["=1+1", "+cmd", "-x", "@sum", "\tx", "-12.50", "+919876543210", "Chennai", "", 7, None]) == ["'=1+1", "'+cmd", "'-x", "'@sum", "'\tx", "-12.50", "'+919876543210", "Chennai", "", 7, None]

def test_books_and_campaign_reports_use_it():
    assert "'=HYPER" in as_csv([{"name": "=HYPERLINK(1)", "n": -5}], "x").body.decode()
    r = {"id": "c1", "name": "=1+1", "byDay": [], "invalid": {"total": 0, "byReason": {}}, "breakdowns": {"city": [{"key": "@evil", "viewers": 9}]}}
    out = CR.to_csv(r); assert "'=1+1" in out and "'@evil" in out
