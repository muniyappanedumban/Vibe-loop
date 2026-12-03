"""Shopping tags on Drops (vlq #118)."""
from tests.conftest import login
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # adults' features; the seed's people have no date

def _file(owner="usr_riya"):
    from app.db import SessionLocal
    from app import models as M
    db = SessionLocal(); mid = M.nid("f").replace("_", ""); db.add(M.MediaFile(id=mid, owner_id=owner, mime="application/zip", size=10, kind="file")); db.commit(); db.close()
    return f"/media/{mid}.zip"

def cfg(client, admin, body): r = client.put("/admin/config/base", json=body, headers=admin); assert r.status_code == 200, r.text

def test_shopping_tags(client, riya, admin):
    client.put("/admin/money/settings", headers=admin, json={"money": True, "store": True})
    pr = client.post("/store/products", headers=riya, json={"title": "Preset pack", "desc": "12 presets", "price": 14900, "mediaUrl": _file(), "rightsDeclared": True})
    assert pr.status_code == 200, pr.text; pid_prod = pr.json()["id"]
    post = client.post("/posts", headers=riya, json={"kind": "thought", "text": "new presets!"}).json()
    r = client.put(f"/posts/{post['id']}/products", headers=riya, json={"productIds": [pid_prod]}); assert r.status_code == 200, r.text
    assert r.json()["products"][0]["title"] == "Preset pack"
    u1 = login(client, "u1@demo.vibeloop.app")
    assert client.get(f"/posts/{post['id']}/products", headers=u1).json()["products"][0]["id"] == pid_prod
    assert client.put(f"/posts/{post['id']}/products", headers=u1, json={"productIds": []}).status_code == 404  # not the author
    other = client.post("/store/products", headers=u1, json={"title": "Not riya's", "price": 100, "mediaUrl": _file("u1"), "rightsDeclared": True}).json()["id"]
    assert client.put(f"/posts/{post['id']}/products", headers=riya, json={"productIds": [other]}).status_code == 403
    assert client.put(f"/posts/{post['id']}/products", headers=riya, json={"productIds": ["a", "b", "c", "d", "e", "f"]}).status_code == 422
    client.put(f"/posts/{post['id']}/canvas", headers=riya, json={"photos": []})  # a later canvas save keeps the tags
    assert client.get(f"/posts/{post['id']}/products", headers=u1).json()["products"]
    cfg(client, admin, {"features": {"shoppingTags": False}})
    assert client.get(f"/posts/{post['id']}/products", headers=u1).json() == {"products": []}
    assert client.put(f"/posts/{post['id']}/products", headers=riya, json={"productIds": []}).status_code == 403
