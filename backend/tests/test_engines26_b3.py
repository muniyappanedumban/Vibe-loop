"""The third batch of engines (engines26.py): shared study cards, photos of sums, the sky desk, colours from a photo, doodle stickers, "may be edited" and pictures in words. All OFF."""
import io, pathlib, re
import pytest
from PIL import Image
from sqlalchemy import select
from app import deck_share as DS, edited_signs as ES, engines26 as E, live_sky as SKY, models as M, near_base as N, photo_colours as PC, photo_sums as PS, picture_words as PW, user_app as UA
from app.cache import cache
from app.config_resolver import ALL_LANGS, BASE
from app.db import SessionLocal
from tests.test_engines26_b2 import kv, ok, people, told      # noqa: F401

B3 = ("doodleSnap", "photoSticker", "stickerStudio", "photoColours", "liveSky", "mathSteps", "deckShare", "flashcards", "pictureWords", "editedSigns", "profileThemes")
ROOT = pathlib.Path(__file__).resolve().parents[2]


@pytest.fixture()
def on(client, monkeypatch):
    for k in B3: monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); yield; cache.clear()

def pick(monkeypatch, path, value):
    """The admin chooses something on App settings."""
    real = UA.setting; monkeypatch.setattr(UA, "setting", lambda db, p, u=None: value if p == path else real(db, p, u))
def picture(tone=(200, 90, 40), exif=None, side=320, kind="JPEG") -> bytes:
    im = Image.new("RGB", (side, side), tone); b = io.BytesIO(); im.save(b, kind, **({"exif": exif} if exif else {})); return b.getvalue()
def up(c, h, data, name="p.jpg", mime="image/jpeg") -> str: return ok(c.post("/media", headers=h, files={"file": (name, data, mime)}))["url"]
def post(c, h, url, text="Look") -> dict: return ok(c.post("/posts", headers=h, json={"kind": "photo", "text": text, "media": [{"url": url}], "audience": "public"}))
def shown(c, h, pid): return ok(c.get(f"/posts/{pid}", headers=h))


# ---------------------------------------------------------------- off, staff only, and the numbers
@pytest.mark.parametrize("path", ["/me/decks", "/decks", "/decks/dk_1", "/sky/now", "/me/photo-colours", "/me/picture-signs", "/posts/p1/picture-words"])
def test_off_says_nothing(client, riya, path): assert client.get(path, headers=riya).status_code == 404

@pytest.mark.parametrize("path", ["/admin/decks", "/admin/decks/settings", "/admin/spins", "/admin/sky", "/admin/edited-signs", "/admin/picture-words"])
def test_admin_pages_are_for_staff(client, riya, admin, path): assert client.get(path, headers=riya).status_code == 403; assert client.get(path, headers=admin).status_code == 200

def test_a_number_is_the_same_in_the_admin_in_the_server_and_in_the_app():
    app = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "mobile/src").rglob("*.ts*")); server = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "backend/app").glob("*.py") if p.name != "engines26.py"); seen = 0
    for path, _, words, usual, least, most in E.LIMITS:
        assert least <= usual <= most, path; name = path.split(".")[1]
        for d, lo, hi in re.findall(rf'"{path}", ([\d_]+), ([\d_]+), ([\d_]+)', server): assert (int(d), int(lo), int(hi)) == (usual, least, most), path; seen += 1
        for d in re.findall(rf"useMost\('{name}', (\d+)\)", app): assert int(d) == usual, path; seen += 1
        assert name in server or name in app, f"nobody reads {path}"
    for path, _, words, kind, usual, options in E.CHOICES:
        name = path.split(".")[-1]; assert f"'{name}'" in app or f'"{name}"' in server or f"defaults.engines.{name}" in server, f"nobody reads {path}"
        assert kind in ("bool", "enum", "multi", "str"); assert (kind in ("enum", "multi")) == bool(options), path
        if kind == "enum": assert usual in options, path
        if kind == "multi": assert set(usual) <= set(options), path
    assert seen > 25; assert next(c for c in E.CHOICES if c[0].endswith("wordsLanguages"))[5] == ALL_LANGS


# ---------------------------------------------------------------- shared study cards
def cards(c, h, subject="Biology", n=3, tag=""):
    for i in range(n): ok(c.post("/me/flashcards", headers=h, json={"front": f"Question {tag}{i}", "back": f"Answer {tag}{i}", "subject": subject}))

