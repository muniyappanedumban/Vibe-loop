"""What is somebody else's (reading check, 4 Dec): a private account's add-on posts, a blocked person's services and enquiry form, a seller's split."""
import pytest
from sqlalchemy import delete
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_addons_b12 import media, u

pytestmark = pytest.mark.usefixtures("dated")   # adults' features; the seed's people have no date
IMG = "/media/nymine1.png"


def private(on: bool):
    with SessionLocal() as db:
        r = db.get(M.User, "usr_riya"); r.profile = {**(r.profile or {}), "social_private": on}; db.commit()

def edge(a, kind, b, on: bool):
    with SessionLocal() as db:
        db.execute(delete(M.Edge).where(M.Edge.user_id == a, M.Edge.kind == kind, M.Edge.target == b))
        if on: db.add(M.Edge(user_id=a, kind=kind, target=b))
        db.commit()


@pytest.fixture()
def mine(client, riya):
    """One of each, made by Riya while public; u3 doesn't follow, u2 does."""
    edge("u3", "follow", "usr_riya", False); edge("u2", "follow", "usr_riya", True); private(False)
    with SessionLocal() as db: there = db.get(M.MediaFile, "nymine1")
    if not there: media("usr_riya", "nymine1")
    post = lambda p, b: client.post(p, headers=riya, json=b)   # noqa: E731
    fit = post("/addons/b12/fits", {"mediaUrl": IMG, "caption": "nymine", "items": ["Scarf"]}); assert fit.status_code == 200, fit.text
    pet = post("/addons/b12/pets", {"name": "Nymine", "species": "dog", "mediaUrl": IMG}); assert pet.status_code == 200, pet.text
    rec = post("/addons/b4/recipes", {"title": "Nymine dosa", "ingredients": ["Rice"], "steps": ["Cook"], "minutes": 20, "servings": 2}); assert rec.status_code == 200, rec.text
    yield {"fits": fit.json()["id"], "pets": pet.json()["id"], "recipes": rec.json()["id"]}
    private(False); edge("u2", "follow", "usr_riya", False)
    for p in (f"/addons/b12/fits/{fit.json()['id']}", f"/addons/b12/pets/{pet.json()['id']}", f"/addons/b4/recipes/{rec.json()['id']}"): client.delete(p, headers=riya)


def sees(client, h, ids) -> list:
    out = []
    for k, i in ids.items():
        base = f"/addons/{'b4' if k == 'recipes' else 'b12'}/{k}"
        out += [client.get(f"{base}/{i}", headers=h).status_code == 200, i in client.get(base, headers=h).text]
    return out


def test_a_private_accounts_addon_posts_are_for_its_followers(client, riya, mine):
    stranger, follower = u(client, "u3"), u(client, "u2")
    assert all(sees(client, stranger, mine)), "public: everybody"
    private(True)
    assert not any(sees(client, stranger, mine)) and all(sees(client, follower, mine)) and all(sees(client, riya, mine))
    assert client.post(f"/addons/b4/recipes/{mine['recipes']}/save", headers=stranger).status_code == 404


def test_a_blocked_person_gets_no_services_and_no_enquiry_form(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "brandEnquiries", True)
    u3 = u(client, "u3")
    with SessionLocal() as db: db.merge(M.KV(ns="pro_verify", key="usr_riya", value={"status": "verified"})); h = db.get(M.User, "usr_riya").handle; db.commit()
    paths = (f"/users/{h}/services", "/users/usr_riya/enquiry-form")
    before = [client.get(p, headers=u3).status_code for p in paths]; assert before == [200, 200]
    edge("usr_riya", "block", "u3", True)
    try: assert client.get(paths[0], headers=u3).status_code == 404 and client.get(paths[1], headers=u3).status_code == 404
    finally: edge("usr_riya", "block", "u3", False)
    assert client.get(paths[0], headers=riya).status_code == 200


def test_a_split_is_between_its_people(client, riya):
    with SessionLocal() as db:
        p = M.Product(creator_id="usr_riya", title="Split test", price=10000); db.add(p); db.flush(); pid = p.id
        db.add(M.KV(ns="creator", key=f"split:usr_riya:{pid}", value=[{"userId": "u4", "bps": 2500, "accepted": False}])); db.commit()
    url = f"/store/products/{pid}/split"
    try: assert [client.get(url, headers=h).status_code for h in (riya, u(client, "u4"), u(client, "u3"))] == [200, 200, 404]
    finally:
        with SessionLocal() as db: db.query(M.KV).filter(M.KV.key == f"split:usr_riya:{pid}").delete(); db.delete(db.get(M.Product, pid)); db.commit()
