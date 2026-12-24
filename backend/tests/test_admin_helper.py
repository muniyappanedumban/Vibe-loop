"""Owner, 24 Dec 2026: staff find a page, switch or setting by saying what they want, without its exact name."""
import pytest
from app import admin_helper as H


def top(q, n=3, **kw): return [r["id"] for _, r in H.rank(q, H.catalogue(), **kw)[:n]]


@pytest.mark.parametrize("q,want", [
    ("remove the 2 step verification for staff", "security.staffMfaRequired"), ("close the app for maintenance", "access.maintenance"), ("people are not getting the sms code", "otp"),
    ("block a bad person", "users"), ("razorpay key", "plugs"), ("dark mode", "appearance"), ("gst rate", "taxSchedule"), ("coupon code create", "coupons"), ("tamil translation", "i18n"),
    ("max file size upload", "limits.fileMaxMB"), ("voice note length", "limits.voiceNoteMaxSec"), ("delete my data requests", "privacy"), ("disappearing messages", "fadeChat"),
    ("ellarukkum notification anuppanum", "announcements"), ("கட்டணம் எங்கே", "paymethods"), ("blue tick", "badges"), ("refnd", "refunds"), ("give money back to a customer", "refunds"), ("panam thirupi kudukkanum", "refunds"), ("send a message to everyone", "announcements"), ("stop the app", "flags"), ("make videos longer", "limits.postVideoMaxSec"), ("change the app logo", "branddesk"), ("app colour change", "appearance"),
    ("where can i stop the otp", "otp"), ("hide last seen", "defaults.hush.lastSeen"),
    ("where to turn off 2 step verification", "security.staffMfaRequired"), ("turn off 2-step verification", "security.twoFactor"), ("block a user", "users"), ("bigger letters for old people", "elderMode")])
def test_everyday_words_find_it(q, want): assert want in top(q)


def test_every_answer_is_real_and_no_words_no_answer():
    c = H.catalogue(); ids = [(r["kind"], r["id"]) for r in c["rows"]]
    assert len(ids) == len(set(ids)) > 2500 and {k for k, _ in ids} == {"page", "switch", "setting"}
    assert top("zzqqxx vvbbnn") == [] and top("how do i") == []


def test_what_staff_taught_comes_first():
    doc = {"right": [{"w": H._phrase("make the thing blue"), "kind": "page", "id": "payouts"}]}
    assert top("the thing blue please make", 1, known=H.taught(doc, H._phrase("the thing blue please make"))) == ["payouts"]


def test_asked_to_turn_off_the_switch_comes_before_its_page():
    c = H.catalogue(); assert H.rank("turn off games", c, want="off")[0][1]["kind"] == "switch" and H.rank("games", c)[0][1]["id"] == "gamesdesk"


def test_a_yes_no_setting_counts_as_a_switch(): assert "access.signupOpen" in top("stop new people joining", want="off")


def test_no_number_or_address_is_kept(): assert H._phrase("ban ravi@x.in 9876543210 today") == sorted(["ban", "today"])


def test_meaning_only_adds():
    c = H.catalogue(); near = [0.0] * len(c["rows"]); i = next(i for i, r in enumerate(c["rows"]) if r["id"] == "payouts"); near[i] = 1.0
    assert "payouts" in top("wage", 3, near=near)


def test_meaning_does_not_shuffle_rows_whose_words_fit():
    c = H.catalogue(); before = top("ads", 1); near = [H.NEAR if r["id"] in ("mkFatigue", "matchMode") else H.FAR for r in c["rows"]]
    assert top("ads", 1, near=near) == before


def test_the_answers_over_http(client, admin):
    r = client.post("/admin/helper/find", json={"q": "turn off games"}, headers=admin); assert r.status_code == 200, r.text
    d = r.json(); assert d["want"] == "off" and d["sure"] and d["items"] and d["meaning"] is False
    s = next(x for x in d["items"] if x["kind"] == "switch"); assert isinstance(s["on"], bool)
    assert client.post("/admin/helper/right", json={"q": "blorb frobnic", "kind": "switch", "id": "nothere"}, headers=admin).status_code == 404
    assert client.post("/admin/helper/right", json={"q": "blorb frobnic", "kind": "page", "id": "payouts"}, headers=admin).json()["kept"] is True
    assert client.post("/admin/helper/find", json={"q": "blorb frobnic"}, headers=admin).json()["items"][0]["id"] == "payouts"
    client.post("/admin/helper/right", json={"q": "glimwark", "kind": "none"}, headers=admin)
    a = client.get("/admin/helper", headers=admin).json(); assert a["learned"] == 1 and "glimwark" in a["missed"]
    assert client.post("/admin/helper/find", json={"q": "games"}).status_code in (401, 403)


def test_the_meaning_is_worked_out_once_and_only_new_rows_again(client, monkeypatch):
    np = pytest.importorskip("numpy"); asked = []
    def fake(url, texts, timeout): asked.extend(texts); return np.array([[len(t) % 7 + 1, sum(map(ord, t)) % 11 + 1, 1] for t in texts], dtype=np.float32)
    monkeypatch.setattr(H, "_embed", fake); monkeypatch.setattr(H, "_have", {}); real = H.catalogue(); cat = {**real, "rows": [dict(r) for r in real["rows"][:40]], "sig": "one"}
    H._work_out("http://x", cat); assert len(asked) == 40
    with H.SessionLocal() as db: assert H._load(db, "one").shape == (40, 3) and H._load(db, "two") is None
    cat["rows"][3]["name"] = "Something new"; cat["sig"] = "two"; asked.clear(); H._work_out("http://x", cat); assert len(asked) == 1
    monkeypatch.setattr(H, "_have", {})
    with H.SessionLocal() as db: assert H._load(db, "two").shape == (40, 3)
