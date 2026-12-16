"""Our own apps: everything off at the start, each line by place, the app of the person's role; lines that need its server wait. Other brands: the Promotion Centre's partners, seen and tapped only."""
import pytest
from sqlalchemy import delete
from app import models as M, shop_own_apps as O
from app.brands import Brand
from app.db import SessionLocal
from tests.test_v6 import u  # noqa: F401
R = "checked for the test"; A = next(iter(O.START)); X = O.START[A]; APPS, BR = "/admin/shop/desks/own-apps", "/admin/shop/desks/other-brands"

@pytest.fixture(autouse=True)
def clean(client):
    def wipe():
        with SessionLocal() as db: db.execute(delete(M.KV).where(M.KV.ns == O.NS, M.KV.key == O.KEY)); db.execute(delete(Brand).where(Brand.name.like("Sample Brand%"))); db.commit()
    wipe(); had = dict(O.JOINED); yield; wipe(); O.JOINED.clear(); O.JOINED.update(had)

def post(client, h, url, action, **v): return client.post(url, headers=h, json={"action": action, "reason": R, "values": v})

def test_lines_by_place(client, admin):
    rows = client.get(APPS, headers=admin).json()["rows"]; assert len(rows) == len(O.LINES) and all(c is False or c == "Not for this app" for x in rows for c in x["cells"][2:4]); url = f"{APPS}/{A}"
    with SessionLocal() as db: assert not O.may(db, A, "shown", "KA")
    assert post(client, admin, url, "lines", shown=True, opens=True).status_code == 200
    with SessionLocal() as db:
        assert O.may(db, A, "shown", "KA") and O.link(db, A, "buyer", "android")["package"] == X["buyer"]["package"] and O.link(db, A, "driver", "ios")["url"] == X["driver"]["ios"] and O.link(db, A, "buyer", "web") is None
    assert post(client, admin, url, "lines", inside=True).status_code == 409 and post(client, admin, url, "lines", place="ZZ", shown=False).status_code == 422 and post(client, admin, url, "lines", place="TN", shown=False).status_code == 200
    with SessionLocal() as db:
        assert O.may(db, A, "opens", "KA") and not O.may(db, A, "opens", "TN") and not O.may(db, A, "inside", "KA"); O.joined(A, lambda db: True)
    assert post(client, admin, url, "lines", inside=True).status_code == 200
    with SessionLocal() as db: assert O.may(db, A, "inside", "KA"); O.JOINED.clear(); assert not O.may(db, A, "inside", "KA")      # its server went away
    assert post(client, admin, url, "clear", place="TN").status_code == 200 and post(client, admin, url, "hours", **{"from": "06:00", "till": None}).status_code == 422 and post(client, admin, url, "hours", **{"from": "06:00", "till": "23:00"}).status_code == 200

def test_other_brands(client, admin):
    assert post(client, admin, f"{BR}/new", "add", name="Sample Brand", website="http://x.in").status_code == 422 and post(client, admin, f"{BR}/new", "add", name="Sample Brand", website="https://brand.example/").status_code == 200
    row = next(r for r in client.get(f"{BR}?q=Sample Brand", headers=admin).json()["rows"]); assert row["cells"] == ["Sample Brand", "https://brand.example/", 0, 0, 0, True]
    assert post(client, admin, f"{BR}/{row['id']}", "off").status_code == 200 and client.get(f"/brands/{row['id']}").status_code == 404 and post(client, admin, f"{BR}/{row['id']}", "on").status_code == 200 and client.get(f"/brands/{row['id']}").status_code == 200

def test_parts_places_people_and_the_link(client, admin, riya):
    """One part for everyone, a plan, a place and a person; what waits for the link can't be turned on; a person is stopped and let in again; stopping the link only turns our side off."""
    from app import models_shop as S
    from app.own_apps import CODE
    two = list(O.START); part = f"{APPS}/part:onway"
    assert post(client, admin, part, "part", who="everyone", **{A: True, two[1]: False}).status_code == 200 and post(client, admin, f"{APPS}/part:shown", "part", who="everyone", **{A: True, two[1]: True}).status_code == 200
    assert post(client, admin, part, "part", who="place", which="ZZ", **{A: True}).status_code == 422 and post(client, admin, part, "part", who="person", which="@nobody_at_all", **{A: True}).status_code == 422 and post(client, admin, f"{APPS}/part:bills", "part", who="everyone", **{A: True}).status_code == 409
    me = client.get("/me", headers=riya).json()
    with SessionLocal() as db: u_ = db.get(M.User, me["id"]); assert O.may_for(db, A, "onway", u_) and not O.may_for(db, two[1], "onway", u_) and not O.may_for(db, two[1], "video", u_)
    for who, which, on in (("plan", "free", False), ("person", me["handle"].lstrip("@"), True)): assert post(client, admin, part, "part", who=who, which=which, **{A: on}).status_code == 200
    with SessionLocal() as db: u_ = db.get(M.User, me["id"]); assert O.may(db, A, "onway", "TN") and not O.may(db, A, "onway", "TN", plan="free") and O.may_for(db, A, "onway", u_)
    assert post(client, admin, part, "part", who="place", which="TN", **{A: False}).status_code == 200; d = client.get(f"{APPS}?tab=places", headers=admin).json(); assert {x["id"] for x in d["rows"]} == {"at:IN", "at:TN", "at:plan:free"}
    assert post(client, admin, f"{APPS}/at:TN", "gone").status_code == 200 and post(client, admin, part, "same", at="plan:free").status_code == 200
    with SessionLocal() as db: assert O.may(db, A, "onway", "TN", plan="free"); db.execute(delete(S.ShopOwnLink).where(S.ShopOwnLink.user_id == me["id"])); l = S.ShopOwnLink(user_id=me["id"], app=A, state="yes", roles=["driver"], joined_at=M.now_ms()); db.add(l); db.commit(); i = l.id
    rows = client.get(f"{APPS}?tab=people&q={me['handle'][1:]}", headers=admin).json()["rows"]; assert [x["id"] for x in rows] == [f"who:{i}"] and rows[0]["cells"][2:4] == ["Delivery person", "Yes"] and rows[0]["cells"][5] is True
    assert post(client, admin, f"{APPS}/who:{i}", "stop").status_code == 200
    with SessionLocal() as db: assert not O.may_for(db, A, "onway", db.get(M.User, me["id"]))
    assert post(client, admin, f"{APPS}/who:{i}", "let").status_code == 200
    with SessionLocal() as db: assert O.may_for(db, A, "onway", db.get(M.User, me["id"])); db.execute(delete(S.ShopOwnLink).where(S.ShopOwnLink.id == i)); db.commit()
    O.joined(two[1], lambda db: True)
    with SessionLocal() as db: assert not any(O.has(two[1], l) for l in O.NEEDS) and not O._is_joined(db, two[1])      # it is only opened, never joined
    assert A in CODE and post(client, admin, f"{APPS}/link:{A}", "cut").status_code == 409      # nothing is connected: nothing to stop
    O.joined(A, lambda db: True); assert "Stop the link now" in client.get(f"{APPS}/link:{A}", headers=admin).text and client.get(APPS, headers=riya).status_code in (401, 403)
