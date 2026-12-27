"""The filter list of 26 Dec (trueFilters, artFilters): what the app may use, what the admin changes, old keys, the saved photo and the magic filters."""
import json
import pytest
from PIL import Image
from app import filter_catalog as FC, layer_export as LE, look_pixels as LP, magic_filters as MF, media_presets as MP, realtime
from app.config_resolver import BASE
from app.feature_registry import META
from app.v2common import LENS_KEYS


@pytest.fixture()
def on(monkeypatch):
    keys = {"filterCatalog", "lookRecipes", "trueFilters", "artFilters", "magicFilters"}; old = realtime.feature
    monkeypatch.setattr(realtime, "feature", lambda db, u, k, *a, **kw: True if k in keys else (False if k in ("filterCatalog", "lookRecipes", "trueFilters", "artFilters", "magicFilters") else old(db, u, k, *a, **kw)))
    return keys


def test_switches_ship_off_and_need_the_list():
    assert BASE["features"]["trueFilters"] is False and BASE["features"]["artFilters"] is False
    assert META["trueFilters"][3] == ["filterCatalog", "lookRecipes"] and META["artFilters"][3] == ["trueFilters"]


def test_the_list_is_whole():
    it = FC.new_items(); ids = [x["id"] for x in it]; assert len(ids) == len(set(ids)) and sum(x["source"] == "art" for x in it) == 44 and sum(x["source"] == "look" for x in it) == 66
    assert not set(ids) & {x["id"] for x in FC.items()} and {x["cat"] for x in it} == set(FC.new_cats())
    names = [x["name"].lower() for x in it]; assert len(names) == len(set(names))      # nothing twice
    old = FC.looks_file()["old"]; retired = {x["id"] for x in FC.items() if x["source"] != "magic"} - {"none"}
    assert retired <= set(old), "a retired filter without a new look"
    assert all(v.split("+")[0] == "none" or FC.is_look(v.split("+")[0]) for v in old.values()) and (LENS_KEYS - {"none"}) <= set(old)
    assert not FC.is_look("armango") and not FC.is_look("none") and FC.known("lkmonsoon") and not FC.known("lknothere")


def test_the_frames_are_in_no_list_but_old_posts_keep_them(client, riya, admin, on):
    n = client.get("/filters?kind=photo&set=new", headers=riya).json(); ids = {x["id"] for x in n["items"]}; frames = {r[0] for r in FC.looks_file()["rows"] if r[2] == "Frames"}
    assert len(frames) == 11 and not frames & ids and "Frames" not in n["categories"] and not frames & {x["id"] for x in client.get("/admin/filters", headers=admin).json()["looks"]}
    assert {"lkclean", "lktealamber"} <= ids and "arpond" not in ids and n["categories"][-1] != "Bent worlds"      # the joke group starts off; the admin can open it
    assert FC.is_look("lkgarland") and client.post("/posts", headers=riya, json={"kind": "photo", "text": "a draft from before", "lens": "lkgarland"}).status_code in (200, 201)


def test_an_older_app_keeps_the_old_list(client, riya, on):
    r = client.get("/filters?kind=photo", headers=riya).json(); assert any(x["id"] == "fc_p1" for x in r["items"]) and not any(x["id"].startswith("lk") for x in r["items"])
    n = client.get("/filters?kind=photo&set=new", headers=riya).json(); ids = {x["id"] for x in n["items"]}
    assert {"lkmonsoon", "armango"} <= ids and not any(i.startswith(("fc_", "magic:")) or i in LENS_KEYS for i in ids) and n["categories"][0] == "Modern"
    v = {x["id"] for x in client.get("/filters?kind=video&set=new", headers=riya).json()["items"]}; assert "lkmonsoon" in v and not any(i.startswith("ar") for i in v) and "lksoftfocus" not in v
    on.discard("artFilters"); assert not any(x["id"].startswith("ar") for x in client.get("/filters?kind=photo&set=new", headers=riya).json()["items"])
    on.discard("trueFilters"); assert client.get("/filters?kind=photo&set=new", headers=riya).status_code == 404
    assert client.get("/filters?kind=photo&set=x", headers=riya).status_code == 422


