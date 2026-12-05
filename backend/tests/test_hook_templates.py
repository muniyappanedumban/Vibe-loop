"""L1101 Hook 3 (features.hookTemplates, OFF): GET /studio/hooks lists active templates; staff manage them at /admin/hooks (audited)."""
import pytest
from sqlalchemy import select
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.hook_templates import fill, TEXT_MAX


@pytest.fixture()
def on(monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "hookTemplates", True); cache.clear(); yield; cache.clear()


def test_off_by_default_refused(client, riya):
    assert BASE["features"]["hookTemplates"] is False
    assert client.get("/studio/hooks", headers=riya).status_code == 403
    assert client.post("/studio/hooks/fill", headers=riya, json={"id": "h1", "topic": "chai"}).status_code == 403


def test_list_active_only_and_seeded(client, riya, admin, on):
    items = client.get("/studio/hooks", headers=riya).json()["items"]
    assert len(items) >= 8 and all(i["seconds"] == 3 and "{topic}" in i["pattern"] for i in items)
    hid = items[0]["id"]
    assert client.put(f"/admin/hooks/{hid}", headers=admin, json={"active": False}).status_code == 200
    assert hid not in [i["id"] for i in client.get("/studio/hooks", headers=riya).json()["items"]]
    assert client.post("/studio/hooks/fill", headers=riya, json={"id": hid, "topic": "x"}).status_code == 404
    assert hid in [i["id"] for i in client.get("/admin/hooks", headers=admin).json()["items"]]
    client.put(f"/admin/hooks/{hid}", headers=admin, json={"active": True})


def test_admin_crud_staff_and_audit(client, riya, admin, on):
    assert client.get("/admin/hooks", headers=riya).status_code == 403
    assert client.post("/admin/hooks", headers=riya, json={"title": "T", "pattern": "{topic} now", "style": "reveal"}).status_code == 403
    r = client.post("/admin/hooks", headers=admin, json={"title": "Fresh", "pattern": "Fresh {topic} today", "style": "question"})
    assert r.status_code == 200; hid = r.json()["id"]
    assert client.put(f"/admin/hooks/{hid}", headers=riya, json={"active": False}).status_code == 403
    assert client.put(f"/admin/hooks/{hid}", headers=admin, json={"title": "Fresher"}).json()["title"] == "Fresher"
    assert client.put("/admin/hooks/nope", headers=admin, json={"active": False}).status_code == 404
    with SessionLocal() as db:
        acts = list(db.scalars(select(M.Audit.action).where(M.Audit.detail.like(f"{hid}%"))))
    assert "hooks.add" in acts and "hooks.edit" in acts


def test_bad_style_refused(client, admin, on):
    assert client.post("/admin/hooks", headers=admin, json={"title": "Bad", "pattern": "{topic}", "style": "explode"}).status_code == 422
    assert client.put("/admin/hooks/h1", headers=admin, json={"style": "explode"}).status_code == 422


def test_topic_filled_safely_and_capped(client, riya, on):
    assert fill("Love {topic}?", "<b>chai</b>{x}") == "Love bchai/bx?"
    assert fill("{topic}", "") == "this"
    assert len(fill("{topic} {topic}", "y" * 500)) <= TEXT_MAX
    r = client.post("/studio/hooks/fill", headers=riya, json={"id": "h2", "topic": "Mumbai\nstreet food"}).json()
    assert r["text"] == "Did you know this about Mumbai street food?" and r["seconds"] == 3


def test_hook_text_goes_through_the_text_rules(client, riya, on, monkeypatch):
    """Second read: the filled hook is shown over a public Flick, so it is checked like the caption, and a refusal stops the post."""
    from app import safety_rules
    from app.db import SessionLocal
    from app import models as M
    with SessionLocal() as db:
        db.add(M.MediaFile(id="hookvid", owner_id="usr_riya", mime="video/mp4", size=100, kind="video", name="hookvid.mp4")); db.commit()
    seen = []
    def refuse(db, u, app, text, *a, **k):
        seen.append(text)
        if "badword" in text: raise safety_rules.HTTPException(403, "a rule matches")
    monkeypatch.setattr(safety_rules, "check", refuse)
    r = client.post("/posts", headers=riya, json={"text": "", "mediaUrl": "/media/hookvid.mp4", "kind": "motion", "hook": {"id": "h2", "topic": "badword"}})
    assert r.status_code == 403 and any("badword" in t for t in seen)
