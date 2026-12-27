"""My 3D person (me3d_page.py, switch me3d OFF): the page and its files come only while the switch is on, only by the names in the list, with the rules that lock the view."""
import pytest
from app import me3d_page as P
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
    js = client.get(f"/me3d/{P.MARK}/app.js"); assert js.status_code == 200 and js.headers["content-type"].startswith("text/javascript") and "immutable" in js.headers["cache-control"]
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
