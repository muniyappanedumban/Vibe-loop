"""RAJI Intelligence tools (owner 13 Dec): one hub, OFF by default, the shared engine, nothing guessed without a model, search keeps visibility rules."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.rji_ai import ENGINES

NOTES = ("We met about the Diwali sale. Ravi will send the price list by Friday. Please call the printer tomorrow at 10am. "
         "Decision: the sale starts on 20 October. Meena must update the banner.")


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("rji", *ENGINES): monkeypatch.setitem(BASE["features"], k, True)

TOOLS = ("rjiTools", "rjiVideoSearch", "rjiMeeting", "rjiDocuments", "rjiDuet")
def _all(monkeypatch):
    for k in TOOLS: monkeypatch.setitem(BASE["features"], k, True)


def test_off_by_default_and_needs_the_main_switch(client, riya, on, monkeypatch):
    assert client.get("/rji/tools", headers=riya).status_code == 404
    assert client.post("/rji/tools/meeting", headers=riya, json={"text": NOTES}).status_code == 404
    assert all(BASE["features"][k] is False for k in TOOLS)
    monkeypatch.setitem(BASE["features"], "rjiTools", True)
    r = client.get("/rji/tools", headers=riya); assert r.status_code == 200, r.text
    items = {x["id"]: x for x in r.json()["items"]}
    assert len(items) == 12 and items["linkCheck"]["opens"] == "MyLinks" and items["meeting"]["on"] is False and items["studio"]["opens"] == "RjiStudio"      # ten tools + Duet + link check (vl9); each new one has its own switch
    assert client.post("/rji/tools/meeting", headers=riya, json={"text": NOTES}).status_code == 404
    assert client.get("/rji/tools/video-search?q=trek", headers=riya).status_code == 404
    monkeypatch.setitem(BASE["features"], "rjiMeeting", True)
    assert client.post("/rji/tools/meeting", headers=riya, json={"text": NOTES}).status_code == 200
    monkeypatch.setitem(BASE["features"], "rji", False)
    assert client.get("/rji/tools", headers=riya).status_code == 404


def test_meeting_and_document_without_a_model_guess_nothing(client, riya, on, monkeypatch):
    _all(monkeypatch)
    m = client.post("/rji/tools/meeting", headers=riya, json={"text": NOTES}).json()
    assert m["available"] is False and m["summary"] is None and "right now" in m["note"] and "model" not in m["note"] and m["stored"] is False
    assert any("call the printer" in a for a in m["actions"]) and all(a in NOTES for a in m["actions"])      # the person's own lines, not reworded
    assert m["times"] and m["times"][0]["dueAt"] > 0
    d = client.post("/rji/tools/document", headers=riya, json={"text": NOTES}).json()
    assert d["summary"] is None and d["words"] == len(NOTES.split()) and d["truncated"] is False
    assert client.post("/rji/tools/document", headers=riya, json={"text": "short"}).status_code == 422


def test_meeting_uses_the_shared_engine_when_a_model_answers(client, riya, on, monkeypatch):
    from app import rji_models
    _all(monkeypatch)
    seen = {}
    def fake(db, u, tier, messages, prefer="auto"): seen["m"] = messages; return {"text": "Sale plan agreed.\nDecisions: starts 20 October", "model": "stub", "source": "server"}
    monkeypatch.setattr(rji_models, "generate", fake)
    m = client.post("/rji/tools/meeting", headers=riya, json={"text": NOTES + " My card is 4111 1111 1111 1111."}).json()
    assert m["available"] is True and m["summary"].startswith("Sale plan") and m["model"] == "stub"
    assert "4111 1111 1111 1111" not in seen["m"][1]["text"]          # masked before any model


def test_research_reads_only_own_notes_and_says_so(client, riya, admin, on, monkeypatch):
    _all(monkeypatch)
    assert client.post("/rji/memory", headers=admin, json={"text": "The saree supplier for the office is Kesar Traders in Pampore"}).status_code == 200
    assert client.post("/rji/memory", headers=riya, json={"text": "My saree supplier is Lakshmi Silks in Kanchipuram"}).status_code == 200
    r = client.post("/rji/tools/research", headers=riya, json={"q": "Who is my saree supplier?"}).json()
    assert r["answer"] is None and "does not browse the web" in r["note"]
    assert [n["text"] for n in r["yourNotes"]] == ["My saree supplier is Lakshmi Silks in Kanchipuram"]      # never another person's notes


def test_video_search_matches_captions_of_videos_only(client, riya, on, monkeypatch):
    _all(monkeypatch)
    with SessionLocal() as db:
        a = db.get(M.User, "usr_admin")
        db.add(M.Post(id="pvid1", author_id=a.id, kind="drop", text="Monsoon trek to Lonavala", media_kind="video", at=M.now_ms()))
        db.add(M.Post(id="ppic1", author_id=a.id, kind="post", text="Monsoon trek photos", media_kind="image", at=M.now_ms()))
        db.add(M.Post(id="phid1", author_id=a.id, kind="drop", text="Monsoon trek hidden", media_kind="video", hidden=True, at=M.now_ms())); db.commit()
    r = client.get("/rji/tools/video-search?q=monsoon trek", headers=riya); assert r.status_code == 200, r.text
    assert [x["id"] for x in r.json()["items"]] == ["pvid1"] and "does not watch" in r.json()["note"]


def test_duet_needs_both_people_and_never_guesses(client, riya, admin, on, monkeypatch):
    _all(monkeypatch)
    with SessionLocal() as db:
        db.add(M.Conv(id="cvduet1", members=["usr_riya", "usr_admin"], group=False)); db.add(M.Conv(id="cvgrp1", members=["usr_riya", "usr_admin", "usr_x"], group=True)); db.commit()
    assert client.put("/rji/duet/cvgrp1", headers=riya, json={"on": True}).status_code == 409
    assert client.put("/rji/duet/nope", headers=riya, json={"on": True}).status_code == 404
    st = client.put("/rji/duet/cvduet1", headers=riya, json={"on": True}).json()
    assert st["you"] is True and st["other"] is False and st["active"] is False
    assert client.post("/rji/duet/cvduet1/ask", headers=riya, json={"q": "Where should we eat tonight?"}).status_code == 409      # one yes is not enough
    assert client.put("/rji/duet/cvduet1", headers=admin, json={"on": True}).json()["active"] is True
    a = client.post("/rji/duet/cvduet1/ask", headers=riya, json={"q": "Where should we eat tonight?"}).json()
    assert a["available"] is False and a["text"] is None and a["label"] == "RAJI (AI-written)" and a["stored"] is False
    assert client.put("/rji/duet/cvduet1", headers=admin, json={"on": False}).json()["active"] is False                         # either person ends it
    assert client.post("/rji/duet/cvduet1/ask", headers=riya, json={"q": "Still there?"}).status_code == 409
    monkeypatch.setitem(BASE["features"], "rjiDuet", False)
    assert client.get("/rji/duet/cvduet1", headers=riya).status_code == 404


def test_group_help_is_turned_on_by_the_groups_lead_only(client, riya, admin, on, monkeypatch):
    _all(monkeypatch); monkeypatch.setitem(BASE["features"], "rjiGroupHelp", True)
    with SessionLocal() as db:
        db.add(M.Conv(id="cvgrp2", members=["usr_riya", "usr_admin"], group=True, created_by="usr_riya", state={"_g": {"owner": "usr_riya", "admins": []}})); db.commit()
    assert client.put("/rji/duet/cvgrp2", headers=admin, json={"on": True}).status_code == 403
    st = client.get("/rji/duet/cvgrp2", headers=admin).json(); assert st["active"] is False and st["canChange"] is False
    assert client.post("/rji/duet/cvgrp2/ask", headers=admin, json={"q": "Where should we meet?"}).status_code == 409
    assert client.put("/rji/duet/cvgrp2", headers=riya, json={"on": True}).json()["active"] is True
    a = client.post("/rji/duet/cvgrp2/ask", headers=admin, json={"q": "Where should we meet?"}); assert a.status_code == 200 and a.json()["stored"] is False
    assert client.put("/rji/duet/cvgrp2", headers=riya, json={"on": False}).json()["active"] is False
