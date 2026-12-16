"""Printing at a store: OFF by default, the price is worked out here, only that store opens the file, one opening per link, and the file is gone after collecting."""
import os, zlib
import pytest
from app import models as M, models_shop as S, shop_print as P
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")
N = iter(range(1000)); STORE = "sst_print"; RATES = {"a4Black": 100, "a4Colour": 800, "photo": 1500, "spiral": 3000}
PDF = b"%PDF-1.4\n" + b"".join(b"%d 0 obj<</Type /Page /Parent 1 0 R>>endobj\n" % i for i in range(2, 26)) + b"1 0 obj<</Type /Pages /Count 24>>endobj\n%%EOF"


def up(uid, data=PDF, mime="application/pdf", ext="pdf", **kw):
    from app.routes_media import MEDIA_DIR
    mid = f"print{next(N):06d}"
    with open(os.path.join(MEDIA_DIR, f"{mid}.{ext}"), "wb") as f: f.write(data)
    with SessionLocal() as db: db.add(M.MediaFile(**{"id": mid, "owner_id": uid, "mime": mime, "size": len(data), "kind": "file", "name": "Project.pdf", **kw})); db.commit()
    return f"/media/{mid}.{ext}"

@pytest.fixture
def world(client, riya, monkeypatch):
    from app.cache import cache
    for k in ("shop", "shopPrint"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()
    with SessionLocal() as db:
        db.merge(M.KV(ns="shop_area", key="TN", value={"shopPrint": True}))      # open in one state only
        db.merge(S.ShopStore(id=STORE, owner_id="usr_riya", name="Sri Copy Point", state="open", town="Dharmapuri", state_code="TN", settings={"booking": {"keep": 1}})); db.commit()
    assert client.put(f"/shop/stores/{STORE}/print", headers=riya, json={"on": True, "prices": RATES}).status_code == 200
    return login(client, "u1@demo.vibeloop.app")

def job(**kw): return {"key": f"key-{next(N):08d}", "job": "print", "files": [{"media": up("u1"), "pages": 1, "copies": 2, "sides": "both"}], "binding": "spiral", **kw}


def test_pages_of_a_pdf():
    packed = zlib.compress(b"<</Type/Page/Parent 1 0 R>> <</Type /Page>> <</Type/Pages/Kids[]>>")
    assert P.count_pages(PDF) == 24 and P.count_pages(b"%PDF-1.7\n5 0 obj<</Type/ObjStm/N 3/First 10/Filter/FlateDecode/Length 9>>stream\r\n" + packed + b"\nendstream") == 2
    assert P.count_pages(b"%PDF-1.4 /Encrypt /Type /Page") is None and P.count_pages(b"no") is None


def test_off_is_off(client, riya):
    with SessionLocal() as db: db.merge(S.ShopStore(id=STORE, owner_id="usr_riya", name="Sri Copy Point", state="open", settings={"print": {"on": True, "prices": RATES}})); db.commit()
    u1 = login(client, "u1@demo.vibeloop.app")
    assert client.get("/shop/print/stores?q=Dharmapuri", headers=u1).status_code == 404 and client.post(f"/shop/stores/{STORE}/prints", headers=u1, json=job()).status_code == 404


def test_price_list_and_quote(client, riya, world):
    assert [x["from"] for x in client.get("/shop/print/stores?q=dharmapuri", headers=world).json()["items"] if x["id"] == STORE] == [100]
    assert client.put(f"/shop/stores/{STORE}/print", headers=world, json={"on": True, "prices": RATES}).status_code == 404 and client.put(f"/shop/stores/{STORE}/print", headers=riya, json={"on": True, "prices": {"spiral": 5}}).status_code == 400
    with SessionLocal() as db: assert db.get(S.ShopStore, STORE).settings["booking"] == {"keep": 1}      # the other settings stay
    q = lambda **k: client.post(f"/shop/stores/{STORE}/print/quote", headers=world, json=job(**k))      # noqa: E731
    r = q().json(); assert r["pages"] == [24] and r["total"] == 24 * 2 * 100 + 2 * 3000      # 24 counted here, not the 1 the app said
    assert q(paper="a3").status_code == 409 and q(cover=True).status_code == 409 and q(files=[{"copies": 1}]).status_code == 400
    assert q(files=[{"media": up("u2")}]).status_code == 400 and q(files=[{"media": up("u1", public=True)}]).status_code == 409 and q(files=[{"media": up("u1", mime="text/plain", ext="txt")}]).status_code == 415
    assert q(job="copy", binding=None, files=[{"pages": 10}]).json()["total"] == 1000


def test_one_job_from_sending_to_collecting(client, riya, world):
    b = job(); r = client.post(f"/shop/stores/{STORE}/prints", headers=world, json=b); assert r.status_code == 200, r.text; pid = r.json()["id"]; mid = b["files"][0]["media"][7:].split(".")[0]
    assert client.post(f"/shop/stores/{STORE}/prints", headers=world, json=b).json()["id"] == pid                                      # the same key: the same job
    assert client.post(f"/shop/stores/{STORE}/prints", headers=world, json={**b, "key": "another-key"}).status_code == 409 and client.post(f"/shop/stores/{STORE}/prints", headers=world, json=job(total=5)).status_code == 409
    go = lambda step, h=riya, **k: client.post(f"/shop/prints/{pid}/{step}", headers=h, json=k)      # noqa: E731
    u2 = login(client, "u2@demo.vibeloop.app"); assert client.get(f"/shop/prints/{pid}", headers=u2).status_code == 404 and go("open", u2).status_code == 404 and go("open", world).status_code == 403
    assert go("open").status_code == 409 and go("printed").status_code == 409 and go("accept", world).status_code == 409 and go("accept").status_code == 200 and go("cancel", world).status_code == 409
    url = go("open").json()["url"]; assert client.get(url.replace("n=0", "n=1")).status_code == 404
    f = client.get(url); assert f.status_code == 200 and f.content == PDF and f.headers["cache-control"] == "no-store" and client.get(url).status_code == 404      # works once
    old = go("open").json()["url"]
    with SessionLocal() as db: db.get(S.ShopPrint, pid).ticket_until = 1; db.commit()
    assert client.get(old).status_code == 404 and go("printed").json()["code"] is None
    code = client.get(f"/shop/prints/{pid}", headers=world).json()["code"]; assert len(code) == 6 and go("collect", code="000000" if code != "000000" else "111111").status_code == 400
    late = go("open").json()["url"]; x = go("collect", code=code).json(); assert x["state"] == "collected" and x["filesGone"] and x["files"][0]["name"] is None and x["files"][0]["pages"] == 24
    from app.routes_media import MEDIA_DIR
    with SessionLocal() as db: assert db.get(M.MediaFile, mid) is None and db.get(S.ShopPrint, pid).code is None
    assert not os.path.exists(os.path.join(MEDIA_DIR, f"{mid}.pdf")) and client.get(late).status_code == 404 and go("open").status_code == 409
    assert pid in [i["id"] for i in client.get("/shop/prints", headers=world).json()["items"]] and pid in [i["id"] for i in client.get(f"/shop/prints?side=store&storeId={STORE}", headers=riya).json()["items"]]
    assert client.get(f"/shop/prints?side=store&storeId={STORE}", headers=world).status_code == 404


def test_refused_wrong_codes_and_forgotten_files(client, riya, world, monkeypatch):
    b = job(); pid = client.post(f"/shop/stores/{STORE}/prints", headers=world, json=b).json()["id"]
    assert client.post(f"/shop/prints/{pid}/refuse", headers=riya, json={}).status_code == 400 and client.post(f"/shop/prints/{pid}/refuse", headers=riya, json={"why": "No colour ink today"}).json()["filesGone"]
    c = job(); pid = client.post(f"/shop/stores/{STORE}/prints", headers=world, json=c).json()["id"]; go = lambda step, **k: client.post(f"/shop/prints/{pid}/{step}", headers=riya, json=k).status_code      # noqa: E731
    monkeypatch.setitem(BASE["features"], "shopPrint", False); assert go("accept") == 200 and go("printed") == 200      # switched off: the open one finishes
    assert [go("collect", code="12") for _ in range(6)] == [400] * 5 + [429]
    with SessionLocal() as db: db.get(S.ShopPrint, pid).at = 1; db.commit(); assert P.sweep(db) == 1 and P.sweep(db) == 0
    with SessionLocal() as db: assert db.get(M.MediaFile, c["files"][0]["media"][7:].split(".")[0]) is None
