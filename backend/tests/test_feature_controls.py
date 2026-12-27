"""R152: the lists in feature_controls.py against the code itself (no database)."""
import ast, re
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
from fastapi import HTTPException
from app import feature_center as F, feature_controls as C

APP = Path(__file__).resolve().parents[1] / "app"
ASK = {"feature", "on", "setting", "need", "asked_on", "master_on", "_on", "_feature", "_setting", "_f", "f", "may"}

def trees():
    for p in sorted(APP.rglob("*.py")):
        if "alembic" not in p.parts: src = p.read_text(encoding="utf-8"); yield p.name, src, ast.parse(src)

def constants(tree) -> dict:
    out = {}
    for n in tree.body:
        if isinstance(n, ast.Assign):
            for t in n.targets:
                pairs = zip(t.elts, n.value.elts) if isinstance(t, ast.Tuple) and isinstance(n.value, ast.Tuple) else [(t, n.value)]
                for a, b in pairs:
                    if isinstance(b, ast.Tuple) and b.elts: b = b.elts[0]
                    if isinstance(a, ast.Name) and isinstance(b, ast.Constant) and isinstance(b.value, str): out[a.id] = b.value
    return out

def asked_without_a_person() -> tuple[set, set]:
    """(ids, places where the name can't be read from the code)"""
    ids, unread = set(), set(); known = F.ids()
    for name, src, tree in trees():
        const = constants(tree)
        def text(a):
            a = a.value if isinstance(a, ast.Starred) else a
            return a.value if isinstance(a, ast.Constant) else const.get(a.id) if isinstance(a, ast.Name) else None
        staff = {x for fn in tree.body if isinstance(fn, ast.FunctionDef) and any('"/admin/' in ast.unparse(d).replace("'", '"') for d in fn.decorator_list) for x in ast.walk(fn)}
        for c in ast.walk(tree):
            if not isinstance(c, ast.Call) or c in staff: continue      # a staff page only shows whether it is on
            f = getattr(c.func, "id", getattr(c.func, "attr", "")); a = c.args; key = None
            if f in ASK and len(a) > 2 and isinstance(a[1], ast.Constant) and a[1].value is None: key = a[2]
            elif f.endswith("setting") and len(a) == 2 and not any(k.arg in ("user", "u") for k in c.keywords): key = a[1]
            if key is None: continue
            t = text(key)
            if not isinstance(t, str): unread.add(f"{name}:{ast.unparse(key)[:40]}")
            elif (k := t.removeprefix("features.")) in known: ids.add(k)
        for m in re.finditer(r'resolve\(\w+(?:, None)?\)(?:\.get\(|\[)"features"(?:\)|\]|, \{\}\)).{0,12}?"(\w[\w.]+)"', src):
            if m[1] in known: ids.add(m[1])
    return {k for k in ids if not F.essential(k)}, unread

def test_nothing_the_server_asks_for_itself_is_missing():
    ids, _ = asked_without_a_person(); assert ids <= C.NOBODY, sorted(ids - C.NOBODY)
    assert C.NOBODY <= F.ids()

def test_every_push_screen_has_its_add_on():
    """A new add-on push needs a line in SCREENS, or it can't be switched off."""
    known = {*C.SCREENS, "SafeArrival", "SilentCheck", "EmergencyCard"}; missing = set()
    for name, _, tree in trees():
        if not name.startswith("routes_addons"): continue
        for c in ast.walk(tree):
            if isinstance(c, ast.Call) and getattr(c.func, "id", "") in ("push", "push_always", "notify"):
                missing |= {a.value for a in c.args if isinstance(a, ast.Constant) and isinstance(a.value, str) and re.fullmatch(r"[A-Z][a-z]+(?:[A-Z][a-z]+)+|Kudos|Pacts", a.value)} - known
    assert not missing and {*C.SCREENS.values(), *C.CHATS, *C.PUBLIC} <= F.ids()

