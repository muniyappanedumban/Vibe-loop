"""Quotations in a Hush business chat: OFF by default, business accounts only, GST split, valid days, only the customer answers once."""
from app import biz_quotes as Q

def test_totals_split_gst():
    t = Q.totals([{"qty": 2, "paise": 10000}, {"qty": 1, "paise": 5001}], 18)
    assert t == {"subtotal": 25001, "cgst": 2250, "sgst": 2250, "total": 29501}

def test_off_by_default(client, riya):
    assert client.get("/quotes/qt_x", headers=riya).status_code == 404
    assert client.post("/quotes/qt_x/answer", headers=riya, json={"yes": True}).status_code == 404
    assert client.post("/conv/c1/quotes", headers=riya, json={"lines": [{"title": "Cake", "qty": 1, "paise": 50000}]}).status_code == 404
