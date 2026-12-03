"""APPEAR-3: personal colour studio (WCAG AA) + shareable themes, switches off by default, report → hide, erasure."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login

OK = {"bg": "#FFFFFF", "surface": "#F4F6FA", "ink": "#111827", "primary": "#1E4C80", "accent": "#0E7C86"}


def on(client, admin, **kw):
    a = {"colorStudio": {"enabled": True}, "sharedThemes": {"enabled": True, "maxPublished": kw.get("limit", 2)}}
    assert client.put("/admin/config/base", headers=admin, json={"appearance": a}).status_code == 200


def test_switches_off_by_default(client, riya):
    assert client.put("/me/theme-colors", headers=riya, json={"module": "hush", "colors": OK}).status_code == 403
    assert client.post("/me/themes", headers=riya, json={"name": "Calm", "module": "hush", "colors": OK}).status_code == 403
    assert client.get("/me/theme-colors", headers=riya).json() == {"enabled": False, "colors": {}}


def test_contrast_refused_or_adjusted(client, admin, riya):
    on(client, admin)
    bad = {**OK, "ink": "#CCCCCC"}                       # light grey text on white
    r = client.put("/me/theme-colors", headers=riya, json={"module": "glow", "colors": bad})
    assert r.status_code == 400 and "4.5" in r.json()["detail"]
    r = client.put("/me/theme-colors", headers=riya, json={"module": "glow", "colors": {**bad, "primary": "#FFD966"}, "adjust": True}).json()
    assert r["colors"]["ink"] == "#000000" and r["colors"]["primary"] != "#FFD966" and len(r["adjusted"]) == 2
    client.put("/me/theme-colors", headers=riya, json={"module": "hush", "colors": OK})
    mine = client.get("/me/theme-colors", headers=riya).json()["colors"]
    assert set(mine) == {"glow", "hush"} and mine["hush"]["ink"] == "#111827"          # Hush and Glow kept separate


def test_share_import_report_hide_and_erase(client, admin, riya):
    on(client, admin, limit=1)
    for bad in ({"name": "see https://x.in", "module": "hush", "colors": OK}, {"name": "x", "module": "hush", "colors": OK},
                {"name": "Admin pick", "module": "hush", "colors": OK}, {"name": "Calm", "module": "hush", "colors": OK, "wallpaper": "nope"},
                {"name": "Calm", "module": "hush", "colors": {**OK, "ink": "#EEEEEE"}}):
        assert client.post("/me/themes", headers=riya, json=bad).status_code == 400, bad
    assert client.post("/me/themes", headers=riya, json={"name": "Calm", "module": "hush", "colors": OK, "url": "https://x"}).status_code == 422
    assert client.post("/me/themes", headers=riya, json={"name": "Calm", "module": "hush", "colors": {**OK, "script": "#000000"}}).status_code == 422
    code = client.post("/me/themes", headers=riya, json={"name": "Calm teal", "module": "hush", "colors": OK, "wallpaper": "lagoon"}).json()["code"]
    assert client.post("/me/themes", headers=riya, json={"name": "Second", "module": "glow", "colors": OK}).status_code == 409   # per-user limit
    fan = login(client, "u4@demo.vibeloop.app")
    p = client.get(f"/themes/{code}", headers=fan).json()
    assert p["colors"]["ink"] == "#111827" and "owner" not in p
    assert client.put("/me/theme-colors", headers=fan, json={"module": p["module"], "colors": p["colors"]}).status_code == 200   # import
    tk = client.post(f"/themes/{code}/report", headers=fan, json={"details": "offensive name"}).json()["ticket"]
    with SessionLocal() as db: assert db.query(M.Ticket).filter_by(code=tk, target_type="theme").count() == 1
    assert client.get("/admin/themes?reported=true", headers=admin).json()[0]["code"] == code
    assert client.post(f"/admin/themes/{code}/hide", headers=riya).status_code == 403
    client.post(f"/admin/themes/{code}/hide", headers=admin)
    assert client.get(f"/themes/{code}", headers=fan).status_code == 404
    with SessionLocal() as db: assert db.query(M.Audit).filter_by(action="theme.hide").count() == 1
    from app import user_themes
    with SessionLocal() as db:
        user_themes.erase(db, "usr_riya"); db.commit()
        assert not db.get(M.KV, ("themes", code)) and not db.get(M.KV, ("usertheme", "usr_riya")) and not db.get(M.KV, ("themesby", "usr_riya"))


def test_catalogue_switch_turns_appearance_features_off(client, admin, riya):
    """CAT10K (#426): the catalogue entry for each appearance feature is an admin kill switch on top of its config."""
    on(client, admin)
    sw = lambda key, app, v: client.put("/admin/catalog10k/switch", headers=admin, json={"changes": [{"key": key, "app": app, "on": v}], "reason": "test"})
    assert client.put("/me/theme-colors", headers=riya, json={"module": "glow", "colors": OK}).status_code == 200
    assert sw("00401", "glow", False).status_code == 200
    try:
        assert client.put("/me/theme-colors", headers=riya, json={"module": "glow", "colors": OK}).status_code == 403
        assert client.put("/me/theme-colors", headers=riya, json={"module": "hush", "colors": OK}).status_code == 200   # Hush separate
        assert sw("M005", "global", False).status_code == 200     # whole Color studio module off
        assert client.put("/me/theme-colors", headers=riya, json={"module": "hush", "colors": OK}).status_code == 403
    finally:
        sw("00401", "glow", None); sw("M005", "global", None)
    assert client.put("/me/theme-colors", headers=riya, json={"module": "glow", "colors": OK}).status_code == 200


def test_one_report_per_person_and_admin_list_in_sql(client, admin, riya):
    """vibeloop2 MED-1 / vibeloop5 LOW-a: a person reports a theme once; the count is distinct reporters. LOW-3: /admin/themes filters in SQL."""
    on(client, admin, limit=1)
    code = client.post("/me/themes", headers=riya, json={"name": "Calm sea", "module": "hush", "colors": OK}).json()["code"]
    other = login(client, "u3@demo.vibeloop.app")
    assert client.post(f"/themes/{code}/report", headers=other, json={"details": "spam name"}).status_code == 200
    assert client.post(f"/themes/{code}/report", headers=other, json={"details": "again"}).status_code == 409
    assert [r["reports"] for r in client.get("/admin/themes?reported=true", headers=admin).json() if r["code"] == code] == [1]


def test_colours_kept_on_the_phone_only(client, admin, riya):
    """Curated 060: checked here, kept nowhere here; OFF until an admin turns features.phoneColors on."""
    on(client, admin)
    put = lambda **kw: client.put("/me/theme-colors", headers=riya, json={"module": "glow", "colors": OK, **kw})
    mine = lambda: client.get("/me/theme-colors", headers=riya).json()["colors"]
    assert put().status_code == 200 and client.put("/me/theme-colors", headers=riya, json={"module": "hush", "colors": OK}).status_code == 200
    assert put(keep=False).status_code == 403 and set(mine()) == {"glow", "hush"}                 # switch off: refused, nothing lost
    assert client.put("/admin/config/base", headers=admin, json={"appearance": {"colorStudio": {"enabled": True}}, "features": {"phoneColors": True}}).status_code == 200
    assert put(keep=False, colors={**OK, "ink": "#CCCCCC"}).status_code == 400 and "glow" in mine()   # unreadable: refused, nothing lost
    r = put(keep=False, adjust=True, colors={**OK, "ink": "#CCCCCC"}).json()
    assert r["kept"] is False and r["colors"]["ink"] == "#000000" and set(mine()) == {"hush"}        # the earlier Glow copy is gone, Hush stays
    assert put().status_code == 200 and set(mine()) == {"glow", "hush"}                              # back to the account
