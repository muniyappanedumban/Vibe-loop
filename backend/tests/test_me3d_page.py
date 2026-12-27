"""My 3D person (me3d_page.py, switch me3d OFF): the page and its files come only while the switch is on, only by the names in the list, with the rules that lock the view."""
import pytest
from app import cache as CA, me3d_page as P
from app.db import SessionLocal
from app.config_resolver import BASE


@pytest.fixture
def on(monkeypatch): monkeypatch.setitem(BASE["features"], "me3d", True)


def test_off_by_default_and_nothing_served(client):
    assert BASE["features"]["me3d"] is False
    assert client.get("/me3d").status_code == 404
    assert client.get(f"/me3d/{P.MARK}/app.js").status_code == 404


def test_page_and_files(client, on):
    r = client.get("/me3d"); assert r.status_code == 200
    assert f'<base href="me3d/{P.MARK}/">' in r.text and "frame-ancestors" in r.headers["content-security-policy"] and "worker-src blob:" in r.headers["content-security-policy"]
    assert r.headers["cache-control"] == "no-store" and r.headers["x-robots-tag"] == "noindex"
    js = client.get(f"/me3d/{P.MARK}/app.js"); assert js.status_code == 200 and js.headers["content-type"].startswith("text/javascript") and "private" in js.headers["cache-control"]
    assert len(P.PEOPLE) == 36 and "meera" in P.PEOPLE
    g = client.get(f"/me3d/{P.MARK}/people/meera-light.glb"); assert g.status_code == 200 and g.content[:4] == b"glTF" and g.headers["content-type"] == "model/gltf-binary"
    assert client.get(f"/me3d/{P.MARK}/a/meera.webp").status_code == 200
    for bad in ("people/../me3d_page.py", "people/nobody-light.glb", "../config.py", "index.html"): assert client.get(f"/me3d/{P.MARK}/{bad}").status_code == 404
    assert client.get("/me3d/000000000000/app.js").status_code == 404


def test_every_person_on_the_page_has_a_body_and_a_portrait():
    import re
    js = open(P.os.path.join(P._A, "app.js"), encoding="utf-8").read(); names = re.findall(r'\["([a-z]+)","[A-Z][a-z]+",\d+\]', js[js.find("Yb=[["):][:3000])
    assert len(names) == len(P.PEOPLE) and set(names) == set(P.PEOPLE)
    for n in names: assert f"people/{n}-light.glb" in P.FILES and f"a/{n}.webp" in P.FILES


def test_admin_decides_who_is_offered_and_who_stands_first(client, on, monkeypatch):
    from app import me3d_keys as K
    assert K.PEOPLE == P.PEOPLE and len(K.SETTINGS) == 3 and all(p in K.PEOPLE for p in K.SETTINGS[0][6]["options"])
    js = client.get(f"/me3d/{P.MARK}/app.js").text; names = P.re.findall(r'\["([a-z]+)","[^"]*",\d+\]', js[js.find("Yb=[["):][:4000])
    assert names[0] == "meera" and len(names) == 36 and 'Br="meera"' in js and "private" in client.get(f"/me3d/{P.MARK}/app.js").headers["cache-control"]
    monkeypatch.setitem(BASE["defaults"]["social"], "me3dPeople", ["zoya", "arjun", "nobody"]); monkeypatch.setitem(BASE["defaults"]["social"], "me3dFirst", "arjun"); CA.cache.clear()
    js = client.get(f"/me3d/{P.MARK}/app.js").text; names = P.re.findall(r'\["([a-z]+)","[^"]*",\d+\]', js[js.find("Yb=[["):][:4000])
    assert names == ["arjun", "zoya"] and 'Br="arjun"' in js
    monkeypatch.setitem(BASE["defaults"]["social"], "me3dFirst", "meera"); CA.cache.clear()      # not offered: the first offered one stands
    with SessionLocal() as db: assert P.offered(db) == (["zoya", "arjun"], "zoya")


def test_raji_words_open_it_only_by_its_switch():
    from app.rji_chat import NAV
    assert NAV["my 3d person"] == ("Engines", "My 3D person", "me3d", {"kind": "me3d"})
