"""Telangana is TG or TS and Odisha is OD or OR, depending on which list saved it. Both codes are one state wherever states are matched."""
import pytest
from app import models as M, config_resolver as R
from app.db import SessionLocal
from app.india_states import codes, hit
from app.promotions import _zone_ok


@pytest.mark.parametrize("st,zone", [("TG", "IN-SOUTH"), ("TS", "IN-SOUTH"), ("OD", "IN-EAST"), ("OR", "IN-EAST")])
def test_zone_and_promos(client, admin, riya, st, zone):
    mk = lambda **t: client.post("/admin/promos", headers=admin, json={"title": "T", "placement": ["explore"], "target": t}).json()["id"]
    by_zone, other = mk(zones=[zone]), mk(zones=["IN-NORTH"])
    tel, odi = [mk(states=[c]) for c in ("TS", "TG")], [mk(states=[c]) for c in ("OD", "OR")]
    with SessionLocal() as db: db.get(M.User, "usr_riya").state = st; db.commit()
    assert client.get("/app-config", headers=riya).json()["resolvedFor"]["zone"] == zone
    got = {p["id"] for p in client.get("/promos?placement=explore", headers=riya).json()}
    mine, theirs = (tel, odi) if zone == "IN-SOUTH" else (odi, tel)
    assert by_zone in got and other not in got and set(mine) <= got and not set(theirs) & got


def test_every_state_in_the_location_list_and_the_app_has_one_region(client):
    import re, pathlib
    from app import geo_india as G
    src = pathlib.Path(__file__).parents[2]
    app = set(re.findall(r"code: '([A-Z]{2})'", (src / "mobile/src/lib/india.ts").read_text()))
    geo = set(re.findall(r'\("([A-Z]{2})", "[^"]+", "(?:state|ut)"', pathlib.Path(G.__file__).read_text()))
    assert len(app) == len(geo) == 36
    for s in app | geo: assert R.zone_for("IN", R.DEFAULT_ZONES, s) != "IN-ALL", s


@pytest.mark.parametrize("a,b", [("TG", "TS"), ("TS", "TG"), ("OD", "OR"), ("OR", "OD")])
def test_ads_include_and_exclude(a, b):
    assert _zone_ok({"states": [a], "strict": True}, set(), "IN", b, "") and not _zone_ok({"states": [a], "strict": True}, set(), "IN", "TN", "")
    assert not _zone_ok({"excludeStates": [a]}, set(), "IN", b, "")          # an excluded state stays excluded under its other code


def test_campaign_and_announcement(client, monkeypatch):
    from types import SimpleNamespace as N
    from app.announce_rules import _matches
    u = N(state="TG", profile={"country": "IN"})
    assert _matches(N(segment={"states": ["TS"]}, strict_zone=True), u) and not _matches(N(segment={"states": ["TN"]}, strict_zone=True), u)
    assert not _matches(N(segment={"countries": ["OD"]}, strict_zone=True), N(state="", profile={"country": "OR"}))   # countries have no aliases
    from app import campaigns as C, consents
    monkeypatch.setattr(consents, "marketing_ok", lambda db, ids: set(ids))   # consent has its own tests; this is about the state filter
    with SessionLocal() as db:
        db.get(M.User, "usr_riya").state = "TG"; db.commit(); now = M.now_ms()
        assert "usr_riya" in C.audience(db, {"states": ["TS"]}, now) and "usr_riya" not in C.audience(db, {"states": ["TN"]}, now)


def test_district_zone_under_either_code():
    z = {"HYD": {"countries": [], "districts": ["TS:hyderabad"]}, "IN-ALL": {"countries": ["IN"]}}
    assert R.zone_for("IN", z, "TG", "TG:hyderabad") == "HYD" == R.zone_for("IN", z, "TS", "TS:hyderabad")


def test_helper():
    assert codes("tg") == {"TG", "TS"} and codes("TN") == {"TN"} and not codes("") and not hit("", ["TS"]) and not hit(None, []) and not hit("TN", None)


def test_campaign_districts_under_either_code(monkeypatch):
    """No database: the audience loop over made-up people."""
    import types
    from app import campaigns as CP, consents
    U = lambda i, st, d, **p: types.SimpleNamespace(id=i, state=st, profile={"country": "IN", "district": d, **p})  # noqa: E731
    people = [U("a", "TS", "Hyderabad"), U("b", "TG", "hyderabad"), U("c", "OR", "Cuttack"), U("d", "TN", "Hyderabad"), U("e", "TS", None), U("f", None, "Cuttack")]
    class DB:
        def scalars(self, q):
            r = people if "FROM users" in str(q) else []
            return types.SimpleNamespace(all=lambda: r, __iter__=None) if not r else r
    monkeypatch.setattr(consents, "marketing_ok", lambda db, ids: ids)
    run = lambda **seg: CP.audience(DB(), seg, 10**12)  # noqa: E731
    assert run(districts=["TS:hyderabad"]) == run(districts=["TG:hyderabad"]) == ["a", "b"]
    assert run(districts=["OD:cuttack"]) == ["c"] and run(districts=["cuttack"]) == ["c", "f"] and run(districts=["hyderabad"]) == ["a", "b", "d"]
    assert run(states=["TG"]) == ["a", "b", "e"] and run(states=["TG"], districts=["hyderabad"]) == ["a", "b"]


def test_announcement_and_help_under_either_code():
    import types
    from app import announce_rules as AR, support_help as SH
    NS = types.SimpleNamespace
    r = lambda d, strict=False: NS(segment={"districts": d}, strict_zone=strict)  # noqa: E731
    u = lambda st, d: NS(state=st, profile={"district": d})  # noqa: E731
    for rule, st in (("ts:hyderabad", "TG"), ("tg:hyderabad", "TS"), ("od:cuttack", "OR")):
        assert AR._matches(r([rule]), u(st, rule.split(":")[1].title())) and not AR._matches(r([rule]), u("TN", rule.split(":")[1]))
    assert AR._matches(r(["ts:hyderabad"]), u("TG", None)) and not AR._matches(r(["ts:hyderabad"], True), u("TG", None))      # unknown: as before
    c = lambda st: NS(platform=None, mode=None, lang=None, state=st, district=None, appVersion=None)  # noqa: E731
    assert SH.matches({"states": ["TS"]}, c("TG"), 0) and SH.matches({"states": ["od"]}, c("OR"), 0) and not SH.matches({"states": ["TS"]}, c("TN"), 0) and not SH.matches({"states": ["TS"]}, c(None), 0)
