"""Upload a signed LoopVib bundle (.aab) to Google Play and set the store listing.

Run by deploy/android/publish-play.sh (which makes the venv and the bundle); it can also be run alone:

  .play-venv/bin/python deploy/android/play_publish.py --aab dist-apk/X.aab --track internal \
      --service-account ~/Desktop/VibeLoop-Keys/play/service-account.json [--mapping mapping.txt] \
      [--listing deploy/android/play-listing] [--rollout 0.1] [--draft] [--no-listing] [--check]

Needs: google-api-python-client, google-auth (installed by publish-play.sh into .play-venv).
Never prints the key; the service-account file is read by the Google library only.
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import sys
from pathlib import Path

PACKAGE = "app.vibeloop.mobile"          # the app's id on Google Play never changes (owner, rename decision)
SCOPE = "https://www.googleapis.com/auth/androidpublisher"
TRACKS = ("internal", "alpha", "beta", "production")
LIMITS = {"title": 30, "shortDescription": 80, "fullDescription": 4000}
NOTES_LIMIT = 500
IMAGE_KINDS = {            # folder name under <lang>/images/ -> Play image type
    "icon": "icon",                       # 512 x 512 png
    "feature": "featureGraphic",          # 1024 x 500
    "phone": "phoneScreenshots",          # 2 to 8, 16:9 or 9:16, 320 to 3840 px
    "tablet7": "sevenInchScreenshots",
    "tablet10": "tenInchScreenshots",
}


def read_text(p: Path) -> str:
    return p.read_text(encoding="utf-8").strip()


def load_listing(folder: Path) -> dict[str, dict]:
    """<folder>/<lang>/{title,short,full}.txt and images/<kind>/*.png|jpg; release-notes/<lang>.txt."""
    out: dict[str, dict] = {}
    for lang_dir in sorted(p for p in folder.iterdir() if p.is_dir() and p.name != "release-notes"):
        files = {k: lang_dir / f"{n}.txt" for k, n in (("title", "title"), ("shortDescription", "short"), ("fullDescription", "full"))}
        if not all(f.exists() for f in files.values()):
            continue
        texts = {k: read_text(f) for k, f in files.items()}
        for k, limit in LIMITS.items():
            if len(texts[k]) > limit:
                sys.exit(f"{lang_dir.name}/{files[k].name}: {len(texts[k])} characters, Play allows {limit}")
        images: dict[str, list[Path]] = {}
        img_root = lang_dir / "images"
        if img_root.is_dir():
            for kind, play_type in IMAGE_KINDS.items():
                d = img_root / kind
                if d.is_dir():
                    found = sorted(p for p in d.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg"))
                    if found:
                        images[play_type] = found
        out[lang_dir.name] = {"texts": texts, "images": images}
    notes_dir = folder / "release-notes"
    if notes_dir.is_dir():
        for f in sorted(notes_dir.glob("*.txt")):
            text = read_text(f)
            if len(text) > NOTES_LIMIT:
                sys.exit(f"release-notes/{f.name}: {len(text)} characters, Play allows {NOTES_LIMIT}")
            out.setdefault(f.stem, {}).setdefault("notes", text)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--aab", type=Path, help="signed bundle to upload (not needed with --check)")
    ap.add_argument("--mapping", type=Path, help="R8 mapping.txt for readable crash traces")
    ap.add_argument("--track", choices=TRACKS, default="internal")
    ap.add_argument("--rollout", type=float, help="staged rollout share for production, 0.01 to 0.99")
    ap.add_argument("--draft", action="store_true", help="put the release on the track as a draft, not live")
    ap.add_argument("--service-account", type=Path, required=True)
    ap.add_argument("--listing", type=Path, help="folder with <lang>/title.txt, short.txt, full.txt, images/, release-notes/")
    ap.add_argument("--no-listing", action="store_true", help="only upload the bundle and release notes")
    ap.add_argument("--check", action="store_true", help="only prove the key opens the Play app; upload nothing")
    a = ap.parse_args()

    if not a.service_account.is_file():
        sys.exit(f"service account file not found: {a.service_account}")
    try:
        from google.oauth2 import service_account
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload
    except ImportError:
        sys.exit("google-api-python-client and google-auth are missing (publish-play.sh installs them)")

    # Big files go up in 8 MB pieces: the client's socket timeout is 60 s and one 100 MB piece
    # on a home uplink overran it (28 Dec 2026, "The write operation timed out").
    import socket
    socket.setdefaulttimeout(300)
    CHUNK = 8 * 1024 * 1024
    creds = service_account.Credentials.from_service_account_file(str(a.service_account), scopes=[SCOPE])
    svc = build("androidpublisher", "v3", credentials=creds, cache_discovery=False)
    edits = svc.edits()

    edit_id = edits.insert(packageName=PACKAGE, body={}).execute()["id"]
    if a.check:
        edits.delete(packageName=PACKAGE, editId=edit_id).execute()
        print(f"OK: the key opens {PACKAGE} on Google Play (edit opened and closed, nothing changed)")
        return 0

    if not a.aab or not a.aab.is_file():
        sys.exit("--aab is needed and must point at a file")
    if a.rollout is not None and not (0.01 <= a.rollout <= 0.99):
        sys.exit("--rollout must be between 0.01 and 0.99")
    if a.rollout is not None and a.track != "production":
        sys.exit("--rollout only makes sense on the production track")

    listing = {}
    if a.listing and a.listing.is_dir():
        listing = load_listing(a.listing)

    print(f"uploading {a.aab.name} ({a.aab.stat().st_size:,} bytes) to {PACKAGE}, track {a.track}")
    bundle = edits.bundles().upload(
        packageName=PACKAGE, editId=edit_id,
        media_body=MediaFileUpload(str(a.aab), mimetype="application/octet-stream", resumable=True, chunksize=CHUNK),
    ).execute()
    version_code = int(bundle["versionCode"])
    print(f"bundle accepted, versionCode {version_code}")

    if a.mapping and a.mapping.is_file():
        edits.deobfuscationfiles().upload(
            packageName=PACKAGE, editId=edit_id, apkVersionCode=version_code, deobfuscationFileType="proguard",
            media_body=MediaFileUpload(str(a.mapping), mimetype="application/octet-stream", resumable=True, chunksize=CHUNK),
        ).execute()
        print("mapping file uploaded")

    notes = [{"language": lang, "text": d["notes"]} for lang, d in listing.items() if d.get("notes")]
    release: dict = {"versionCodes": [str(version_code)], "releaseNotes": notes}
    if a.draft:
        release["status"] = "draft"
    elif a.rollout is not None:
        release["status"] = "inProgress"
        release["userFraction"] = a.rollout
    else:
        release["status"] = "completed"
    edits.tracks().update(packageName=PACKAGE, editId=edit_id, track=a.track, body={"releases": [release]}).execute()
    print(f"track {a.track}: release {release['status']}" + (f", {int(a.rollout * 100)} % of people" if a.rollout else ""))

    if listing and not a.no_listing:
        for lang, d in listing.items():
            if "texts" not in d:
                continue
            edits.listings().update(packageName=PACKAGE, editId=edit_id, language=lang, body={"language": lang, **d["texts"]}).execute()
            print(f"listing {lang}: texts set")
            for play_type, files in d["images"].items():
                edits.images().deleteall(packageName=PACKAGE, editId=edit_id, language=lang, imageType=play_type).execute()
                for f in files:
                    mime = mimetypes.guess_type(f.name)[0] or "image/png"
                    edits.images().upload(packageName=PACKAGE, editId=edit_id, language=lang, imageType=play_type,
                                          media_body=MediaFileUpload(str(f), mimetype=mime)).execute()
                print(f"listing {lang}: {len(files)} {play_type}")

    result = edits.commit(packageName=PACKAGE, editId=edit_id).execute()
    print(json.dumps({"committed": result.get("id", edit_id), "versionCode": version_code, "track": a.track}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
