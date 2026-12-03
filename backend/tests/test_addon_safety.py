"""R152 section 10: the risky add-ons can be reported, promise no anonymity they can't keep, and don't list people who never asked for it."""
from app import models as M
from app.db import SessionLocal
from tests.conftest import login

def born(*ids, year=1995):
    with SessionLocal() as db:
        for i in ids: u = db.get(M.User, i); u.profile = {**(u.profile or {}), "birthDate": f"{year}-01-01"}
        db.commit()

def group(client, riya, *members):
    with SessionLocal() as db: db.add(M.Conv(id="cv_safe", title="Safe", group=True, members=["usr_riya", *members])); db.commit()
    return "cv_safe"

def report(client, h, kind, i, cat="harassment"): return client.post("/speakup", headers=h, json={"category": cat, "targetType": kind, "targetId": i, "details": "please look"})

def test_a_confession_can_be_reported_and_only_then_staff_see_who_wrote_it(client, riya, admin):
    u1 = login(client, "u1@demo.vibeloop.app"); cid = group(client, riya, "u1")
    b = client.post(f"/addons/b9/convs/{cid}/confession-boxes", headers=riya, json={"title": "Box"}).json()
    n = client.post(f"/addons/b9/confession-boxes/{b['id']}/notes", headers=u1, json={"text": "something mean"}).json()
    assert client.get("/admin/addons/b9/confessions", headers=admin).json() == []
    assert report(client, login(client, "u2@demo.vibeloop.app"), "confession", n["id"]).status_code == 404      # not in this group
    t = report(client, riya, "confession", n["id"]); assert t.status_code == 200 and "u1" not in t.text
    assert client.get("/admin/addons/b9/confessions", headers=admin).json()[0]["sender"]["id"] == "u1"
    assert client.get(f"/admin/speakup/{t.json()['id']}", headers=admin).json()["target"]["userId"] == "u1"
    assert client.patch(f"/admin/speakup/{t.json()['id']}", headers=admin, json={"action": "remove_content"}).status_code == 200
    assert client.get(f"/addons/b9/confession-boxes/{b['id']}", headers=riya).json()["notes"] == []

def test_a_shared_payee_card_that_changes_is_announced_and_can_be_reported(client, riya, monkeypatch):
    from app.addons import routes_addons_b15 as B
    told = []; monkeypatch.setattr(B, "push_always", lambda uid, title, body, *a: told.append((uid, title)))
    u1 = login(client, "u1@demo.vibeloop.app"); cid = group(client, riya, "u1")
    c = client.post("/addons/b15/cards", headers=riya, json={"name": "Rent", "upi": "riya@bank"}).json()
    assert report(client, u1, "paycard", c["id"], "scam").status_code == 404      # not shared with them
    client.post(f"/addons/b15/convs/{cid}/cards", headers=riya, json={"cardId": c["id"]})
    client.patch(f"/addons/b15/cards/{c['id']}", headers=riya, json={"note": "May"}); assert told == []
    client.patch(f"/addons/b15/cards/{c['id']}", headers=riya, json={"upi": "other@bank"}); assert [x for x, _ in told] == ["u1"]
    assert report(client, u1, "paycard", c["id"], "scam").status_code == 200

def test_neighbours_are_adults_who_set_the_area_themselves(client, riya):
    from app import ratelimit
    from app.addons.routes_addons_b3 import PulseNote
    born("usr_riya", "u1"); born("u2", year=M.now_ms() // 31_557_600_000 + 1970 - 15); u1, u2 = (login(client, f"{x}@demo.vibeloop.app") for x in ("u1", "u2"))
    put = lambda h, a: client.put("/addons/b10/nod/area", headers=h, json={"area": a})  # noqa: E731
    assert put(u2, "Hebbal").status_code == 403
    with SessionLocal() as db: db.add(PulseNote(user_id="u1", area="Hebbal", area_key="hebbal", text="rain", expires_at=M.now_ms() + 9_999_999)); db.commit()
    assert put(riya, "Hebbal").json()["neighbours"] == []
    assert [n["user"]["id"] for n in put(u1, "hebbal").json()["neighbours"]] == ["usr_riya"]
    assert put(riya, "Hebbal").status_code == 200 and put(riya, "Yelahanka").status_code == 200 and put(riya, "Whitefield").status_code == 200 and put(riya, "Hebbal").status_code == 429
    ratelimit.limiter.reset()

def test_nothing_is_deleted_until_admin_sets_a_number_of_days(client, riya, admin):
    from app.addons.addon_safety import sweep
    cid = group(client, riya, "u1"); client.put(f"/addons/b16/convs/{cid}/weather", headers=riya, json={"sky": "sunny"})
    from app.addons.routes_addons_b16 import B16Weather
    with SessionLocal() as db:
        db.query(B16Weather).update({"at": 1}); db.commit(); assert sweep(db) == 0
        assert client.put("/admin/config/base", headers=admin, json={"addons": {"keepMoodDays": 30}}).status_code == 200
        assert sweep(db) == 1

def test_staff_in_the_group_never_learn_who_wrote_a_confession(client, riya, admin):
    me = client.get("/me", headers=admin).json()["id"]; u1 = login(client, "u1@demo.vibeloop.app"); cid = group(client, riya, "u1", me)
    b = client.post(f"/addons/b9/convs/{cid}/confession-boxes", headers=riya, json={"title": "Box"}).json()
    n = client.post(f"/addons/b9/confession-boxes/{b['id']}/notes", headers=u1, json={"text": "about the boss"}).json()
    t = report(client, riya, "confession", n["id"]).json()["id"]
    for _ in range(2):      # also after leaving the group
        assert client.get("/admin/addons/b9/confessions", headers=admin).json() == []
        assert client.get("/admin/addons/b9/confessions", headers=admin).json() == [] or _ == 1
        x = client.get(f"/admin/speakup/{t}", headers=admin); assert x.json()["target"]["userId"] is None and '"u1"' not in x.text and "about the boss" not in x.text
        assert client.patch(f"/admin/speakup/{t}", headers=admin, json={"action": "warn"}).status_code == 403
        assert client.patch(f"/admin/speakup/{t}", headers=admin, json={"status": "closed"}).status_code == 403
        assert client.post(f"/admin/support/tickets/{t}/set", headers=admin, json={"status": "closed"}).status_code == 403
        assert client.delete(f"/admin/addons/b9/confessions/{n['id']}", headers=admin).status_code == 403
        with SessionLocal() as db: c = db.get(M.Conv, cid); c.members = ["usr_riya", "u1"]; db.commit()

def test_a_reported_note_stays_readable_for_staff_after_its_writer_deletes_it(client, riya, admin):
    u1 = login(client, "u1@demo.vibeloop.app"); cid = group(client, riya, "u1"); long = "x" * 480 + " the end"
    b = client.post(f"/addons/b9/convs/{cid}/confession-boxes", headers=riya, json={"title": "Box"}).json()
    n = client.post(f"/addons/b9/confession-boxes/{b['id']}/notes", headers=u1, json={"text": long}).json()
    t = report(client, riya, "confession", n["id"]).json()["id"]
    assert client.delete(f"/addons/b9/confessions/{n['id']}", headers=u1).status_code == 200
    x = client.get(f"/admin/speakup/{t}", headers=admin).json(); assert x["target"]["gone"] and x["target"]["userId"] == "u1" and x["target"]["label"].endswith("the end")
    assert all("saw" not in h for h in x["history"]) and "u1" not in client.get("/speakup/mine", headers=riya).text
    assert client.patch(f"/admin/speakup/{t}", headers=admin, json={"action": "warn"}).status_code == 200
