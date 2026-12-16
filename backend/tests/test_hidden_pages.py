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


def test_the_fixed_pages_exist_and_the_button_switch_is_off():
    app = (pathlib.Path(__file__).parents[2] / "admin/src/App.tsx").read_text(); i = app.index("const PAGES = ["); pages = set(re.findall(r"^  \['([a-z0-9]+)',", app[i:app.index("];", i)], re.M))
    assert ALWAYS <= pages, ALWAYS - pages
    assert BASE["features"]["hideOffButtons"] is False and "hideOffButtons" in META
