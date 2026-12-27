"""Owner 16 Dec: staff choose which pages the admin panel lists; the safety, money, privacy and switch pages always stay."""
import pathlib, re
from app.feature_registry import META
from app.config_resolver import BASE
from app.main_switches import ALWAYS

WHY = {"reason": "simpler admin panel"}


def test_hide_show_and_refusals(client, admin, riya):
    U = "/admin/hidden-pages"; assert client.get(U, headers=riya).status_code in (401, 403) and client.put(U, headers=riya, json={"hidden": [], "was": [], **WHY}).status_code in (401, 403)
    was = client.get(U, headers=admin).json()["hidden"]
    put = lambda hidden, was: client.put(U, headers=admin, json={"hidden": hidden, "was": was, **WHY})
    r = put(["festivals", "gifs"], was); assert r.status_code == 200 and r.json()["hidden"] == ["festivals", "gifs"], r.text
    assert client.get(U, headers=admin).json()["hidden"] == ["festivals", "gifs"]
    stale = put([], []); assert stale.status_code == 409
    for bad in (["privacy"], ["switchdesk"], ["<b>"]):
        no = put(bad, ["festivals", "gifs"]); assert no.status_code == 422, bad
    back = put([], ["festivals", "gifs"]); assert back.status_code == 200 and back.json()["hidden"] == []


def test_the_fixed_pages_exist_and_the_button_switch_is_on():
    app = (pathlib.Path(__file__).parents[2] / "admin/src/App.tsx").read_text(); i = app.index("const PAGES = ["); pages = set(re.findall(r"^  \['([a-z0-9]+)',", app[i:app.index("];", i)], re.M))
    assert ALWAYS <= pages, ALWAYS - pages
    assert BASE["features"]["hideOffButtons"] is True and "hideOffButtons" in META


def test_another_name_and_place_in_the_menu(client, admin, riya):
    empty = {"names": {}, "after": {}}; put = lambda h=admin, was=empty, **k: client.put("/admin/menu", headers=h, json={**empty, **k, "was": was, "reason": "simpler menu"})      # noqa: E731
    assert put(riya, names={"ideas": "Wishes"}).status_code == 403
    for bad in ({"names": {"audit": "Nothing here"}}, {"after": {"flags": "ideas"}}, {"names": {"ideas": "x"}}, {"names": {"ideas": "Wishes", "push": "wishes"}}, {"after": {"ideas": "ideas"}}, {"after": {"ideas": "push", "push": "leads"}}, {"names": {"No Page": "Wishes"}}):
        assert put(**bad).status_code == 422, bad
    new = {"names": {"ideas": "Wishes"}, "after": {"ideas": "push"}}; r = put(**new); assert r.status_code == 200 and r.json() == new
    got = client.get("/admin/hidden-pages", headers=admin).json(); assert got["names"] == new["names"] and got["after"] == new["after"]
    assert put().status_code == 409 and put(was=new).status_code == 200      # somebody else's change is never lost; then as built again
