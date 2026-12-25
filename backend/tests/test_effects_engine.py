"""Effects engine (owner yes 26 Dec): one catalogue in the motion system, more than 1,700 effects incl. 3D, every switch OFF by default,
admin routes behind perm config and audited, advertisers pick from what admin allows, the delivered ad carries it only while both switches are on."""
import json, pathlib, subprocess, sys
import pytest
from app import effects_engine as EE
from app import models as M
from app.db import SessionLocal
from tests.conftest import login

ROOT = pathlib.Path(__file__).resolve().parents[2]
DEMO_FAM = {  # the approved demo's FAM list, exactly
    "motion": ["fx_001_float", "fx_002_breathe", "fx_003_orbit", "fx_004_wobble", "fx_005_bounce", "fx_006_flip"],
    "reveal": ["fx_007_rise_in", "fx_008_wipe", "fx_009_blur_in", "fx_010_stagger_letters", "fx_011_scale_pop", "fx_012_unfold"],
    "vibe": ["fx_013_equalizer", "fx_014_pulse_rings", "fx_015_waveform", "fx_016_heartbeat", "fx_017_vinyl_spin", "fx_018_scrub_bar"],
    "loading": ["fx_019_spinner", "fx_020_skeleton_shimmer", "fx_021_dot_jump", "fx_022_indeterminate_bar", "fx_023_morph_loader", "fx_024_blink"],
    "touch": ["fx_025_lift", "fx_026_letter_spread", "fx_027_card_flip", "fx_028_glow", "fx_029__d_tilt", "fx_030_shine_sweep"],
    "ambient": ["fx_031_aurora", "fx_032_film_grain", "fx_033_scanline", "fx_034_rising_particles", "fx_035_grid_pan", "fx_036_light_sweep"],
    "feedback": ["fx_037_error_shake", "fx_038_success_pop", "fx_039_toast", "fx_040_badge_ping", "fx_041_confetti", "fx_042_heart_beat"]}


def test_catalogue_counts_presets_3d_and_copies():
    c = EE.counts()
    assert c["total"] >= 1700 and c["presetsEach"] == 18 and len(EE.PRESETS) == len(set(EE.PRESETS)) == 18
    assert c["threeD"] >= 36 and c["ready"] == 220 and c["named"] == 42 and c["presets"] == c["families"] * 18
    keys = [f["key"] for f in EE.CAT["families"]]; assert len(keys) == len(set(keys))
    variants = [f"{k}~{p}" for k in keys for p in EE.PRESETS]; assert len(variants) == len(set(variants)) == c["presets"]
    assert all(f["heavy"] for f in EE.CAT["families"] if f.get("d3") or f["group"] == "3d")          # every 3D family is heavy
    assert all(EE.FAMILIES[EE.NAMED[k]]["heavy"] for k in ("fx_031_aurora", "fx_032_film_grain", "fx_034_rising_particles", "fx_041_confetti"))
    for g, ks in DEMO_FAM.items():      # the 42 named: seven families of six, each a family of the same group
        assert [k for k, _, f in EE.CAT["named"] if EE.FAMILIES[f]["group"] == g] == ks
    assert {g for g, _ in EE.CAT["groups"]} >= set(DEMO_FAM) | {"3d", "kit"}
    for f in EE.CAT["families"]:        # every movement a phone can play: times rise from 0 to 1, loops never fade text below half
        for ch, pts in f["n"].items():
            assert pts[0][0] == 0 and pts[-1][0] == 1 and all(a[0] < b[0] for a, b in zip(pts, pts[1:])), (f["key"], ch)
            if ch == "o" and f["play"] == "loop": assert min(p[1] for p in pts) >= .5, f["key"]
        assert f["n"] or f.get("ov"), f["key"]
    assert subprocess.run([sys.executable, str(ROOT / "scripts/gen_effects.py"), "--check"], capture_output=True).returncode == 0   # phone files + CSS match
    allg = [f for g, _ in EE.CAT["groups"] for f in json.loads((ROOT / f"mobile/src/lib/effects/{g}.json").read_text())]
    assert sorted(allg, key=lambda f: f["key"]) == sorted(EE.CAT["families"], key=lambda f: f["key"])


