"""AD7: staff change the list of moods; the app gets it with its settings."""
from app.moods import FIRST


def test_the_list_changes_for_the_app(client, admin, riya):
    assert client.get("/app-config").json()["moods"] == FIRST      # nothing changes until staff change it
    put = lambda items, was=FIRST, h=admin: client.put("/admin/moods", headers=h, json={"items": items, "was": was, "reason": "festival"})  # noqa: E731
    assert put(["Happy", "Calm"], h=riya).status_code == 403
    for bad in (["Happy", "happy"], ["Happy", "x"], ["Happy", "<b>hi</b>"], ["Happy"]): assert put(bad).status_code == 422, bad
    assert put(["Happy", "Calm"], was=["Happy"]).status_code == 409
    assert put(["Happy", "  Calm ", "खुश"]).status_code == 200
    assert client.get("/app-config").json()["moods"] == ["Happy", "Calm", "खुश"]
    assert put(FIRST).status_code == 409 and put(FIRST, was=["Happy", "Calm", "खुश"]).status_code == 200
