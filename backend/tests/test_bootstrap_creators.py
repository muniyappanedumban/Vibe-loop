"""The creators list sent at start leaves out people blocked in either direction, and refills with the next ones."""
import pytest
from app import main, models as M
from app.db import SessionLocal
from tests.conftest import login

ME, OTHER = "u1", "usr_riya"


def creators(client): return client.get("/bootstrap", headers=login(client, "u1@demo.vibeloop.app")).json()["social"]["creators"]

def block(a, b):
    with SessionLocal() as db: db.add(M.Edge(user_id=a, kind="block", target=b)); db.commit()

@pytest.fixture(autouse=True)
def marked(client):
    with SessionLocal() as db:
        r = db.get(M.User, OTHER); r.role, r.bio, r.city = "creator", "bio-marker-77", "city-marker-77"; db.commit()


@pytest.mark.parametrize("a,b", [(ME, OTHER), (OTHER, ME)], ids=["i-blocked", "blocked-me"])
def test_blocked_people_are_left_out(client, a, b):
    before = creators(client); assert any(c["id"] == OTHER and c["bio"] == "bio-marker-77" for c in before)
    block(a, b); after = creators(client)
    assert [c["id"] for c in after] == [c["id"] for c in before if c["id"] != OTHER] and "marker-77" not in str(after)
    with SessionLocal() as db: db.delete(db.get(M.Edge, (a, "block", b))); db.commit()
    assert [c["id"] for c in creators(client)] == [c["id"] for c in before]


def test_the_list_refills(client, monkeypatch):
    every = [c["id"] for c in creators(client)]; assert len(every) > 3
    monkeypatch.setattr(main, "PAGE_MAX", 2); first = [c["id"] for c in creators(client)]; assert first == every[:2]
    block(ME, first[0]); assert [c["id"] for c in creators(client)] == every[1:3]


def test_people_i_blocked_are_still_listed_for_unblocking(client):
    block(ME, OTHER); h = login(client, "u1@demo.vibeloop.app")
    assert OTHER in client.get("/bootstrap", headers=h).json()["social"]["blocked"]
    assert OTHER in str(client.get("/me/blocked", headers=h).json())
