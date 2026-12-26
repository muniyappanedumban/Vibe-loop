"""vl5 biz_money: four shop parts, OFF by default (404), registered as shop switches."""
from app import biz_money as BM
from app.config_resolver import BASE
from app.feature_registry import META


def test_parts_off_and_registered():
    for k in BM.PARTS: assert BASE["features"][k] is False and k in META, k


def test_off_means_404(client, riya):
    for p in ("/shop/stores/x/morning", "/shop/stores/x/gst-month?month=2026-12", "/shop/stores/x/closing"):
        assert client.get(p, headers=riya).status_code == 404, p
    assert client.post("/shop/stores/x/khata/usr_asha/remind", headers=riya).status_code == 404


def test_the_gst_month_comes_as_a_file(client, monkeypatch):
    """The page's own maker of files is used, so a change there can't leave this one behind (it did, 26 Dec)."""
    from types import SimpleNamespace as N
    from app import models as M
    from app.db import SessionLocal
    monkeypatch.setattr(BM, "_store", lambda *a: N(name="Asha's Store", settings={})); monkeypatch.setattr(BM, "_parts", lambda *a: [])
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); got = {f: BM.gst_month("x", "2026-12", f, u, db) for f in ("json", "csv", "xlsx", "pdf")}
    assert got["json"]["total"] == {"taxable": 0, "gst": 0} and b"GST rate %" in got["csv"].body and b"Asha" not in got["csv"].body.split(b"\n")[0]
    assert got["pdf"].body[:4] == b"%PDF" and got["xlsx"].body[:2] == b"PK" and all(f"loopvib-gst-2026-12.{f}" in got[f].headers["content-disposition"] for f in ("csv", "xlsx", "pdf"))