def test_admin_changes_one_group_and_start_values(client, riya, admin, on):
    get = lambda: {x["id"]: x for x in client.get("/filters?kind=photo&set=new", headers=riya).json()["items"]}
    put = lambda b: client.put("/admin/filters", headers=admin, json=b)
    try:
        assert client.put("/admin/filters", headers=riya, json={"items": {"lkmonsoon": {"on": False}}}).status_code == 403
        r = put({"items": {"lkmonsoon": {"on": False}, "armango": {"amt": 0.6, "v": 80}, "lkchai": {"amt": 0.5, "order": 0, "premium": True}}, "lookCats": {"Bent worlds": True, "Drawn by hand": False}}); assert r.status_code == 200
        now = get(); assert "lkmonsoon" not in now and now["armango"]["amt"] == 0.6 and now["armango"]["v"] == 80 and now["lkchai"]["locked"] is True and "arpond" in now and "aroil" not in now and "own" not in now["armango"]
        looks = {x["id"]: x for x in r.json()["looks"]}; assert looks["aroil"]["catOn"] is False and looks["armango"]["own"]["label"] and looks["lkmonsoon"]["on"] is False
        assert any(x["id"] == "fc_p1" and x["on"] for x in r.json()["items"]) and all(c["on"] for c in r.json()["cats"])      # the old list is untouched
        put({"items": {"armango": {"v": 999}}}); assert get()["armango"]["v"] == 100      # never past the control's own end
        for bad in ({"items": {"arnothere": {"on": False}}}, {"lookCats": {"Natural": False}}): assert put(bad).status_code == 400
        for bad in ({"items": {"armango": {"amt": 0.1}}}, {"items": {"armango": {"v": 5000}}}): assert put(bad).status_code == 422
    finally:
        put({"items": {"lkmonsoon": {"on": True}, "armango": {"amt": 1, "v": 25}, "lkchai": {"amt": 1, "order": 12, "premium": False}}, "lookCats": {"Bent worlds": False, "Drawn by hand": True}})


def test_a_post_with_a_new_look(client, riya, admin, on):
    body = {"kind": "photo", "text": "new look", "lens": "lkmonsoon"}
    assert client.post("/posts", headers=riya, json=body).status_code in (200, 201)
    assert client.post("/posts", headers=riya, json={**body, "text": "a filter id is not a look", "lens": "armango"}).status_code == 400
    client.put("/admin/filters", headers=admin, json={"items": {"lkmonsoon": {"on": False}}})
    try: assert client.post("/posts", headers=riya, json={**body, "text": "off"}).status_code == 400
    finally: client.put("/admin/filters", headers=admin, json={"items": {"lkmonsoon": {"on": True}}})
    assert client.post("/posts", headers=riya, json={**body, "text": "an older app", "lens": "warm"}).status_code in (200, 201)
    on.discard("trueFilters"); assert client.post("/posts", headers=riya, json={**body, "text": "switched off"}).status_code == 400


def test_nobody_sees_a_filter_twice(client, riya, on):
    ids = lambda: {x["id"] for x in client.get("/media/magic/filters", headers=riya).json()}
    assert MF.AS_LOOK | MF.AS_ART <= set(MF.FILTERS); assert ids() == set(MF.FILTERS) - MF.AS_LOOK - MF.AS_ART - MF.PLAY
    on.discard("artFilters"); assert ids() == set(MF.FILTERS) - MF.AS_LOOK - MF.PLAY
    on.discard("trueFilters"); assert ids() == set(MF.FILTERS)


def test_presets_may_name_a_new_look():
    assert MP.validate([{"id": "mine", "lens": "lkchai", "name": "Mine"}])
    with pytest.raises(Exception): MP.validate([{"id": "mine", "lens": "lknothere", "name": "Mine"}])


def test_the_saved_photo_has_the_real_colours():
    skin = Image.new("RGBA", (60, 80), (190, 140, 110, 255))
    out, left = LE.apply_edit(skin, {"filter": "lknoir"}); r, g, b, a = out.getpixel((30, 40)); assert max(r, g, b) - min(r, g, b) < 40 and a == 255
    whole = LP.apply(skin, "lkchai")[0].getpixel((30, 40)); half = LP.apply(skin, "lkchai@0.5")[0].getpixel((30, 40))
    assert sum(abs(x - y) for x, y in zip(half, (190, 140, 110))) < sum(abs(x - y) for x, y in zip(whole, (190, 140, 110)))
    assert LP.apply(skin, "warm") is None and LP.apply(skin, "warm", old=True)      # an old key: only while the new list is on for that person
    assert LE.apply_edit(skin, {"filter": "polaroid"}, True)[1] == ["filter"]      # its frame is the app's; said, not guessed
    ident = LP.matrix(FC.looks_file()["rows"][0]); assert all(abs(ident[i][j] - (1 if i == j else 0)) < 0.002 for i in range(3) for j in range(4))
    for x in FC.looks_file()["rows"][1:]: assert LP.apply(skin, x[0])[0].size == (60, 80)


def test_every_look_has_a_swatch_line():
    from app.filter_catalog import look_css, new_items
    looks = [x for x in new_items() if x["source"] == "look"]
    assert looks and all(x["css"] and "wash" in x for x in looks)
    assert look_css(["x", "X", "Studio", 1, 1, 1, 0, 0, 0, "", 0, 0, "", ""]) == "none"
    assert look_css(["x", "X", "Studio", 1.04, 1.05, 1.0, 0, 0, 0, "", 0, 0, "", ""]) == "brightness(1.04) contrast(1.05)"
    assert look_css(["x", "X", "Mono", 1, 1.2, 0, 10, 0.3, 1, "#fff@1@multiply", 0, 0, "", ""]) == "contrast(1.2) saturate(0) hue-rotate(10deg) sepia(0.3) grayscale(1)"
    assert [x["wash"] for x in looks if x["id"] == "lksoftskin"] == ["#fff1e8@1@multiply"]