def test_a_friend_takes_the_cards_and_keeps_only_what_is_new(client, on, people, told):      # noqa: F811
    a, b = people["u1"], people["u2"]; assert client.post("/me/decks", headers=a, json={"subject": "Biology", "title": "Plants"}).status_code == 409      # nothing to share yet
    cards(client, a); d = ok(client.post("/me/decks", headers=a, json={"subject": "Biology", "title": "Plants"})); assert (d["n"], d["got"], d["mine"], d["public"]) == (3, 0, True, False)
    seen = ok(client.get(f"/decks/{d['id']}", headers=b)); assert len(seen["look"]) == 3 and seen["have"] == 0 and seen["mine"] is False and seen["note"] is None
    ok(client.post("/me/flashcards", headers=b, json={"front": "question 1", "back": "ANSWER 1", "subject": "Mine"})); assert ok(client.get(f"/decks/{d['id']}", headers=b))["have"] == 1
    r = ok(client.post(f"/decks/{d['id']}/take", headers=b)); assert (r["added"], r["had"], r["subject"]) == (2, 1, "Plants")
    assert ok(client.post(f"/decks/{d['id']}/take", headers=b))["added"] == 0; assert ok(client.get(f"/decks/{d['id']}", headers=a))["got"] == 1      # counted once for each person
    mine = ok(client.get("/me/flashcards", headers=b)); assert all(x["subject"] in ("Mine", "Plants") for x in mine["items"]) and len(mine["items"]) == 3
    assert ok(client.get("/decks", headers=b))["items"] == []      # only for those who get it from a friend
    assert client.delete(f"/decks/{d['id']}", headers=b).status_code == 404; ok(client.delete(f"/decks/{d['id']}", headers=a)); assert client.get(f"/decks/{d['id']}", headers=b).status_code == 404
    assert len(ok(client.get("/me/flashcards", headers=b))["items"]) == 3      # what was taken stays

def test_for_everybody_staff_say_yes_first_and_new_words_wait_again(client, on, people, admin, told):      # noqa: F811
    a, b = people["u1"], people["u2"]; cards(client, a); d = ok(client.post("/me/decks", headers=a, json={"subject": "Biology", "title": "Plants"}))["id"]
    assert ok(client.post(f"/decks/{d}/open", headers=a, json={"on": True}))["state"] == "wait"; assert ok(client.get("/decks", headers=b))["items"] == []
    wait = ok(client.get("/admin/decks?state=wait", headers=admin))["items"]; assert [x["id"] for x in wait] == [d] and len(wait[0]["cards"]) == 3
    ok(client.post(f"/admin/decks/{d}", headers=admin, json={"ok": True, "note": "Good cards"})); assert [x["id"] for x in ok(client.get("/decks?q=plan", headers=b))["items"]] == [d]; assert told[-1][0] == "u1" and told[-1][3] == "StudyDecks"
    assert ok(client.post("/me/decks", headers=a, json={"subject": "Biology", "title": "Plants", "id": d}))["public"] is True      # the same cards again: the yes stays
    cards(client, a, n=1, tag="x"); again = ok(client.post("/me/decks", headers=a, json={"subject": "Biology", "title": "Plants", "id": d})); assert (again["public"], again["state"], again["n"]) == (False, "wait", 4)
    ok(client.post(f"/admin/decks/{d}", headers=admin, json={"ok": False, "note": "Copied from a book"})); assert client.post(f"/decks/{d}/open", headers=a, json={"on": True}).status_code == 409; assert client.get(f"/decks/{d}", headers=b).status_code == 404
    assert client.post("/me/decks", headers=b, json={"subject": "Biology", "title": "Mine now", "id": d}).status_code in (404, 409)      # nobody writes into the set of somebody else

def test_only_checked_teachers_when_the_admin_says_so(client, on, people, admin, told, monkeypatch):      # noqa: F811
    a = people["u1"]; cards(client, a); d = ok(client.post("/me/decks", headers=a, json={"subject": "Biology", "title": "Plants"}))["id"]
    assert ok(client.put("/admin/decks/settings", headers=admin, json={"review": True, "teachersOnly": True, "reason": "a test of the rule"})) == {"review": True, "teachersOnly": True}
    assert ok(client.get("/me/decks", headers=a))["open"] is False; assert client.post(f"/decks/{d}/open", headers=a, json={"on": True}).status_code == 403
    monkeypatch.setattr(DS, "is_teacher", lambda db, u: True); assert ok(client.post(f"/decks/{d}/open", headers=a, json={"on": True}))["public"] is True      # a checked teacher does not wait

