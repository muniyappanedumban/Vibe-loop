"""The settings centre (settingsCentre, OFF): 24 kinds, every place is a real page or desk, no value is copied, last change from the audit log."""
import pathlib, re
from app import settings_centre as C, shop_admin as SA
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from app.perms import AREAS
from app.security import audit

ROOT = pathlib.Path(__file__).parents[2]


def test_every_place_is_real():
    app_tsx = (ROOT / "admin/src/App.tsx").read_text(encoding="utf8"); pages = set(re.findall(r"^  \['(\w+)', '", app_tsx, re.M)); lines = "\n".join(p.read_text(encoding="utf8") for p in (ROOT / "backend/app").glob("*.py") if p.name != "settings_centre.py")
    assert len(C.KINDS) == 24 and len({k[0] for k in C.KINDS}) == 24; bad = []
    for _n, _s, _c, places in C.KINDS:
        assert places
        for name, href, _w, right, begins in places:
            page, _, d = href.partition("?desk="); assert page in pages, href; assert not d or d == "@places" or d in SA.DESKS, href
            assert right in AREAS or right in ("", "owner"), (name, right)
            bad += [b for b in begins if not (d and b == f"shop.{d}.") and not re.search(r"""audit\([^\n]*?["']""" + re.escape(b), lines)]
    assert bad == []


def test_off_then_who_changed_last(client, admin, riya, monkeypatch):
    assert client.get("/admin/settings-centre", headers=admin).status_code == 404
    monkeypatch.setitem(BASE["features"], C.KEY, True); cache.clear()
    assert client.get("/admin/settings-centre", headers=riya).status_code in (401, 403)
    with SessionLocal() as db: audit(db, "@somebody", "shop.kinds.rules", "a: b"); db.commit()
    r = client.get("/admin/settings-centre", headers=admin).json(); p = next(k for k in r["kinds"] if k["name"] == "Restaurants")["places"]
    assert len(r["kinds"]) == 24 and r["seesHistory"] and p[0]["last"]["by"] == "@somebody" and p[0]["mayChange"] is True and p[1]["last"] is None
