"""R94 F54: tests for admin modules that had none (beyond Saathi and Connect): hook templates, legal drafts, the match-room admin.
Each checks what staff may do, what a person outside staff may not, and what is refused."""
from app import models as M
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal


# ---- hook templates (features: Flicks hooks; staff list "config") ----
def test_hook_templates_add_then_switch_off_is_never_deleted(client, admin, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "hookTemplates", True); cache.clear()      # the studio list is behind its switch (OFF by default)
    ids = {t["id"] for t in client.get("/admin/hooks", headers=admin).json()["items"]}
    assert {"h1", "h2", "h3"} <= ids                                                   # the seeded starter list
    assert client.get("/admin/hooks", headers=riya).status_code in (401, 403)
    t = client.post("/admin/hooks", headers=admin, json={"title": "Quick tip", "pattern": "A tip about {topic}", "style": "question"}); assert t.status_code == 200, t.text
    hid = t.json()["id"]
    assert any(x["id"] == hid for x in client.get("/studio/hooks", headers=riya).json()["items"])
    assert client.put(f"/admin/hooks/{hid}", headers=admin, json={"active": False}).status_code == 200
    assert all(x["id"] != hid for x in client.get("/studio/hooks", headers=riya).json()["items"])      # off for people
    assert any(x["id"] == hid for x in client.get("/admin/hooks", headers=admin).json()["items"])      # but kept: posts may name it


def test_a_hook_with_no_words_is_refused(client, admin):
    assert client.post("/admin/hooks", headers=admin, json={"title": "Blank", "pattern": "   ", "style": "question"}).status_code == 400


def test_an_unknown_hook_is_404(client, admin):
    assert client.put("/admin/hooks/hk_nope", headers=admin, json={"active": False}).status_code == 404


# ---- legal drafts (privacy policy and terms, for the lawyer; never published by the server) ----
def test_legal_drafts_are_made_unpublished_once(client, admin, riya):
    r = client.post("/admin/legal/drafts", headers=admin)
    assert r.status_code == 200 and r.json()["published"] is False
    again = client.post("/admin/legal/drafts", headers=admin).json()
    assert again["made"] == []                                                           # nothing new the second time
    assert client.post("/admin/legal/drafts", headers=riya).status_code in (401, 403)


def test_a_page_staff_already_wrote_is_never_replaced(client, admin):
    from app.legal_drafts import rendered
    with SessionLocal() as db:
        slug = sorted(rendered(db).keys())[0]
        if not db.get(M.Page, slug):
            db.add(M.Page(slug=slug, module="both", kind="page", title="Staff title", summary="", body="staff words", published=False, version=1, updated_by="staff"))
            db.commit()
    client.post("/admin/legal/drafts", headers=admin)
    with SessionLocal() as db: assert db.get(M.Page, slug).body == "staff words"


def test_a_draft_shows_its_title_and_text_and_an_unknown_one_is_404(client, admin):
    from app.legal_drafts import rendered
    with SessionLocal() as db: slug = sorted(rendered(db).keys())[0]
    d = client.get(f"/admin/legal/drafts/{slug}", headers=admin)
    assert d.status_code == 200 and d.json()["slug"] == slug and d.json()["title"] and d.json()["body"]
    assert client.get("/admin/legal/drafts/no-such-page", headers=admin).status_code == 404


# ---- match rooms, the admin side (listing and saving need content rights; a ban names its person) ----
def test_match_list_is_saved_checked_and_banned_by_staff(client, admin, riya):
    assert client.put("/admin/match-vibes", headers=admin, json={"items": [{"sport": "golf", "home": "A", "away": "B", "startAt": 4102444800000}]}).status_code in (400, 422)      # sport is a fixed list
    assert client.put("/admin/match-vibes", headers=admin, json={"items": [{"sport": "chess", "home": "Same", "away": "same", "startAt": 4102444800000}]}).status_code == 400
    ok = client.put("/admin/match-vibes", headers=admin, json={"items": [{"sport": "chess", "home": "Rooks", "away": "Knights", "startAt": 4102444800000}]})
    assert ok.status_code == 200, ok.text
    items = client.get("/admin/match-vibes", headers=admin).json()["items"]
    mid = next(i["id"] for i in items if i["home"] == "Rooks")
    assert client.get("/admin/match-vibes", headers=riya).status_code in (401, 403)
    assert client.post(f"/admin/match-vibes/{mid}/ban", headers=admin, json={"userId": "usr_riya", "on": True}).status_code == 200
    assert client.delete(f"/admin/match-vibes/{mid}/messages/no_such", headers=admin).status_code == 404