# names that sound like safety, looked at one by one: each may be closed by a rule
FINE = {"cateringStaff",       # serving staff a caterer adds to a quote, a price line, no safety part (vibeloop5, 28 Dec)
        "rajiScreenShot",      # the screenshot just taken is offered to RAJI on the phone only, nothing read until Ask (vibeloop3, 28 Dec)
        "areaScreens",      # looks only (26 Dec): rings, cards and pictures on the area pages; off, the same pages stand as before, with every help button
        "shopStaffRoles", "bookingReports", "zoneParents", "staffFormFields",      # work of our staff (27 Dec): ready roles, more reports, zones above zones, own questions on forms; none protects a person
        "adsReportPdf",      # the report of a campaign as a PDF (page 99, 26 Dec): numbers of ads, no safety report
        "handySafe", "safeWord", "lookColourSafe", "staffBuild", "studioSafeZone", "rajiScreen", "rivalBlock", "leadConsent",   # vibeloop4 21 Dec: ad ordering between businesses, not a safety block
             # vibeloop10, 17 Dec: showing RAJI one's own screen; OFF = the button isn't there and nothing can be shown. No protection is switched off
        "privateChatMode",   # what two people agreed stays in force with the switch OFF; OFF only means no new chat can be set so (vibeloop1 looked, 16 Dec)
        "siteReport",   # public-site report button (vibeloop9 21 Dec); OFF = no button on the website, in-app reporting stays on; no safety path closed

        "warmClock", "doorClock",   # a food order's minutes and an order's times as a drawn clock; "clock" only contains "lock". No protection is switched off (LoopVib15 looked, 26 Dec)
        "abuseRadar",   # next phase #41: staff report map only; turning it off closes no safety path (vibeloop3 looked, 21 Dec)
        "privateGuard",   # vibeloop9 engine: a hint on the person's own phone before a card or ID number is sent; OFF = no hint, as before. No protection is switched off (vibeloop1 looked, 26 Dec)
        "walkUnlock",   # next phase #24: shop offers on arrival; "unlock" is not a lock or safety control (vibeloop3 looked, 21 Dec)
        "electionSafe",   # next phase #54: calms political ads; off = ads as today, no safety path closed (vibeloop3 looked, 21 Dec)
        "deletedPosts",   # a list to put one's own deleted post back; OFF, a deleted post stays hidden and what was promised to go for good still goes (vibeloop5, 16 Dec)
        "replyPrivately",   # answers a group message in a chat of two; off = no such button, nothing becomes less private
        "travelEmergency",   # a new page of help numbers and nearby hospitals; OFF, it still says to call 112. No protection is switched off
        "staffGoogleSignIn",   # one more way in for staff; off, they sign in with the password as before. The second step is asked either way
        "magicErase",   # takes things out of a photo, not data
        "webSealOpenApp", "forgotPassword",   # vl5 audit #31: OFF = no self-service reset, as before (support resets); no protection is switched off
        "supportAgeRules",   # vl5: auto-handling of old support tickets; OFF = staff handle them by hand, as before
        "consentHistory",   # vibeloop8 UX lane 2: the Consents page also lists past versions with dates; OFF = only the latest shows, as before. No consent is changed
        "atoAdminUnlock",   # vibeloop10, 13 Dec: a staff-only tool ("lock" only). Off = a paused account opens by itself after 15 minutes, as before; no protection is switched off
        "sealedSender",   # vibeloop7 L1514: an extra privacy layer on top of sealed chats; OFF only means the server sees the sender again, as today
        "landingLogin", "privateShareLinks", "adultBlock",   # adultBlock: R193 18+ filter, admin-set (vibeloop8 at the fold)
          # vibeloop8 at the fold, 12 Dec: the website's sign-in button (admin-only, like the sign-in methods); a share-by-link feature ("priv" only; off = links refused)
        "passwordLogin", "codeLogin", "smsCodeLogin", "emailCodeLogin",   # sign-in method switches are admin-only by design (vibeloop1): the word scan sees "login"/"password"
        "greenScreen", "sealedViewOnce",   # bg vibeloop9, 6 Dec: a video effect ("screen" only); view-once in an encrypted chat (off = the option is refused)
        "addons.glow.timeLockPolls", "adworks.audienceReport", "adsDayReports", "adworks.trustedSeal", "callScreenShare", "reportFiles", "resumeScreen", "sealsGlow", "sealsHush", "supportReportFile", "transparencyReport", "trustVault", "vibeSafe"}      # vibeSafe: the scam-help page (EM-14-019, OFF), information only