def test_everything_off_by_default(client, riya):
    cfg = client.get("/app-config").json()
    assert cfg["features"]["effectsEngine"] is False and cfg["features"]["adEffects"] is False
    e = cfg["motion"]["effects"]; assert set(e["sides"].values()) == {False} and not e["groups"] and not e["families"] and not e["items"]
    assert EE.validate(EE.DEFAULT) is None and all(EE.known(v["fx"]) for v in e["places"].values())
    lines = json.loads((ROOT / "backend/app/data/switch_lines.json").read_text())
    assert all(len(lines[k]["line"]) <= 140 for k in ("effectsEngine", "adEffects"))
    assert client.get("/business/ad-effects", headers=riya).status_code == 404
    assert client.put("/business/creatives/crv_x/effects", json={"entrance": "fx_007_rise_in"}, headers=riya).status_code == 404
    assert not EE.allowed(cfg, "fx_007_rise_in", "glow")
    d = client.get("/effects/defs?ids=fx_007_rise_in,3d.coin_spin~fast-bold-spring,nope").json()["defs"]
    assert set(d) == {"fx_007_rise_in", "3d.coin_spin~fast-bold-spring"} and d["3d.coin_spin~fast-bold-spring"]["preset"] == "fast-bold-spring" and d["3d.coin_spin~fast-bold-spring"]["heavy"]


def test_rule_most_exact_switch_wins():
    on = {"features": {"effectsEngine": True}, "motion": {"effects": {"sides": {"glow": True}, "groups": {"reveal": True}, "families": {"reveal.wipe": False}, "items": {"fx_009_blur_in": False, "reveal.wipe~fast-bold-spring": True}}}}
    assert EE.allowed(on, "fx_007_rise_in", "glow") and not EE.allowed(on, "fx_007_rise_in", "hush")
    assert not EE.allowed(on, "fx_008_wipe", "glow") and EE.allowed(on, "reveal.wipe~fast-bold-spring", "glow") and not EE.allowed(on, "fx_009_blur_in", "glow")
    assert not EE.allowed(on, "fx_001_float", "glow")                                   # its group was never switched on
    assert not EE.allowed({**on, "features": {"effectsEngine": False}}, "fx_007_rise_in", "glow")
    assert not EE.allowed({**on, "motion": {**on["motion"], "master": False}}, "fx_007_rise_in", "glow")
    assert not EE.allowed({**on, "theme": {"social": {"motion": {"enabled": False}}}}, "fx_007_rise_in", "glow")
    assert EE.ready_off({"items": {"ready.intro-1": False}, "families": {"ready.zoom": False}}) >= {"intro-1", "zoom-1"} and EE.ready_off({}) == set()


def test_admin_routes_need_config_permission_and_are_audited(client, admin, riya):
    assert client.get("/admin/effects", headers=riya).status_code == 403
    assert client.put("/admin/effects", json={"features": {"effectsEngine": True}}, headers=riya).status_code == 403
    r = client.get("/admin/effects", headers=admin).json()
    assert r["counts"]["total"] >= 1700 and len(r["ready"]) == 220 and "n" not in r["families"][0] and r["liveFeatures"] == {"effectsEngine": False, "adEffects": False}
    bad = lambda body: client.put("/admin/effects", json=body, headers=admin).status_code       # noqa: E731
    assert bad({"effects": {"sides": {"tv": True}}}) == 400 and bad({"effects": {"speed": 5}}) == 400 and bad({"effects": {"places": {"nope.key": {"fx": "fx_001_float"}}}}) == 400
    assert bad({"effects": {"places": {"glow.like": {"fx": "fx_999_none"}}}}) == 400 and bad({"features": {"payments": True}}) == 400 and bad({"effects": {"items": {"fx_001_float": "yes"}}}) == 400
    try:
        assert bad({"features": {"effectsEngine": True}, "effects": {"sides": {"glow": True}, "groups": {"feedback": True}, "speed": 1.5,
                                                                      "places": {"glow.like": {"fx": "fx_042_heart_beat", "preset": "fast-bold-spring"}, "glow.unseen_ring": None}}}) == 200
        cfg = client.get("/app-config").json(); e = cfg["motion"]["effects"]
        assert cfg["features"]["effectsEngine"] is True and e["sides"]["glow"] is True and e["sides"]["hush"] is False and e["speed"] == 1.5
        assert e["places"]["glow.like"] == {"fx": "fx_042_heart_beat", "preset": "fast-bold-spring"} and e["places"]["glow.unseen_ring"] is None
        assert e["places"]["hush.online_dot"] == {"fx": "fx_002_breathe"}             # the other shipped places stay
        assert EE.allowed(cfg, "fx_042_heart_beat", "glow")
        with SessionLocal() as db:
            assert db.query(M.Audit).filter(M.Audit.action == "effects.set").count() >= 1
    finally:
        bad({"features": {"effectsEngine": False}, "effects": {"sides": {"glow": False}, "groups": {"feedback": False}, "speed": 1, "places": {"glow.like": None, "glow.unseen_ring": {"fx": "fx_014_pulse_rings"}}}})
    assert client.get("/app-config").json()["features"]["effectsEngine"] is False


