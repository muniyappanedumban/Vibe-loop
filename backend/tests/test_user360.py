"""S20 user 360: one page per person, each part only for staff with that right."""
from tests.test_rights_everywhere import staff


def test_360_masks_parts_by_right(client, admin, riya):
    uid = client.get("/me", headers=riya).json()["id"]
    full = client.get(f"/admin/users/{uid}/360", headers=admin).json()
    assert {"money", "shop", "delivery", "safety"} <= set(full) and "hidden" not in full["money"]
    mod = client.get(f"/admin/users/{uid}/360", headers=staff(client, admin, "moderator"))
    if mod.status_code == 200: assert mod.json()["money"] == {"hidden": True}
    else: assert mod.status_code == 403
    assert client.get("/admin/users/nobody/360", headers=admin).status_code == 404
    assert client.get(f"/admin/users/{uid}/360", headers=riya).status_code == 403


def test_reported_people_are_found_and_counted_with_what_they_posted(client, admin):
    from app import models as M
    from app.db import SessionLocal
    with SessionLocal() as db:
        db.add(M.Post(id="r360_post", author_id="u4", kind="text", text="x")); db.flush()
        db.add_all([M.Report(reporter_id="u2", target="r360_post", reason="spam"), M.Report(reporter_id="usr_riya", target="user:u4", reason="spam", status="removed")]); db.commit()
    who = lambda h, q="status=reported": {u["id"] for u in client.get(f"/admin/users?{q}", headers=h).json()}      # noqa: E731
    assert "u4" in who(admin) and "u2" not in who(admin)
    s = client.get("/admin/users/u4/360", headers=admin).json()["safety"]; assert s["reportsAbout"] >= 2 and s["reportsOpen"] >= 1
    mod = staff(client, admin, "moderator"); me = client.get("/me", headers=mod).json()["id"]
    with SessionLocal() as db: db.add(M.Report(reporter_id="u2", target=f"user:{me}", reason="spam")); db.commit()
    assert me in who(admin) and me not in who(mod)
    mine = client.get(f"/admin/users/{me}/360", headers=mod); assert mine.status_code == 403 or "reportsAbout" not in mine.json()["safety"]
