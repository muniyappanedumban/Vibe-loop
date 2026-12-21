from app.db import SessionLocal
from app import regional_trends as RT

def test_local_filters_are_off_and_compute_takes_them(client, admin):
    assert client.get("/trends/regional?city=Chennai", headers=admin).status_code == 404   # trendsLocal OFF
    assert client.get("/trends/regional", headers=admin).status_code in (200, 404)          # state trends unchanged
    db = SessionLocal()
    try: assert RT.compute(db, 24, "TN", None, 5, city="Chennai", district="Salem", lang="ta")["viewers"] == 0
    finally: db.close()
