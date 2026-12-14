"""EM-24-023 multilingual testing: every shipped language pack is in its own script, keeps the English placeholders,
fits the tab bar, and is actually served by /app-config. (RTL is decided in the app: mobile/src/lib/rtl.ts.)"""
import json, os, re, unicodedata
from app import i18n_packs as P

SCRIPT = {"as": "BENGALI", "bn": "BENGALI", "brx": "DEVANAGARI", "doi": "DEVANAGARI", "gu": "GUJARATI", "hi": "DEVANAGARI",
          "kn": "KANNADA", "kok": "DEVANAGARI", "mai": "DEVANAGARI", "ml": "MALAYALAM", "mr": "DEVANAGARI", "ne": "DEVANAGARI",
          "or": "ORIYA", "pa": "GURMUKHI", "sa": "DEVANAGARI", "ks": "ARABIC", "sd": "ARABIC", "ta": "TAMIL", "te": "TELUGU", "ur": "ARABIC"}
DIR = os.path.dirname(P.__file__)
TAB_MAX = 16   # longest label that fits a 5-tab bar at 12 px on a 360 px phone

def packs():
    for f in sorted(os.listdir(DIR)):
        if f.endswith(".json") and not f.startswith("_"): yield f[:-5], json.load(open(os.path.join(DIR, f), encoding="utf-8"))["strings"]

def test_every_shipped_pack_has_a_known_script():
    assert {c for c, _ in packs()} <= set(SCRIPT), "add the new language's script to SCRIPT"

def test_packs_are_written_in_their_own_script():
    for code, s in packs():
        letters = [unicodedata.name(ch, "?").split()[0] for v in s.values() for ch in v if ch.isalpha()]
        share = letters.count(SCRIPT[code]) / max(1, len(letters))
        assert share >= 0.9, (code, round(share, 2))   # a pack mostly in Latin/another script = untranslated or wrong file

def test_placeholders_survive_translation():
    en = {k: v for grp in json.load(open(os.path.join(DIR, "_catalog.json"), encoding="utf-8")).values() if isinstance(grp, dict) for k, v in grp.items()}
    for code, s in packs():
        for k, v in s.items():
            if k in en and isinstance(en[k], str): assert set(re.findall(r"\{\w+\}", en[k])) == set(re.findall(r"\{\w+\}", v)), (code, k)

def test_tab_labels_fit():
    for code, s in packs():
        long = {k: v for k, v in s.items() if k.startswith("nav.") and len(v) > TAB_MAX}
        assert not long, (code, long)

def test_app_config_serves_each_pack(client, admin):
    assert client.put("/admin/config/base", headers=admin, json={"features": {"languagePacks": True}}).status_code == 200   # R100: other languages only once an admin turns languagePacks on (CE 2 Dec)
    from app.config_resolver import ALL_LANGS; assert client.put("/admin/languages", headers=admin, json={"available": ALL_LANGS, "default": "en"}).status_code == 200      # each language has its own switch, OFF by default (owner, 13 Dec)
    for code, s in packs():
        cfg = client.get(f"/app-config?lang={code}").json()["languages"]
        served = cfg["strings"]; k = next(iter(s))
        assert k in served and served[k].strip(), (code, k)
