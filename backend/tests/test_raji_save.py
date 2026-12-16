"""A RAJI answer as a PDF or Excel file, and ideas for a lead form's questions: OFF by default, off per person, and every idea is one a form may really ask."""
import base64, io, zipfile
import pytest
from app import config, raji_save as S
from app.cache import cache
from app.config_resolver import BASE
from tests.test_lead_forms import FORM
pytestmark = pytest.mark.usefixtures("dated")
ANSWER = "## Plan\n- **Tea** and tamil தேநீர்\n| Item | Cost |\n|---|---|\n| Cups | 120 |\n| =1+1 | 5 |\nDone <b>now</b>"

@pytest.fixture
def sw(client, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    put = lambda k, v: (monkeypatch.setitem(BASE["features"], k, v), cache.clear())      # noqa: E731
    for k in ("rji", "leadForms", "rajiSaveAnswer", "rajiFormIdeas"): put(k, True)
    yield put
    cache.clear()

def save(c, h, as_, text=ANSWER): return c.post("/rji/answer/file", headers=h, json={"text": text, "title": "My plan", "as": as_})

def test_off_by_default_and_with_raji_off(client, riya, sw):
    for k in ("rajiSaveAnswer", "rajiFormIdeas"): sw(k, False)
    assert save(client, riya, "pdf").status_code == 404 and client.post("/rji/lead-forms/ideas", headers=riya, json={}).status_code == 404
    for k in ("rajiSaveAnswer", "rajiFormIdeas"): sw(k, True)
    sw("rji", False)
    assert save(client, riya, "pdf").status_code == 404 and client.post("/rji/lead-forms/ideas", headers=riya, json={}).status_code == 404
    sw("rji", True); assert save(client, {}, "pdf").status_code == 401

def test_the_files_open_and_hold_the_answer(client, riya, sw):
    p = save(client, riya, "pdf"); assert p.status_code == 200, p.text
    assert base64.b64decode(p.json()["file"])[:5] == b"%PDF-" and p.json()["ext"] == "pdf"
    x = save(client, riya, "xlsx"); assert x.status_code == 200, x.text
    s = zipfile.ZipFile(io.BytesIO(base64.b64decode(x.json()["file"]))).read("xl/worksheets/sheet1.xml").decode()
    assert "Cups" in s and "<v>120</v>" in s and "தேநீர்" in s and "---" not in s and "**" not in s
    assert "'=1+1" in s.replace("&#x27;", "'")      # a formula in an answer stays words
    assert save(client, riya, "docx").status_code == 422 and save(client, riya, "pdf", "  ").status_code == 400 and save(client, riya, "pdf", "x" * 20_001).status_code == 422

def test_every_idea_is_a_question_a_form_may_ask(client, riya, sw):
    from app.lead_words import check
    from app.routes_leadforms import FormIn
    from typing import get_args
    assert set(S.IDEAS) == set(get_args(FormIn.model_fields["template"].annotation))      # each kind of form has its own list
    for kind, qs in S.IDEAS.items():
        assert check(qs, []) == (None, ""), kind
        assert client.post("/lead-forms", headers=riya, json={**FORM, "template": kind, "questions": qs}).status_code == 200, kind

def test_a_plain_form_gets_ideas_from_its_purpose(client, riya, sw):
    ask = lambda **b: client.post("/rji/lead-forms/ideas", headers=riya, json=b)      # noqa: E731
    assert ask(purpose="We are hiring two drivers").json()["kind"] == "hiring"
    assert ask(purpose="Say hello").json()["kind"] == "custom" and ask(template="feedback", purpose="hiring").json()["kind"] == "feedback"
    assert ask(template="nope").status_code == 404