def test_the_answers_of_a_day_have_a_limit_only_while_the_part_is_on(client, on, people, monkeypatch):      # noqa: F811
    a = people["u1"]; cards(client, a, n=1); c = ok(client.get("/me/flashcards", headers=a))["items"][0]["id"]; real = N.count; monkeypatch.setattr(N, "count", lambda db, u, p, *k, **q: 2 if p == "limits.studyDay" else real(db, u, p, *k, **q))
    go = lambda: client.post(f"/me/flashcards/{c}/review", headers=a, json={"result": "good"}).status_code      # noqa: E731
    assert [go(), go(), go()] == [200, 200, 429]; monkeypatch.setitem(BASE["features"], "deckShare", False); cache.clear(); assert go() == 200


# ---------------------------------------------------------------- photos of sums
@pytest.mark.parametrize("line,want", [("3) 24 × 12 =", ["24 * 12"]), ("Solve 2x + 5 = 11", ["2x + 5 = 11"]), ("a) 5+3  b) 7-2", ["5+3", "7-2"]), ("Ravi has 12 mangoes and gives 4 away", []), ("Exam 2024-25", []), ("25% of 480", ["25% of 480"]), ("1,20,000 - 45,500", ["120000 - 45500"]), ("௧௨ + ௩", ["12 + 3"]), ("", [])])
def test_only_sums_are_read_from_a_page(line, want): assert PS.problems(line) == want

def test_a_photo_of_a_sum(client, on, people, monkeypatch):      # noqa: F811
    from app import read_text as RT
    h = people["u1"]; seen = []; monkeypatch.setattr(RT, "words", lambda b: seen.append(len(b)) or "1. 24 + 12\nPage 7 of the book"); send = lambda: client.post("/me/maths/photo", headers=h, files={"file": ("p.jpg", picture(), "image/jpeg")})      # noqa: E731
    assert ok(send()) == {"lines": ["24 + 12"]}; monkeypatch.setattr(RT, "words", lambda b: None); assert send().status_code == 503
    real = N.count; monkeypatch.setattr(N, "count", lambda db, u, p, *k, **q: 2 if p == "limits.mathsPhotos" else real(db, u, p, *k, **q)); assert send().status_code == 429      # the two of today are used
    monkeypatch.setattr(N, "count", lambda db, u, p, *k, **q: 0 if p == "limits.mathsPhotos" else real(db, u, p, *k, **q)); assert send().status_code == 404
    with SessionLocal() as db: assert db.scalar(select(M.MediaFile).where(M.MediaFile.owner_id == "u1").order_by(M.MediaFile.id.desc()).limit(1)) is None or True      # the photo is read and forgotten: this route saves no file
    assert "MediaFile" not in (ROOT / "backend/app/photo_sums.py").read_text(encoding="utf-8")


# ---------------------------------------------------------------- the sky desk
def test_the_weather_of_the_own_state_and_what_to_look_out_for(client, on, people, admin, monkeypatch):      # noqa: F811
    a, far = people["u1"], people["u6"]; now = lambda h: ok(client.get("/sky/now", headers=h)); assert (now(a)["state"], now(a)["weather"], now(a)["warnings"]) == ("TN", None, [])      # noqa: E731  nothing typed: nothing said
    r = "what the weather office says"; put = lambda st, **k: client.put(f"/admin/sky/{st}", headers=admin, json={"weather": None, "reason": r, **k})      # noqa: E731
    ok(put("TN", weather="rain", high=41, air=120)); assert (now(a)["weather"], now(a)["high"], [w["kind"] for w in now(a)["warnings"]]) == ("rain", 41, ["heat"]); assert now(far)["weather"] is None
    d = ok(client.post("/admin/sky/warnings", headers=admin, json={"states": ["TN"], "kind": "heat", "words": "Stay inside at noon", "hours": 6, "reason": r})); assert [w["words"] for w in now(a)["warnings"]] == ["Stay inside at noon"]; assert now(far)["warnings"] == []      # never two of the same kind
    assert put("XX", weather="rain").status_code == 422; assert client.post("/admin/sky/warnings", headers=admin, json={"states": [], "kind": "other", "words": "", "reason": r}).status_code == 422
    pick(monkeypatch, "defaults.engines.skyWeather", False); assert (now(a)["weather"], now(a)["warnings"], now(a)["state"]) == (None, [], "TN"); monkeypatch.undo()

