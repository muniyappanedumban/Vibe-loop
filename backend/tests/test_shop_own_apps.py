"""Our own apps: everything off at the start, each line by place, the app of the person's role; lines that need its server wait. Other brands: the Promotion Centre's partners, seen and tapped only."""
import pytest
from sqlalchemy import delete
from app import models as M, shop_own_apps as O
from app.brands import Brand
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_v6 import u  # noqa: F401
R = "checked for the test"; APPS, BR = "/admin/shop/desks/own-apps", "/admin/shop/desks/other-brands"

@pytest.fixture(autouse=True)
def clean(client):
    def wipe():
        with SessionLocal() as db: db.execute(delete(M.KV).where(M.KV.ns == O.NS, M.KV.key == O.KEY)); db.execute(delete(Brand).where(Brand.name.like("Sample Brand%"))); db.commit()
    wipe(); yield; wipe(); O.JOINED.clear()

def post(client, h, url, action, **v): return client.post(url, headers=h, json={"action": action, "reason": R, "values": v})

def test_lines_by_place(client, admin, riya, monkeypatch):
    assert client.get("/shop/own-apps", headers=riya).json() == {"apps": []} and [r["cells"][1:7] for r in client.get(APPS, headers=admin).json()["rows"]][:2] == [[False] * 6] * 2
    for k in ("shop", "shopOwnApps"): monkeypatch.setitem(BASE["features"], k, True)
    assert client.get("/shop/own-apps", headers=riya).json() == {"apps": []}; url = f"{APPS}/dendo"
    assert post(client, admin, url, "lines", shown=True, opens=True).status_code == 200; x = client.get("/shop/own-apps?platform=android", headers=riya).json()["apps"]; assert [(a["id"], a["link"]["package"], a["lines"]) for a in x] == [("dendo", "com.dendo.update.user", ["shown", "opens"])]
    assert client.get("/shop/own-apps?platform=ios&role=driver", headers=riya).json()["apps"][0]["link"]["url"].endswith("id6754546419") and client.get("/shop/own-apps?platform=web", headers=riya).json()["apps"][0]["link"] is None
    assert post(client, admin, url, "lines", inside=True).status_code == 409 and post(client, admin, url, "lines", place="ZZ", shown=False).status_code == 422 and post(client, admin, url, "lines", place="TN", shown=False).status_code == 200
    with SessionLocal() as db:
        assert O.may(db, "dendo", "opens", "KA") and not O.may(db, "dendo", "opens", "TN") and not O.may(db, "dendo", "inside", "KA"); O.joined("dendo", lambda db: True)
    assert post(client, admin, url, "lines", inside=True).status_code == 200
    with SessionLocal() as db: assert O.may(db, "dendo", "inside", "KA"); O.JOINED.clear(); assert not O.may(db, "dendo", "inside", "KA")      # its server went away
    assert post(client, admin, url, "clear", place="TN").status_code == 200 and post(client, admin, url, "hours", **{"from": "06:00", "till": None}).status_code == 422 and post(client, admin, url, "hours", **{"from": "06:00", "till": "23:00"}).status_code == 200

def test_other_brands(client, admin):
    assert post(client, admin, f"{BR}/new", "add", name="Sample Brand", website="http://x.in").status_code == 422 and post(client, admin, f"{BR}/new", "add", name="Sample Brand", website="https://brand.example/").status_code == 200
    row = next(r for r in client.get(f"{BR}?q=Sample Brand", headers=admin).json()["rows"]); assert row["cells"] == ["Sample Brand", "https://brand.example/", 0, 0, 0, True]
    assert post(client, admin, f"{BR}/{row['id']}", "off").status_code == 200 and client.get(f"/brands/{row['id']}").status_code == 404 and post(client, admin, f"{BR}/{row['id']}", "on").status_code == 200 and client.get(f"/brands/{row['id']}").status_code == 200
