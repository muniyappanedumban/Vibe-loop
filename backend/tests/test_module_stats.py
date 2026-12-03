"""Item 34: use of each part of the app, counted once a day."""
from app import activity as A, models as M, module_stats as S
from app.db import SessionLocal


def test_modules(client, admin, riya, monkeypatch):
    y = A.day_add(A.today(), -1); at = A.day_start_ms(y) + 3_600_000; old = A.day_start_ms(A.day_add(y, -1)) + 5
    with SessionLocal() as db:
        for i in range(120): db.add(M.User(id=f"ms{i}", email=f"ms{i}@t.in", handle=f"@ms{i}", name="Stat", hue=1, role="creator", password_hash="x", state="TN" if i < 60 else "MH" if i < 115 else "KA"))
        db.flush()
        db.add_all([M.Post(id=f"ms{i}", author_id=f"ms{i}", kind="thought", text="x", at=at) for i in range(120)])
        db.add_all([M.Post(id="msb", author_id="ms0", kind="thought", text="x", at=at), M.Post(id="msc", author_id="ms0", kind="thought", text="x", at=old)]); db.commit()
    assert S.run() == S.BACK and S.run() == 0      # each day once
    get = lambda d=7: {x["key"]: x for x in client.get(f"/admin/analytics/modules?days={d}", headers=admin).json()["items"]}["posts"]  # noqa: E731
    p = get(); day = p["series"][-1]
    assert day["day"] == y and day["n"] >= 121 and day["n"] > day["people"] >= 120 and p["states"].get("TN") and "KA" not in p["states"], p["states"]      # five people are never a row
    assert p["before"] is not None and get(30)["before"] is None      # nothing to compare with: said so, not 0
    r = client.get("/admin/analytics/modules", headers=admin); assert "ms0" not in r.text and r.json()["counted"] == S.BACK
    assert client.get("/admin/analytics/modules", headers=riya).status_code == 403


def test_one_bad_day_does_not_stop_the_others(client, monkeypatch):
    y = A.day_add(A.today(), -1); real = S.count
    def bad(db, d):
        if d == y: raise RuntimeError("too slow")
        return real(db, d)
    monkeypatch.setattr(S, "count", bad); assert S.run() == S.BACK - 1
    monkeypatch.setattr(S, "count", real); assert S.run() == 1
