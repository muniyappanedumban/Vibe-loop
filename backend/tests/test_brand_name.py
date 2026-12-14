"""The product's name (owner, 13 Dec 2026): LoopVib. The old name is written nowhere a person can see; hidden technical names stay as they are."""
import importlib.util, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("rename_brand", ROOT / "scripts" / "rename_brand.py"); R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)


def test_the_written_name_changes():
    assert R.renamed('title="Ask VibeLoop" · VIBELOOP SUPPORT · "Hi\\nVibeLoop\'s team"')[0] == 'title="Ask LoopVib" · LOOPVIB SUPPORT · "Hi\\nLoopVib\'s team"'


def test_hidden_technical_names_stay():
    for keep in ("X-VibeLoop-Signature", "VibeLoop-Webhooks/1", "VibeLoopLinkPreview/1.0", "PRODID:-//VibeLoop//Planner//EN", "offByVibeLoop", "VIBELOOP_RESET_OK",
                 "VIBELOOP-DOCUMENTATION/x", "app.vibeloop.mobile", "vibeloop://open/Chats", "you@vibeloop.app", "vibeloop.deviceId", "vibeloop7"):
        out, left = R.renamed(f'a = "{keep}"'); assert out == f'a = "{keep}"' and not left, keep


def test_a_code_name_nobody_listed_is_reported_not_guessed():
    out, left = R.renamed("const myVibeLoopThing = 1"); assert out == "const myVibeLoopThing = 1" and len(left) == 1


def test_running_twice_changes_nothing_more():
    once = R.renamed("VibeLoop and VIBELOOP")[0]; assert R.renamed(once) == (once, [])


def test_the_new_name_is_protected_like_the_old_one():
    from app.system_voice import _BRANDS
    from app.v2common import RESERVED
    assert {"vibeloop", "loopvib"} <= set(_BRANDS) and {"vibeloop", "loopvib"} <= RESERVED


def test_nothing_a_person_sees_still_carries_the_old_name():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "rename_brand.py"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-3000:]


def test_no_sentence_names_it_in_small_letters():
    """"(vibeloop public pages)" stood in the posting question (owner, 14 Dec): a small-letter name followed by a plain word is text, not a technical name."""
    import re
    say = re.compile(r"(?<![\w./@-])vibeloop [a-z]{3,}"); bad = []
    for d in ("mobile/src", "admin/src", "web/src", "landing/src"):
        for p in (ROOT / d).rglob("*.ts*"):
            for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                code = re.sub(r"(^|\s)//.*|/\*.*?\*/", "", line)
                if not line.strip().startswith(("*", "//")) and say.search(code): bad.append(f"{p.relative_to(ROOT)}:{n}")
    assert not bad, bad