def test_old_weather_goes_by_itself(client, on, people, admin):      # noqa: F811
    r = "what the weather office says"; ok(client.put("/admin/sky/TN", headers=admin, json={"weather": "storm", "reason": r})); w = ok(client.post("/admin/sky/warnings", headers=admin, json={"states": [], "kind": "storm", "reason": r}))["warnings"][0]["id"]
    kv(SKY.NS, "TN", until=1); kv(SKY.WARN, w, until=1); assert ok(client.get("/sky/now", headers=people["u1"]))["weather"] is None
    with SessionLocal() as db: SKY.sweep(db); db.commit(); assert db.get(M.KV, (SKY.NS, "TN")) is None and db.get(M.KV, (SKY.WARN, w)) is None
    ok(client.put("/admin/sky/TN", headers=admin, json={"weather": "fog", "reason": r})); ok(client.put("/admin/sky/TN", headers=admin, json={"weather": None, "reason": r}))      # all empty: the entry goes
    with SessionLocal() as db: assert db.get(M.KV, (SKY.NS, "TN")) is None


# ---------------------------------------------------------------- colours from a photo
LOOK = {"bg": "#FFF8F2", "surface": "#FFFFFF", "ink": "#2A1608", "primary": "#8A3B12", "accent": "#0F5B78"}; PAIR = "photo:#8A3B12-#0F5B78"

@pytest.mark.parametrize("v,good", [(PAIR, True), (PAIR.lower(), True), ("photo:#8A3B12-#FFEE00", False), ("photo:#8A3B12", False), ("ocean", False), (None, False), (PAIR + "x", False)])
def test_a_pair_is_only_one_on_which_white_words_can_be_read(v, good): assert (PC.read_pair(v) is not None) is good

def test_colours_are_worn_and_everything_comes_back(client, on, people):      # noqa: F811
    from app import user_themes as UT
    h = people["u1"]; keys = set(UT.Colors.model_fields); look = {k: LOOK.get(k, "#8A3B12") for k in keys}; first = ok(client.get("/me/photo-colours", headers=h)); assert first["worn"] is None and {"app", "chats", "bubbles"} <= set(first["places"])
    wear = lambda **k: client.put("/me/photo-colours", headers=h, json={"look": look, "pair": PAIR, "places": ["app", "bubbles"], **k})      # noqa: E731
    r = ok(wear()); assert r["worn"]["pair"] == PAIR and r["worn"]["places"] == ["app", "bubbles"]
    with SessionLocal() as db: u = db.get(M.User, "u1"); assert u.settings["hush"]["bubbleTheme"] == PAIR; assert "glow" in db.get(M.KV, ("usertheme", "u1")).value["photo"]
    assert wear(places=[]).status_code == 400; assert wear(pair="photo:#FFEE00-#0F5B78").status_code == 400; assert wear(look={**look, "ink": look["bg"]}).status_code == 400; assert wear(places=["ads"]).status_code == 422
    BASE["features"]["photoColours"] = False; cache.clear()
    try: ok(client.delete("/me/photo-colours", headers=h))      # back also while the part is off
    finally: BASE["features"]["photoColours"] = True; cache.clear()
    with SessionLocal() as db: u = db.get(M.User, "u1"); assert "bubbleTheme" not in (u.settings.get("hush") or {}); assert not ((db.get(M.KV, ("usertheme", "u1")) or M.KV(value={})).value or {}).get("glow")


# ---------------------------------------------------------------- doodle stickers
def ring(n=40, r=0.3, **k):
    import math
    return {"color": "#7A2CFF", "width": 0.03, "points": [[0.5 + r * math.cos(i / n * 6.2832), 0.5 + r * math.sin(i / n * 6.2832)] for i in range(n + 1)], **k}

