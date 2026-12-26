"""The live engines of 26 Dec (engines27.py, live_page.py): all OFF, a line for each, admin values with limits, the locked page, RAJI's words and the phone's copy of the list."""
import json, re
from pathlib import Path
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app import engines27 as E, live_page as L, rji_chat as C, user_app as UA
from app.config_resolver import BASE
from app.feature_center import USER_OFF
from app.feature_registry import META

ROOT = Path(__file__).resolve().parents[2]
JS = b"".join(v for n, v in L.FILES.items() if n.endswith(".js")).decode()
web = FastAPI(); web.include_router(L.router); web = TestClient(web)


def test_every_switch_is_off_known_and_can_be_put_away():
    lines = json.loads((ROOT / "backend/app/data/switch_lines.json").read_text())
    assert len(E.NEW_KEYS) == len(set(E.NEW_KEYS)) == len({e[1] for e in E.ENGINES})
    for k, _id, module, kind, needs, name, line in E.ENGINES:
        assert BASE["features"][k] is False and META[k][1] == "LoopVib15" and k in USER_OFF and all(d in META for d in needs), k
        assert 3 <= len(name) <= 40 and 10 <= len(line) <= 140 and lines[k] == {"name": name, "line": line}, k
        assert not re.search(r"engine|\bai\b|model|algorithm", (name + line).lower()), k


def test_admin_values_have_limits_and_are_controls_of_the_page():
    have = {s["path"]: s for s in UA.SETTINGS}; js = JS; names = [o[1] for o in E.OPTIONS]; assert len(names) == len(set(names))
    for k, s, ctrl, label, kind, default, help, more, by in E.OPTIONS:
        r = have["defaults.social." + s]; assert k in E.NEW_KEYS and r["enforced"] and r["type"] == kind and BASE["defaults"]["social"][s] == default
        row = next(l for l in js.splitlines() if l.startswith(f"E('{E.BY_KEY[k]['id']}'")); assert f"('{ctrl}'," in row, (k, ctrl)
        if kind == "int": assert more["min"] <= default <= more["max"] and by > 0
        if kind == "enum": assert default in more["options"] and all(f"'{o}'" in row for o in more["options"]), k
    assert have["defaults.social.liveClipSecs"]["max"] == 10


def test_the_page_is_locked_and_serves_only_its_own_files():
    for k, i, *_ in E.ENGINES:
        r = web.get("/live-engine", params={"k": k}); assert r.status_code == 200 and f'"k":"{i}"' in r.text and f"E('{i}'" in "".join(web.get("/" + f).text for f in re.findall(r'src="(live-engine/[^"]+)"', r.text)) and "__" not in re.sub(r"live-engine/\w+/", "", r.text)
    rules = r.headers["content-security-policy"]; assert "default-src 'none'" in rules and "form-action 'none'" in rules and "frame-ancestors" in rules and "unsafe-eval" not in rules and "script-src 'self';" in rules
    assert web.get("/live-engine", params={"k": "nothing"}).status_code == 404
    for f in re.findall(r'(?:src|href)="(live-engine/[^"]+)"', r.text): g = web.get("/" + f); assert g.status_code == 200 and "immutable" in g.headers["cache-control"], f
    assert web.get(f"/live-engine/{L.MARK}/a/p_me.webp").status_code == 404 and web.get(f"/live-engine/{L.MARK}/..%2f..%2fconfig.py").status_code == 404 and web.get("/live-engine/old/core.js").status_code == 404
    js = JS; assert not re.search(r"https?://(?!www\.w3\.org)|XMLHttpRequest|WebSocket|sendBeacon|localStorage", js)


def test_the_parts_stand_in_their_order_and_the_moving_people_get_their_numbers(monkeypatch):
    assert all(m.__name__.rsplit(".", 1)[-1] == n for n, m in E._PARTS.items()) and set(E._PARTS) == set(L.PARTS)
    r = web.get("/live-engine", params={"k": "avatarMove"}).text; assert r.index("fit.js") < r.index("g_move.js") and "fit.js" not in web.get("/live-engine", params={"k": "festivalScene"}).text
    fit = L.FILES["fit.js"].decode(); assert "export " not in fit and "return{BONES," in fit and "MOVES" in fit.rsplit("return{", 1)[1]
    head = L.FILES["head.js"].decode(); assert r.index("fit.js") < r.index("head.js") < r.index("g_move.js") and "export " not in head and head.endswith("HEAD};})();") and "headMesh" in head and "poseHead" in head
    assert dict((e[0], e[4]) for e in E.ENGINES)["avatarMove"] == ["avatarMaker", "avatarPeople"]      # what GET /me/avatar-maker/moves asks for; the app's row asks the same (Engines.tsx)
    from app import avatar_maker; who = {"bangs"}; monkeypatch.setattr(avatar_maker, "approved", lambda db: who)
    b = web.get(f"/live-engine/{L.MARK}/p/bangs.bin"); assert b.status_code == 200 and b.headers["content-encoding"] == "gzip" and b.content[:4] == b"LVB1"      # opened by the browser itself
    for bad in (f"{L.MARK}/p/turban.bin", f"{L.MARK}/p/nobody.bin", f"{L.MARK}/p/..%2fcore.js", f"{L.MARK}/p/..%2f..%2f..%2fconfig.bin", "old/p/bangs.bin"): assert web.get("/live-engine/" + bad).status_code == 404, bad      # one nobody approved, a name we don't have, a path


