"""The "How is LoopVib for you?" question (CAT10K M054.A09): rarely asked, per app, and nobody can be found from an answer."""
import pytest
from sqlalchemy import select
from app import catalog10k, config_resolver as R, models as M, routes_app_feedback as F
from app.cache import cache
from app.db import SessionLocal

def age(uid, days):
    with SessionLocal() as db: db.get(M.User, uid).created_at = M.now_ms() - days * 86_400_000; db.commit()

def test_feedback_prompt_rules(client, riya, admin):
    """As in the released version: its app asks exactly this."""
    due = lambda app="glow": client.get(f"/feedback/due?app={app}", headers=riya).json()  # noqa: E731
    age("usr_riya", 3); assert due() == {"due": False}
    age("usr_riya", 30); assert due() == {"due": True}
    assert client.post("/feedback", headers=riya, json={"app": "glow", "score": 4, "note": "love the Fresh tab"}).status_code == 200
    assert due() == {"due": False} and due("hush") == {"due": True}      # per app
    s = client.get("/admin/feedback", headers=admin).json(); assert s["count"] >= 1 and s["notes"][0]["note"] == "love the Fresh tab" and "user" not in s["notes"][0] and s["notes"][0]["at"]
    assert client.get("/admin/feedback", headers=riya).status_code == 403

def test_asked_once_and_no_names(client, riya, monkeypatch):
    age("usr_riya", 30); due = lambda: client.get("/feedback/due", headers=riya).json()["due"]  # noqa: E731
    give = lambda **k: client.post("/feedback", json=k, headers=riya).status_code  # noqa: E731
    assert due() and give(score=6) == 422 and give() == 200 and not due()                    # "not now": not asked again, but may still answer
    assert give(score=4, note=" good ") == 200 and give(score=1) == 409
    with SessionLocal() as db:
        row = db.scalars(select(M.KV).where(M.KV.ns == F.NS)).one(); assert "riya" not in row.key + str(row.value) and set(row.value) == {"app", "score", "note"}
        assert db.get(M.KV, (F.LAST, "usr_riya:glow")).value == {"week": F.week(), "gave": True}
    w = F.week(); monkeypatch.setattr(F, "week", lambda: w + F.EVERY); assert due()
    monkeypatch.setattr(F, "week", lambda: w + F.KEEP + 1); assert give(score=2) == 200
    with SessionLocal() as db: assert [x.value["score"] for x in db.scalars(select(M.KV).where(M.KV.ns == F.NS))] == [2]      # the old answer is gone

def test_answers_of_the_released_version_still_count(client, riya, admin):
    age("usr_riya", 400); now = M.now_ms(); row = lambda k, at: M.KV(ns=F.NS, key=k, value={"app": "glow", "score": 5, "note": k, "at": at})  # noqa: E731
    with SessionLocal() as db: db.add_all([row("00ab", now), row("ffab", now - 200 * 86_400_000), M.KV(ns=F.LAST, key="usr_riya:glow", value={"at": now - 5000})]); db.commit()
    assert client.get("/feedback/due", headers=riya).json() == {"due": False} and [n["note"] for n in client.get("/admin/feedback", headers=admin).json()["notes"]] == ["00ab"]
    assert client.post("/feedback", headers=riya, json={"app": "hush", "score": 3}).status_code == 200
    with SessionLocal() as db: assert db.get(M.KV, (F.NS, "00ab")) and db.get(M.KV, (F.NS, "ffab")) is None

def test_old_rows_no_longer_name_anybody(client):
    at = 123 * F.WEEK + 456_789
    with SessionLocal() as db:
        db.add_all([M.KV(ns=F.NS, key="00ab", value={"app": "glow", "score": 1, "note": "n", "at": at}), M.KV(ns=F.LAST, key="usr_riya:glow", value={"at": at}), M.KV(ns=F.LAST, key="u1:glow", value={"week": 5, "gave": True})]); db.commit()
        assert (F.blur_old(db), F.blur_old(db)) == (2, 0)
    with SessionLocal() as db:
        a, b = db.get(M.KV, (F.NS, "00ab")).value, db.get(M.KV, (F.LAST, "usr_riya:glow")).value
        assert a == {"app": "glow", "score": 1, "note": "n", "at": 123 * F.WEEK} and b == {"at": 123 * F.WEEK} and db.get(M.KV, (F.LAST, "u1:glow")).value == {"week": 5, "gave": True}

def test_switched_off_in_the_catalogue(client, riya, monkeypatch):
    age("usr_riya", 30); monkeypatch.setattr(catalog10k, "enabled", lambda *a: False)
    assert client.get("/feedback/due", headers=riya).json() == {"due": False} and client.post("/feedback", headers=riya, json={"score": 5}).status_code == 403

@pytest.fixture(autouse=True)
def image_alt(client, monkeypatch):
    """Describing a photo has a switch in our version (features.imageAlt)."""
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(R.BASE["features"], "imageAlt", True); cache.clear(); yield; cache.clear()

def test_post_media_alt_text(client, riya):
    """CAT10K M050.A09: a description per photo is stored with the post's media and returned to readers."""
    from tests.test_v6 import upload_png
    a, b = upload_png(client, riya), upload_png(client, riya)
    r = client.post("/posts", headers=riya, json={"kind": "photo", "text": "chai time", "media": [{"url": a, "alt": "  Two friends   sharing chai "}, {"url": b}]})
    assert r.status_code == 200, r.text
    m = client.get(f"/posts/{r.json()['id']}", headers=riya).json()["media"]
    assert m[0]["alt"] == "Two friends sharing chai" and "alt" not in m[1]

def test_public_retention_view(client, admin):
    client.put("/admin/retention/policy", headers=admin, json={"searchHistoryDays": 90, "scheduled": True})
    r = client.get("/retention/policy").json()
    hist = next(i for i in r["items"] if i["what"] == "Your search history")
    assert hist == {"what": "Your search history", "days": 90, "text": "Deleted after 90 days"} and r["dataRequestDays"] >= 1


def test_a_note_keeps_no_number_address_or_code(client, riya, monkeypatch):
    monkeypatch.setitem(R.BASE["features"], "feedbackAnytime", True); cache.clear() if hasattr(cache, "clear") else None
    r = client.post("/feedback/anytime", headers=riya, json={"score": 1, "note": "Calls drop every 10 minutes. Ring me on 98765 43210 or meera@example.com, my OTP is 482913"}); assert r.status_code == 200, r.text
    with SessionLocal() as db: note = db.scalars(select(M.KV).where(M.KV.ns == F.NS)).one().value["note"]
    assert note.startswith("Calls drop every 10 minutes") and not any(x in note for x in ("98765", "43210", "meera", "482913")), note