def test_what_sounds_like_safety_is_essential_or_was_looked_at():
    word = re.compile(r"safe|secur|priv|protect|lock|report|vault|consent|duress|emerg|abuse|scam|spam|appeal|moderat|staff|erase|delet|login|session|password|parent|seal|screen|block", re.I)
    assert {k for k in F.ids() if not F.essential(k) and word.search(k)} <= FINE

def guard(monkeypatch, key, new, old=None):
    from app import settings_guard as G
    asked = []; monkeypatch.setattr(G, "money_key", lambda *a: asked.append(a[2])); monkeypatch.setattr(G, "protect_key", lambda *a: None)
    F._guard(None, None, key, old, new); return asked

def test_the_guard(monkeypatch):
    for r in ({"minAge": 18}, {"audience": {"creators": False}}, {"status": "testing"}, {"plans": {"free": False}}):
        with pytest.raises(HTTPException): guard(monkeypatch, "adsOutcomeBilling", r)
    assert guard(monkeypatch, "adsOutcomeBilling", {"enabled": False}) == [] and guard(monkeypatch, "relatedPosts", {"minAge": 18}) == []
    assert guard(monkeypatch, "store", {"functions": {"sell": True}}) == ["store"] == guard(monkeypatch, "store", {"limits": {"free": 5}})
    with pytest.raises(HTTPException): guard(monkeypatch, "hiddenVault", {"enabled": False})

def test_use_and_notifications(monkeypatch):
    K, rules, muted = "addons.hush.pacts", {}, []
    monkeypatch.setattr(F, "rules_of", lambda db: rules); monkeypatch.setattr(F, "_layout", lambda db, uid: {"muted": muted}); monkeypatch.setattr("app.realtime.feature", lambda *a: True)
    u, d = NS(id="x"), {"route": "Pacts", "params": {}}
    assert F.usable(None, K, "group") and not F.silent(None, u, d)
    rules[K] = {"use": {"group": False}, "notifications": False}
    assert not F.usable(None, K, "group") and F.usable(None, K, "private") and F.silent(None, u, d)
    assert not F.silent(None, u, {**d, "must": True}) and not F.silent(None, u, {"route": "SafeArrival"}) and not F.silent(None, u, None)
    rules.clear(); muted.append(K); assert F.silent(None, u, d)
    assert C.controls(K) == ["use.private", "use.group", "notifications"] and C.controls("relatedPosts") == [] and C.controls("addons.hush.safeArrival") == []

def test_what_must_arrive_is_marked(monkeypatch):
    from app import push as P, routes_addons as R
    sent = []; monkeypatch.setattr(P, "queue", lambda *a, **k: sent.append(a[4]))
    R.push("x", "t", "b", "OfficeHours"); R.push_always("x", "t", "b", "OfficeHours", {"id": "1"})
    assert [d.get("must") for d in sent] == [None, True]

def test_a_chat_route_asks_its_own_switch_first_and_only_that():
    """conv_for closes one kind of chat for the add-on that was asked last. A route that only deletes isn't limited."""
    known, bad, seen = F.addons(), [], 0
    for name, _, tree in trees():
        if not name.startswith("routes_addons"): continue
        const = constants(tree); fn = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        def walk(n, done=()):
            for c in sorted((x for x in ast.walk(n) if isinstance(x, ast.Call)), key=lambda x: (x.lineno, x.col_offset)):
                f = getattr(c.func, "id", "")
                if f in ("need", "on") and len(c.args) > 2:
                    a = c.args[2].value if isinstance(c.args[2], ast.Starred) else c.args[2]; k = a.value if isinstance(a, ast.Constant) else const.get(getattr(a, "id", ""))
                    if k in known: yield k
                elif f == "conv_for": yield "CHAT"
                if f in fn and f not in done and len(done) < 4: yield from walk(fn[f], (*done, f))
        for n in fn.values():
            how = {getattr(d.func, "attr", "") for d in n.decorator_list if isinstance(d, ast.Call)} & {"get", "post", "put", "patch"}
            if not how: continue
            ev = list(walk(n))
            if "CHAT" in ev:
                seen += 1
                if len(set(ev[:ev.index("CHAT")])) != 1: bad.append((name, n.name, ev[:4]))
    assert seen > 90 and not bad, bad
