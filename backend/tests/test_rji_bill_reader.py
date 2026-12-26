"""RAJI bill reader (idea 21): suggests amount, due date and payee from the words on a bill; OFF answers 404."""
from app.rji_vision import bill_parts


def test_bill_parts():
    b = bill_parts("TANGEDCO Electricity\nConsumer No 0412\nUnits 230\nTotal Amount Rs. 1,845.50\nDue Date: 28/12/2026\n")
    assert b == {"amount": 1845.5, "due": "28/12/2026", "payee": "TANGEDCO Electricity"}
    assert bill_parts("Jio Postpaid\nAmount payable ₹ 599\nPay by 05 Jan 2027")["due"] == "05 Jan 2027"
    assert bill_parts("") == {"amount": None, "due": None, "payee": None}


def test_bill_reader_off(client, riya):
    r = client.post("/rji/vision/bill", files={"file": ("b.png", b"x", "image/png")}, headers=riya); assert r.status_code == 404
