"""Ready-made films: only what staff approved is shown; the result is an ordinary project the editor opens and the server can make."""
import pytest
from app import studio_project as P, studio_templates as T
from app.config_resolver import BASE
from tests.test_studio_project import engine, make, real, save, tara, video, put  # noqa: F401

V = lambda i, dur=10, kind="video": {"url": f"/media/f{i}.{'mp4' if kind == 'video' else 'jpg'}", "name": f"f{i}", "kind": kind, "dur": dur if kind == "video" else 0}      # noqa: E731

@pytest.mark.parametrize("t", T.ALL, ids=lambda t: t["id"])
def test_each_template_is_a_project_the_editor_accepts(t):
    words = {a["key"]: "Some words" for a in t["asks"]}; assert {x["key"] for x in t["texts"]} <= set(words)
    for n in {t["least"], t["most"]}:
        body = T.fill(t, [V(i, 0.5 if i == 1 else 30, "image" if i == 2 else "video") for i in range(n)], words); p = P.read(body); total = P.seconds(p)
        assert len(p.clips) == n and p.clips[-1].join == "none" and len(P.items(p, "overlay")) == len(t["texts"]) and all(0 <= i.at < i.until <= total + 0.001 for i in P.items(p, "overlay"))
    assert P.items(P.read(T.fill(t, [V(0)] * t["least"], {})), "overlay") == []      # no words: nothing invented

def test_off_then_only_what_staff_approved(client, riya, admin, tara, monkeypatch):
    from app.cache import cache
    assert BASE["features"]["studioTemplates"] is False and client.get("/studio/templates", headers=riya).status_code == 404
    monkeypatch.setitem(BASE["features"], "studioTemplates", True); cache.clear(); get = lambda: client.get("/studio/templates", headers=riya).json()["items"]      # noqa: E731
    assert get() == [] and client.put("/admin/studio/templates", headers=riya, json={"ids": ["pet"], "on": True}).status_code == 403
    assert client.put("/admin/studio/templates", headers=admin, json={"ids": ["nope"], "on": True}).status_code == 422
    assert client.put("/admin/studio/templates", headers=admin, json={"ids": ["pet", "before"], "on": True}).json()["on"] == 2 and {x["id"] for x in get()} == {"pet", "before"}
    mine = [{"url": put("video", "mp4", "video/mp4", None, 4), "kind": "video", "dur": 4} for _ in range(2)]; go = lambda tid, files, h=riya: client.post(f"/studio/templates/{tid}/film", headers=h, json={"files": files, "words": {"one": "Before"}})      # noqa: E731
    assert go("before", mine[:1]).status_code == 400 and go("trip", mine).status_code == 404 and go("before", mine, tara).status_code == 404      # too few; not approved; not their files
    r = go("before", mine); assert r.status_code == 200, r.text; assert save(client, riya, r.json(), did="tpl_one1")["version"] == 1
    client.put("/admin/studio/templates", headers=admin, json={"ids": ["before"], "on": False}); assert go("before", mine).status_code == 404

@real
def test_a_template_film_is_really_made(client, riya, admin, monkeypatch):
    from app.cache import cache
    from app.studio_jobs import run_once
    from app.db import SessionLocal
    monkeypatch.setitem(BASE["features"], "studioTemplates", True); cache.clear(); client.put("/admin/studio/templates", headers=admin, json={"ids": ["before"], "on": True})
    body = client.post("/studio/templates/before/film", headers=riya, json={"files": [{"url": video(4), "kind": "video", "dur": 4}, {"url": video(4), "kind": "video", "dur": 4}], "words": {"one": "Before", "two": "After"}}).json()
    r = make(client, riya, save(client, riya, body, did="tpl_two2")); assert r.status_code == 200, r.text
    with SessionLocal() as db: run_once(db)
    j = client.get(f"/studio/jobs/{r.json()['id']}", headers=riya).json(); assert j["status"] == "done" and j["out"], j
