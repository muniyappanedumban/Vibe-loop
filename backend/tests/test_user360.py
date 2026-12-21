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
