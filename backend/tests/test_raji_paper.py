"""RAJI reads a paper (number 12 of the 16): only what the paper says, the photo goes, nothing is saved before the person's tap. The reading program itself isn't here: its words are given."""
import io
from datetime import date, datetime
import pytest
from PIL import Image
from app import models as M, raji_paper as P, read_text
from app.config_resolver import BASE
from app.db import SessionLocal

NOW = datetime(2026, 12, 16, 12, tzinfo=P.IST)
def test_only_what_the_paper_says():
    f = P.facts("TANGEDCO\nElectricity bill\nBill date: 01/12/2026\nDue date: 22 Dec 2026\nAmount payable: Rs. 1,240.00", NOW); assert (f["kind"], f["due"], f["amount"]) == ("Electricity bill", "2026-12-22", 124000)
    assert datetime.fromtimestamp(f["remind"] / 1000, P.IST).isoformat()[:16] == "2026-12-21T09:00" and P.says(f, NOW) == "Electricity bill: the last day is 22 December. The amount is ₹1,240. Shall I remind you on 21 December at 9 am?"
    f = P.facts("Green School\nparents meeting 05-01-27\nfee 18/12/26", NOW); assert f["due"] is None and f["others"] == ["2027-01-05", "2026-12-18"] and "Is one of these" in P.says(f, NOW)      # a day with no word for it is asked
    f = P.facts("Last date 10/12/2026 total 99", NOW); assert f["remind"] is None and "was 10 December" in P.says(f, NOW); assert P.facts("due date 17/12/2026", NOW)["remind"] == int(datetime(2026, 12, 17, 9, tzinfo=P.IST).timestamp() * 1000)
    assert P.days("45/13/2026 31-02-2026 7th March 2027") == [date(2027, 3, 7)] and P.facts("hello", NOW)["amount"] is None

@pytest.fixture
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    return lambda *ks: [monkeypatch.setitem(BASE["features"], k, True) for k in ks]

def _photo(client, h):
    b = io.BytesIO(); Image.new("RGB", (400, 600), "white").save(b, "JPEG"); r = client.post("/media", headers=h, files={"file": ("a.jpg", b.getvalue(), "image/jpeg")}); assert r.status_code == 200, r.text; return r.json()["url"]

def test_read_then_remind(client, riya, admin, on, monkeypatch):
    url = _photo(client, riya); ask = lambda u=url, h=riya: client.post("/raji/paper/read", headers=h, json={"url": u}); assert ask().status_code == 404; on("rji", "rjiScheduling", "rajiPaper")
    due = datetime.now(P.IST).date().replace(day=1); due = due.replace(year=due.year + 1) if due.month > 10 else due.replace(month=due.month + 2); monkeypatch.setattr(read_text, "words", lambda src: f"Water bill\nDue date {due:%d/%m/%Y}\nTotal 560")
    r = ask(); assert r.status_code == 200, r.text; d = r.json(); assert d["kind"] == "Water bill" and d["due"] == due.isoformat() and d["amount"] == 56000 and client.get("/rji/reminders", headers=riya).json()["items"] == []
    with SessionLocal() as db: assert db.get(M.MediaFile, url.split("/")[-1].split(".")[0]) is None      # the photo is gone
    it = client.post("/raji/paper/remind", headers=riya, json={"text": "Pay the water bill at 9", "at": d["remind"]}).json(); assert it["dueAt"] == d["remind"] and [t["dueAt"] for t in client.get("/rji/tasks", headers=riya).json()["items"]] == [d["remind"]]
    assert client.post("/raji/paper/remind", headers=riya, json={"text": "x", "at": 1000}).status_code == 422; assert ask().status_code == 404
    monkeypatch.setattr(read_text, "words", lambda src: None); assert ask(_photo(client, riya)).status_code == 503
    assert client.put("/admin/raji/extra", headers=admin, json={"papersPerDay": 1}).json()["papersPerDay"] == 1; assert ask(_photo(client, riya)).status_code == 429; assert ask(_photo(client, admin)).status_code == 404