@pytest.mark.usefixtures("dated")
def test_advertiser_picks_from_what_admin_allows_and_the_ad_carries_it(client, admin, riya, monkeypatch):
    from tests.test_ad_creatives import setup, go_live, upload
    from app.providers import razorpay
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/x"})
    _, cp = setup(client, admin, riya); go_live(client, admin, riya, cp); v = login(client, "u5@demo.vibeloop.app")
    cr = client.post(f"/business/campaigns/{cp['id']}/creatives", headers=riya, json={"format": "image", "title": "Masala dosa", "body": "Hot till 11", "cta": "Order now",
                     "url": "https://dosa.example.in", "media": [{"mediaId": upload(client, riya)}]}).json()
    client.post(f"/business/creatives/{cr['id']}/submit", headers=riya); client.post(f"/admin/ads/creatives/{cr['id']}/review", json={"action": "approve"}, headers=admin)
    put = lambda body: client.put("/admin/effects", json=body, headers=admin)         # noqa: E731
    try:
        assert put({"features": {"effectsEngine": True, "adEffects": True}}).status_code == 200
        assert client.get("/business/ad-effects", headers=riya).json() == {"entrance": [], "highlight": []}   # no side, no group on yet
        assert put({"effects": {"sides": {"ads": True}, "groups": {"reveal": True, "touch": True}}}).status_code == 200
        ch = client.get("/business/ad-effects", headers=riya).json()
        ent, hi = {d["id"] for d in ch["entrance"]}, {d["id"] for d in ch["highlight"]}
        assert "fx_007_rise_in" in ent and "3d.door_swing" not in ent and hi == {"fx_030_shine_sweep", "fx_028_glow"}
        p = f"/business/creatives/{cr['id']}/effects"
        assert client.put(p, json={"entrance": "fx_031_aurora"}, headers=riya).status_code == 400      # ambient is not on
        assert client.put(p, json={"entrance": "fx_007_rise_in"}, headers=v).status_code in (403, 404)  # not this person's ad
        assert client.put(p, json={"entrance": "fx_007_rise_in", "highlight": "fx_030_shine_sweep"}, headers=riya).status_code == 200
        assert client.get(p, headers=riya).json() == {"entrance": "fx_007_rise_in", "highlight": "fx_030_shine_sweep"}
        ad = client.get("/ads/slot?place=feed", headers=v).json()["ad"]
        assert ad["effects"]["entrance"]["family"] == "reveal.rise_in" and ad["effects"]["highlight"]["id"] == "fx_030_shine_sweep"
        assert put({"features": {"adEffects": False}}).status_code == 200
        assert "effects" not in (client.get("/ads/slot?place=feed", headers=v).json().get("ad") or {}) and client.get(p, headers=riya).status_code == 404
    finally:
        put({"features": {"effectsEngine": False, "adEffects": False}, "effects": {"sides": {"ads": False}, "groups": {"reveal": False, "touch": False}}})


def test_null_takes_a_setting_out_again():
    from app.effects_engine import _merge
    cur = {"families": {"motion.spin": True, "reveal.slide_in": False}, "places": {"glow.unseen_ring": {"fx": "fx_014_pulse_rings"}}, "ads": {"entrance": ["fx_007_rise_in"]}}
    out = _merge(cur, {"families": {"motion.spin": None}, "places": {"glow.unseen_ring": None}, "ads": {"highlight": ["fx_028_glow"]}})
    assert out["families"] == {"reveal.slide_in": False}                 # null = "as the group" again
    assert out["places"] == {"glow.unseen_ring": None}                     # in places null = today's movement
    assert out["ads"] == {"highlight": ["fx_028_glow"]}                    # ads lists are replaced whole