def test_raji_opens_each_only_while_it_is_on():
    assert set(E.WORDS) == set(E.NEW_KEYS) - set(E.IN_PLACE)
    for k, words in E.WORDS.items():
        for w in words:
            assert C.NAV[w][0] == "Engines" and C.NAV[w][2] == k, w
        off = C.take_me("open " + words[0], lambda _k: False); on = C.take_me("open " + words[0], lambda _k: True)
        assert not (off or {}).get("route") == "Engines" and on["route"] == "Engines" and on["params"] == {"kind": k}, k


def test_the_phone_has_the_same_list():
    ts = (ROOT / "mobile/src/lib/liveEngines.data.ts").read_text(); d = json.loads(re.search(r"LIVE = (\{.*?\n\}) as const;", ts, re.S).group(1)); assert list(d) == E.NEW_KEYS
    for k, i, *_ in E.ENGINES: assert d[k]["id"] == i and [(o["s"], o["c"], o["t"], o["def"]) for o in d[k]["own"]] == [(o[1], o[2], o[4], o[5]) for o in E.OPTIONS if o[0] == k]
    page = (ROOT / "mobile/src/screens/Engines.tsx").read_text() + "".join(p.read_text() for p in sorted((ROOT / "mobile/src/components/engines/live27").glob("*.tsx"))); gate = (ROOT / "mobile/src/lib/sectionSwitches.ts").read_text()
    for k in E.NEW_KEYS:
        if k not in E.IN_PLACE: assert (f"live('{k}'" in page or f"key: '{k}'" in page) and k in gate, k


def test_the_admin_page_lists_them_and_they_run_three_ways():
    adm = (ROOT / "admin/src/engineListLive.ts").read_text(); rows = [json.loads(l.strip().rstrip(",];")) for l in adm.splitlines() if l.startswith("    {")]
    assert [(r["k"], r["needs"], r["own"]) for r in rows] == [(e[0], e[4], [o[1] for o in E.OPTIONS if o[0] == e[0]]) for e in E.ENGINES]
    have = {s["path"]: s for s in UA.SETTINGS}
    for k in ("enginesSave", "enginesStill"): assert set(E.NEW_KEYS) < set(have["defaults.social." + k]["options"])


def test_an_engine_with_real_facts_draws_nothing_without_them():
    js = L.FILES["real.js"].decode(); ids = json.loads(re.search(r"const REAL=(\[.*?\]);", js)[1].replace("'", '"')); assert ids == re.findall(r"^E\('(\w+)'", js, re.M)
    assert "if(REAL.includes(e.id)&&!LV.data)return;" in L.FILES["host.js"].decode()
    for n in L.PARTS:      # every engine of a part either shows facts (REAL, with its check in REALLY) or stands in WORDS_ONLY / takes a photo
        g = L.FILES[f"g_{n}.js"].decode(); real = re.findall(r"^REAL\.push\('(\w+)'\);", g, re.M); assert all(re.search(rf"^REALLY\.{i}=", g, re.M) for i in real), n
        free = (ROOT / f"mobile/src/lib/live27/{n}.ts").read_text(); assert all(e[1] in real or f"'{e[0]}'" in free or f"{e[0]}:" in free for e in E._PARTS[n].ENGINES), n
    for made_up in ("Riya, laughing", "'MAA'", "14F", "Arjun", "Full of talk"): assert made_up not in js, made_up


def test_only_the_voice_flyer_may_ask_for_the_microphone():
    for k in E.NEW_KEYS:
        h = web.get("/live-engine", params={"k": k}).headers["permissions-policy"]; assert ("microphone=(self)" in h) == (k == "voiceFlyer") and "camera=()" in h
    assert "MediaRecorder" not in L.FILES["g_crowd.js"].decode()
