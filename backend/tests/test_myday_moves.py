"""Workouts and yoga: OFF is 404; our first texts come in hidden; shown only after a named person's check by another staff member; an edit hides again."""
import pytest
from tests.conftest import login
from tests.test_my_day import ALL, cfg  # noqa: F401  (fixture)

ONE = {"title": "Wall push", "level": "easy", "seated": False, "care": "Stop if anything hurts.", "steps": [{"name": "Push", "how": "Bend your elbows, then push back.", "seconds": 45}]}


@pytest.mark.parametrize("kind", ["workouts", "yoga"])
def test_hidden_until_checked(client, admin, cfg, kind):
    riya = login(client, "riya@vibeloop.app"); url, adm = f"/myday/moves/{kind}", f"/admin/myday/moves/{kind}"
    assert client.get(url, headers=riya).status_code == 404
    cfg(**ALL); first = client.get(url, headers=riya)
    if first.status_code == 403: pytest.skip("demo person has no known age here")
    assert first.json() == {"items": []}
    added = client.post(f"{adm}/drafts", headers=admin).json()["added"]; again = client.post(f"{adm}/drafts", headers=admin).json()["added"]
    assert added == 6 and again == 0 and client.get(url, headers=riya).json() == {"items": []}
    rows = client.get(adm, headers=admin).json()["items"]; slug = rows[0]["slug"]
    early = client.post(f"{adm}/{slug}/publish", headers=admin, json={"on": True}); assert early.status_code == 409
    ok = client.post(f"{adm}/{slug}/check", headers=admin, json={"name": "Asha Devi", "role": "trainer"}); assert ok.status_code == 200
    on = client.post(f"{adm}/{slug}/publish", headers=admin, json={"on": True}); assert on.status_code == 200
    seen = client.get(url, headers=riya).json()["items"]; assert [x["slug"] for x in seen] == [slug] and seen[0]["checkedBy"]["name"] == "Asha Devi" and "steps" not in seen[0]
    assert len(client.get(f"{url}/{slug}", headers=riya).json()["steps"]) >= 3
    gone = client.delete(f"{adm}/{slug}", headers=admin); assert gone.status_code == 409
    put = client.put(f"{adm}/{slug}", headers=admin, json=ONE); assert put.status_code == 200 and put.json()["checkedBy"] is None
    own = client.post(f"{adm}/{slug}/check", headers=admin, json={"name": "Asha Devi", "role": "trainer"}); assert own.status_code == 409      # the person who changed it
    assert client.get(url, headers=riya).json() == {"items": []} and client.get(f"{url}/{slug}", headers=riya).status_code == 404


def test_no_health_claims_and_staff_only(client, admin, riya):
    bad = client.put("/admin/myday/moves/yoga/wall-push", headers=admin, json={**ONE, "title": "Cures back pain"}); assert bad.status_code == 400
    assert client.get("/admin/myday/moves/yoga", headers=riya).status_code in (401, 403)
    none = client.put("/admin/myday/moves/dance/wall-push", headers=admin, json=ONE); assert none.status_code == 422