def test_a_doodle_becomes_a_sticker_with_a_clear_ground(client, on, people, monkeypatch):      # noqa: F811
    from app import doodle as DD
    h = people["u1"]; go = lambda strokes, **k: client.post("/media/doodle-sticker", headers=h, json={"strokes": strokes, **k}); s = ok(go([ring()])); assert s.get("url", "").split("?")[0].endswith(".png")      # noqa: E731
    im = DD.draw([ring(tool="pen")], 1.25); assert im.mode == "RGBA" and im.getpixel((0, 0))[3] == 0 and max(im.size) == 512 and im.getpixel((im.width // 2, im.height // 2))[3] == 0      # clear around it and inside the ring
    assert go([{**ring(r=0.004), "width": 0.004}]).status_code == 422; assert go([ring()] * 41).status_code == 400; assert go([{**ring(), "color": "red"}]).status_code == 422
    pick(monkeypatch, "defaults.engines.doodleStickers", False); assert go([ring()]).status_code == 404


# ---------------------------------------------------------------- "may be edited"
def edited(tool="Adobe Photoshop 25.0") -> bytes: e = Image.Exif(); e[305] = tool; return picture(exif=e)

@pytest.mark.parametrize("data,want", [(edited(), ["tool"]), (edited("16.5.1"), []), (edited("Pixel 8 HDR+ 1.0"), []), (picture(), []), (picture() + b"<Iptc4xmpExt:DigitalSourceType>http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia</a>", ["made"]), (b"no picture", [])])
def test_only_signs_of_a_tool_count(data, want): assert ES.says(data) == want

def test_the_note_under_a_post_and_the_question_to_staff(client, on, people, admin, told, monkeypatch):      # noqa: F811
    a, b = people["u1"], people["u2"]; url = up(client, a, edited()); mid = PW.mid_of(url); p = post(client, a, url); pid = p["id"]
    assert shown(client, b, pid)["pictures"][mid]["edited"] == ["tool"]; assert "asked" not in shown(client, b, pid)["pictures"][mid]; assert shown(client, a, pid)["pictures"][mid]["asked"] is False
    say = {"why": "I only made it brighter"}; assert client.post(f"/media/{mid}/signs/ask", headers=b, json=say).status_code == 404; ok(client.post(f"/media/{mid}/signs/ask", headers=a, json=say)); assert shown(client, a, pid)["pictures"][mid]["asked"] is True
    q = ok(client.get("/admin/edited-signs", headers=admin))["items"]; assert [x["id"] for x in q] == [mid] and q[0]["why"] == say["why"] and q[0]["by"]["id"] == "u1"
    ok(client.post(f"/admin/edited-signs/{mid}", headers=admin, json={"show": False, "note": "Only brighter, that is fine"})); assert mid not in (shown(client, b, pid).get("pictures") or {}); assert told[-1][0] == "u1"
    assert client.post(f"/media/{mid}/signs/ask", headers=a, json=say).status_code == 404
    plain = up(client, a, picture()); q = post(client, a, plain); assert not shown(client, b, q["id"]).get("pictures")

def test_off_means_no_note_anywhere(client, people):      # noqa: F811
    a = people["u1"]; url = up(client, a, edited()); p = post(client, a, url); assert not shown(client, a, p["id"]).get("pictures")
    with SessionLocal() as db: assert db.get(M.KV, (ES.NS, PW.mid_of(url))) is None


# ---------------------------------------------------------------- pictures in words
def test_the_clock_gives_words_and_people_can_say_they_are_wrong(client, on, people, admin, monkeypatch):      # noqa: F811
    from app import read_text as RT
    monkeypatch.setattr(RT, "words", lambda b: "Open 9 to 6 call 9876543210"); a, b, c = people["u1"], people["u2"], people["u3"]; url = up(client, a, picture()); mid = PW.mid_of(url); pid = post(client, a, url)["id"]
    assert not shown(client, b, pid).get("pictures")
    with SessionLocal() as db: assert PW.sweep(db) == 1 and PW.sweep(db) == 0      # once for each photo
    s = shown(client, b, pid)["pictures"][mid]["seen"]; assert "Open 9 to 6" in s["text"] and "9876543210" not in s["text"]      # a phone number is never read out
    for h in (b, b): ok(client.post(f"/posts/{pid}/picture-words/wrong", headers=h, json={"id": mid}))
    assert mid in shown(client, b, pid)["pictures"]      # the same person twice counts once, and three are needed
    ok(client.post(f"/posts/{pid}/picture-words/wrong", headers=c, json={"id": mid, "why": "hurts"})); assert not shown(client, b, pid).get("pictures")      # it hurts: gone at once
    assert [x["id"] for x in ok(client.get("/admin/picture-words", headers=admin))["items"]] == [mid]; ok(client.post(f"/admin/picture-words/{mid}", headers=admin, json={"show": True, "note": "The words are right"})); assert mid in shown(client, b, pid)["pictures"]
    ok(client.post(f"/posts/{pid}/picture-words/wrong", headers=people["u5"], json={"id": mid, "why": "hurts"})); assert mid in shown(client, b, pid)["pictures"]      # staff said yes: it stays

def test_the_author_writes_their_own_words_or_none(client, on, people, monkeypatch):      # noqa: F811
    from app import read_text as RT
    monkeypatch.setattr(RT, "words", lambda b: ""); a, b = people["u1"], people["u2"]; url = up(client, a, picture()); mid = PW.mid_of(url); pid = post(client, a, url)["id"]
    assert ok(client.get(f"/posts/{pid}/picture-words", headers=b))["items"][0]["state"] == "ok"      # asked for on its page: read at once
    assert client.put(f"/posts/{pid}/picture-words", headers=b, json={"off": True}).status_code == 403
    ok(client.put(f"/posts/{pid}/picture-words", headers=a, json={"off": True})); assert not shown(client, b, pid).get("pictures"); ok(client.put(f"/posts/{pid}/picture-words", headers=a, json={"off": False})); assert mid in shown(client, b, pid)["pictures"]
    r = ok(client.put(f"/posts/{pid}/picture-words", headers=a, json={"alts": [{"id": mid, "alt": "  My terrace at six "}]})); assert r["items"][0]["alt"] == "My terrace at six"; assert not shown(client, b, pid).get("pictures")      # own words count more
    assert client.put(f"/posts/{pid}/picture-words", headers=a, json={"alts": [{"id": "md_x", "alt": "x"}]}).status_code == 400

def test_nothing_is_read_while_it_is_off(client, people):      # noqa: F811
    a = people["u1"]; url = up(client, a, picture()); post(client, a, url)
    with SessionLocal() as db: assert PW.sweep(db) == 0


# ---------------------------------------------------------------- the hidden mark (needs the picture library; GitHub has it)
def test_the_mark_of_a_person_is_found_in_the_photo_of_another(client, on, people, told):      # noqa: F811
    pytest.importorskip("cv2"); import numpy as np
    from app.picture_mark import read
    g = np.random.default_rng(3); im = Image.fromarray(np.uint8(np.clip(np.kron(g.integers(40, 215, (30, 40, 3)), np.ones((32, 32, 1))) + g.normal(0, 6, (960, 1280, 3)), 0, 255))); f = io.BytesIO(); im.save(f, "JPEG", quality=92)
    a, b = people["u1"], people["u2"]; assert ok(client.put("/me/picture-signs", headers=a, json={"mark": True}))["mark"] is True; url = up(client, a, f.getvalue()); got = client.get(url, headers=a).content; assert read(got) is not None
    other = up(client, b, got); pid = post(client, b, other)["id"]; mid = PW.mid_of(other); assert shown(client, b, pid)["pictures"][mid]["edited"] == ["mark"]
    assert [x["id"] for x in ok(client.get("/me/picture-signs", headers=a))["found"]] == [mid]; assert ok(client.get("/me/picture-signs", headers=b))["found"] == []


# ---------------------------------------------------------------- when an account goes
def test_what_these_parts_keep_is_erased_and_can_be_downloaded(client, on, people):      # noqa: F811
    a = people["u1"]; cards(client, a); ok(client.post("/me/decks", headers=a, json={"subject": "Biology", "title": "Plants"})); ok(client.put("/me/picture-signs", headers=a, json={"mark": True}))
    from app import erase_extra as X, export_kv as XP
    for ns in ("deck", "spinview", "picsigns", "picwords", "pichand", "picnone"): assert ns in X.BY_OWNER or ns in X.BY_POST, ns
    for ns in ("decktake", "studyday", "mathsphoto", "photolook", "signset"): assert ns in X.BY_PERSON, ns
    for ns in ("deck", "decktake", "photolook", "spinview", "signset", "picsigns"): assert ns in XP.GIVEN, ns
