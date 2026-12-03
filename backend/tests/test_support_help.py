"""HGV2-06: help targeted by platform / mode / language / zone / app version, schedule, fallback, preview; support contacts
only when configured and verified; ticket attachments must be the reporter's own uploads."""
from app import models as M
from tests.test_hardening import PNG

def page(client, admin, slug, published=True, module="both", kind="guide"):
    r = client.post("/admin/pages", headers=admin, json={"slug": slug, "module": module, "kind": kind, "title": slug, "body": "x", "published": published})
    assert r.status_code == 200, r.text

def slugs(r): return [x["slug"] for x in r.json()["items"]]


def test_targeting_and_fallback(client, admin, riya):
    page(client, admin, "how-to-post"); page(client, admin, "how-to-post-tn-ta")
    assert client.put("/admin/help/how-to-post-tn-ta/rules", headers=riya, json={}).status_code == 403
    r = client.put("/admin/help/how-to-post-tn-ta/rules", headers=admin, json={"states": ["tn"], "langs": ["TA"], "platforms": ["android"], "fallback": "how-to-post"})
    assert r.json()["rules"]["states"] == ["TN"] and r.json()["rules"]["langs"] == ["ta"]
    national = slugs(client.get("/support/help"))
    assert "how-to-post" in national and "how-to-post-tn-ta" not in national
    tn = slugs(client.get("/support/help?state=tn&lang=ta&platform=android"))
    assert "how-to-post-tn-ta" in tn and "how-to-post" not in tn  # the local page replaces the national one
    assert "how-to-post" in slugs(client.get("/support/help?state=KA&lang=ta&platform=android"))
    one = client.get("/support/help/how-to-post-tn-ta?state=KA").json()
    assert one["slug"] == "how-to-post" and one["fallbackFrom"] == "how-to-post-tn-ta"
    assert client.get("/support/help/how-to-post-tn-ta?state=TN&lang=ta&platform=android").json()["slug"] == "how-to-post-tn-ta"
    # fallback must be national and not itself
    assert client.put("/admin/help/how-to-post/rules", headers=admin, json={"fallback": "how-to-post"}).status_code == 400
    assert client.put("/admin/help/how-to-post/rules", headers=admin, json={"fallback": "how-to-post-tn-ta"}).status_code == 400


def test_app_version_schedule_and_preview(client, admin):
    page(client, admin, "new-editor"); page(client, admin, "draft-guide", published=False)
    client.put("/admin/help/new-editor/rules", headers=admin, json={"minAppVersion": "2.4", "maxAppVersion": "2.9.9"})
    assert "new-editor" not in slugs(client.get("/support/help?appVersion=2.3.1"))
    assert "new-editor" in slugs(client.get("/support/help?appVersion=2.5.0"))
    assert "new-editor" not in slugs(client.get("/support/help?appVersion=3.0"))
    assert "new-editor" not in slugs(client.get("/support/help"))  # unknown version doesn't match a targeted page
    client.put("/admin/help/new-editor/rules", headers=admin, json={"startAt": M.now_ms() + 3_600_000})
    assert "new-editor" not in slugs(client.get("/support/help"))
    client.put("/admin/help/new-editor/rules", headers=admin, json={})  # cleared = national
    assert "new-editor" in slugs(client.get("/support/help"))
    pv = client.get("/admin/help/preview", headers=admin).json()["items"]
    assert any(x["slug"] == "draft-guide" and x["draft"] for x in pv) and "draft-guide" not in slugs(client.get("/support/help"))


def test_module_separation(client, admin):
    page(client, admin, "hush-calls", module="hush")
    assert "hush-calls" in slugs(client.get("/support/help?module=hush")) and "hush-calls" not in slugs(client.get("/support/help?module=glow"))
    assert client.get("/support/help/hush-calls?module=glow").status_code == 404


def test_contacts_only_verified(client, admin, riya):
    c = client.get("/support/contacts").json()
    assert c["channels"] == {} and "never ask" in c["notice"]
    assert client.put("/admin/support/contacts", headers=admin, json={"hush": {"email": "not-an-email"}}).status_code == 422
    client.put("/admin/support/contacts", headers=admin, json={"hush": {"email": "hush@example.org", "verified": True},
                                                              "glow": {"email": "glow@example.org", "verified": False}})
    assert client.get("/support/contacts?module=hush").json()["channels"] == {"hush": {"email": "hush@example.org"}}
    assert client.get("/support/contacts?module=glow").json()["channels"] == {}
    assert client.put("/admin/support/contacts", headers=riya, json={}).status_code == 403


def test_ticket_attachments_must_be_own(client, riya, admin):
    mine = client.post("/media", headers=riya, files={"file": ("a.png", PNG, "image/png")}).json()["url"]
    other = client.post("/media", headers=admin, files={"file": ("b.png", PNG + b"1", "image/png")}).json()["url"]
    body = {"category": "complaint", "targetType": "none", "details": "help"}
    assert client.post("/speakup", headers=riya, json={**body, "evidence": [other]}).status_code == 400
    assert client.post("/speakup", headers=riya, json={**body, "evidence": ["/media/nope.png"]}).status_code == 400
    assert client.post("/speakup", headers=riya, json={**body, "evidence": [mine, "https://example.org/x"]}).status_code == 200
