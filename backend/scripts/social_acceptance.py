"""HUSH & GLOW social spec — acceptance tests T1–T28 (owner spec 28 Nov, vlq #340, QA lane vibeloop6).

Maps each owner test to the REAL tests that prove it (reusing existing suites, no duplicate tests), runs them against a
private local backend (DATABASE_URL = throwaway Postgres) and writes docs/registers/SOCIAL_ACCEPTANCE.md with command,
result, evidence and commit. A test whose feature isn't built yet, or that needs a real phone/UI, is NOT RUN with the
owning lane — never PASS by assumption.   Usage (from backend/): DATABASE_URL=... python scripts/social_acceptance.py
"""
import os, re, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; OUT = ROOT / "docs/registers/SOCIAL_ACCEPTANCE.md"
UI = "needs the app UI on a real device/emulator (no device in this run)"
# id: (owner test, [pytest node ids] or None, lane, note-if-not-run)
T = {
 "T1":  ("Click a video → correct internal media page", None, "#334 vibeloop5/dendo-80", UI),
 "T2":  ("Play a video → audio works", None, "#334", UI),
 "T3":  ("Mute / unmute", None, "#334", UI),
 "T4":  ("Download an eligible UHD video", None, "#325/#339", "UHD variants + download entitlement not built yet"),
 "T5":  ("Free user download is watermarked", None, "#337 vibeloop3", "watermark service not built yet"),
 "T6":  ("Buy no-watermark → only that media entitled", None, "#337", "per-media entitlement not built yet"),
 "T7":  ("No unauthorised no-watermark download (URL tamper)", ["tests/test_hardening.py::test_idor_private_chat_attachment",
         "tests/test_hardening.py::test_idor_collections_uploads_comments_circle"], "#337 + #338", "partial: private-media IDOR covered; watermark bypass waits for #337"),
 "T8":  ("Capture photo + magical filters", None, "#327/#329 vibeloop2", UI),
 "T9":  ("Capture video + audio + effects", None, "#327/#329", UI),
 "T10": ("Send temporary media (Moment) to another user", ["tests/test_v6.py::test_snap_open_once_and_revoked"], "#335", ""),
 "T11": ("Receiver can view it", ["tests/test_v6.py::test_snap_open_once_and_revoked"], "#335", ""),
 "T12": ("View duration + replay limits enforced server-side", ["tests/test_v6.py::test_snap_open_once_and_revoked", "tests/test_v6.py::test_snap_link_expires"],
         "#335", "partial: view-once + expiry; duration/replay options arrive with #335"),
 "T13": ("Send a follow request (private account)", ["tests/test_v6.py::test_follow_requests_private_profile"], "#324", ""),
 "T14": ("Accept the follow request", ["tests/test_v6.py::test_follow_requests_private_profile", "tests/test_v6.py::test_private_posts_hidden"], "#324", ""),
 "T15": ("Send + accept friendship", ["tests/test_v2.py::test_friend_rules", "tests/test_v6.py::test_push_friend_request_and_mention"], "#332", ""),
 "T16": ("Open the correct user's profile", ["tests/test_v2.py::test_profile_and_lookup_hidden"], "#334", "API only; tap-through is UI"),
 "T17": ("Open the correct chat from the profile", ["tests/test_hardening.py::test_idor_conv_and_message_by_id"], "#334", "API only (right conv / no IDOR); tap-through is UI"),
 "T18": ("Send photo, video, audio and PDF in chat", ["tests/test_hush_media.py::test_chat_photo_and_video_messages", "tests/test_v6.py::test_voice_note",
         "tests/test_v4.py::test_chat_file_message_and_idempotent", "tests/test_hardening.py::test_non_media_files_download_as_attachment"], "chat", ""),
 "T19": ("Hide and restore a conversation", ["tests/test_hush_settings.py::test_archive_and_export"], "#332 dendo-80", "archive/unarchive today; 'hide' setting arrives with #332"),
 "T20": ("Generate a Creator Passport", None, "#331 vibeloop3", "not built yet"),
 "T21": ("Passport as PDF and image", None, "#331", "not built yet"),
 "T22": ("Share via WhatsApp / other apps", None, "#333/#339", UI),
 "T23": ("Shared link opens the right internal page", None, "#339 vibeloop1", "deep links not built yet"),
 "T24": ("Subscription entitlements per feature", None, "#336 vibeloop2", "not built yet"),
 "T25": ("Admin can switch each premium feature", ["tests/test_v2.py::test_chat_switches_are_enforced_by_the_server"], "#339", "partial: server switches enforced; premium hub arrives with #339"),
 "T26": ("All payments + financial records correct", ["tests/test_pricing_policy.py", "tests/test_pricing_acceptance.py", "tests/test_disputes.py"], "#337/#318", "partial: disputes run; price-book gates (#497) skip until #318 is in the checkout"),
 "T27": ("Hush and Glow work independently", ["tests/test_v2.py::test_chat_switches_are_enforced_by_the_server"], "all", "partial (server module switches)"),
 "T28": ("Hush + Glow combined", None, "#339", UI),
}


def run(nodes):
    existing = [n for n in nodes if (ROOT / "backend" / n.split("::")[0]).exists()]
    if not existing: return "NOT RUN", "test files not in this checkout", 0
    t = time.time(); p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:xdist", "-rs", *existing], capture_output=True, text=True, cwd=ROOT / "backend")
    last = (p.stdout.strip().splitlines() or ["no output"])[-1]
    skipped_all = re.search(r"\b0 passed|^\d+ skipped", last) and "passed" not in last
    res = "NOT RUN" if skipped_all else ("PASS" if p.returncode == 0 else "FAIL")
    return res, last.replace("|", "\\|"), round(time.time() - t, 1)


def main():
    if "DATABASE_URL" not in os.environ: sys.exit("Set DATABASE_URL to a throwaway local Postgres.")
    sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    rows = []
    for tid, (name, nodes, lane, note) in T.items():
        if not nodes: rows.append(f"| {tid} | {name} | {lane} | — | NOT RUN | {note} | {sha} |"); continue
        res, ev, s = run(nodes)
        if res == "PASS" and note.startswith("partial"): res = "PARTIAL"
        print(tid, res); rows.append(f"| {tid} | {name} | {lane} | `pytest {' '.join(nodes)}` | **{res}** | {ev} ({s} s){' · ' + note if note else ''} | {sha} |")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("# HUSH & GLOW social spec — acceptance T1–T28\n\n"
        f"Generated by `backend/scripts/social_acceptance.py` on {time.strftime('%Y-%m-%d %H:%M %Z')} at `{sha}`. Local TestClient + throwaway Postgres, sandbox only.\n"
        "PASS = the mapped tests passed · PARTIAL = what exists passed, the rest waits on the named lane · FAIL = defect · NOT RUN = not built yet or needs a real device (never claimed).\n\n"
        "| ID | Owner test | Lane | Command (from backend/) | Result | Evidence | Commit |\n|---|---|---|---|---|---|---|\n" + "\n".join(rows) + "\n")
    print("wrote", OUT)


if __name__ == "__main__": main()
