"""IST calendar day for activity analytics; API docs hidden in prod (DP-04)."""
import datetime as dt
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app import activity as A
from app.config import api_docs_settings
from app.db import SessionLocal

def ms(y, mo, d, h, mi, tz):  # wall-clock time in tz → epoch ms
    return int(dt.datetime(y, mo, d, h, mi, tzinfo=tz).timestamp() * 1000)

def test_today_is_ist_day():
    t = ms(2026, 11, 27, 0, 30, A.IST)          # 00:30 IST on 27 Nov = 19:00 UTC on 26 Nov
    assert A.today(t) == "2026-11-27"
    assert A.today(ms(2026, 11, 26, 23, 59, A.IST)) == "2026-11-26"
    assert A.today(ms(2026, 11, 26, 18, 30, dt.timezone.utc)) == "2026-11-27"   # exactly IST midnight
    assert A.day_start_ms("2026-11-27") == ms(2026, 11, 27, 0, 0, A.IST)

def test_touch_at_0030_ist_records_that_day(client, riya, monkeypatch):
    t = ms(2026, 11, 27, 0, 30, A.IST)
    monkeypatch.setattr(A, "now_ms", lambda: t); A.reset_memo()
    db = SessionLocal(); A.touch(db, "usr_riya")
    days = {r.day for r in db.query(A.ActiveDay).filter_by(user_id="usr_riya")}; db.close()
    assert "2026-11-27" in days and "2026-11-26" not in days

def test_api_docs_off_in_prod_on_in_dev():
    assert api_docs_settings(True, "") == {"docs_url": None, "redoc_url": None, "openapi_url": None}
    assert api_docs_settings(False, "") == {}
    assert api_docs_settings(True, "1") == {}            # owner override
    prod = TestClient(FastAPI(**api_docs_settings(True, "")))
    assert prod.get("/docs").status_code == 404 and prod.get("/redoc").status_code == 404 and prod.get("/openapi.json").status_code == 404

def test_api_docs_served_in_dev(client):
    assert client.get("/openapi.json").status_code == 200 and client.get("/docs").status_code == 200
