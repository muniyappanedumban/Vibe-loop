"""Audit A/L3 public transparency report: OFF, published only by staff, exactly what they saw, small numbers never shown."""
from app import models as M, transparency as T
from app.db import SessionLocal


def test_small_numbers_stay_hidden():
    assert T._fold({"scam": 40, "harassment": 12, "self_harm": 2}) == {"scam": 40, "other": 14}        # 2 alone could be worked out from the total
    assert T._fold({"scam": 40, "other": 3, "self_harm": 9}) == {"scam": 40, "other": 12} and T._fold({"scam": 20}) == {"scam": 20} and T._fold({}) == {}
    assert T._share(5, 100) is None and T._share(95, 100) is None and T._share(0, 100) == 0 and T._share(100, 100) == 100 and T._share(50, 100) == 50 and T._share(0, 0) is None


def test_publish(client, admin, riya):
    url = "/admin/transparency?half=2025-H1"; put = lambda **x: client.put("/admin/transparency", headers=admin, json={"half": "2025-H1", "reason": "half-yearly report", **x})  # noqa: E731
    assert client.get(url, headers=riya).status_code == 403 and client.get(url, headers=admin).status_code == 404 and client.get("/_site/transparency").status_code == 404
    assert client.put("/admin/config/base", headers=admin, json={"features": {"transparencyReport": True}}).status_code == 200
    at = T._span("2025-H1")[0] + 5
    with SessionLocal() as db:
        db.add_all([M.Ticket(id=f"tr{i}", code=f"TR{i}", reporter_id="u4", category="scam" if i < 30 else "payment", details="secret words", at=at, updated_at=at) for i in range(35)]); db.commit()
    d = client.get(url, headers=admin).json()
    assert d["over"] and d["published"] is None and d["report"]["complaints"] == 30 and d["report"]["kinds"] == {"scam": 30}      # a payment question is no complaint
    assert client.get("/_site/transparency").status_code == 404                                                                  # nothing is published by itself
    assert put(publish=True, seen={**d["report"], "complaints": 1}).status_code == 409 and put(publish=True, seen=d["report"]).status_code == 200
    page = client.get("/_site/transparency"); assert page.status_code == 200 and "January to June 2025" in page.text and "secret words" not in page.text and "@" not in page.text.split("<main>")[1].split("</main>")[0]
    with SessionLocal() as db: db.get(M.Ticket, "tr1").category = "other"; db.commit()
    assert client.get(url, headers=admin).json()["published"]["report"] == d["report"]                                           # kept as published
    assert client.put("/admin/transparency", headers=admin, json={"half": "2099-H1", "publish": True, "seen": {}, "reason": "too early"}).status_code == 409
    assert put(publish=False).json()["published"] is None and client.get("/_site/transparency").status_code == 404
