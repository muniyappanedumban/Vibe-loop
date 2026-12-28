"""Finish an App Store release through the App Store Connect API, with no clicking in App Store Connect.

  python deploy/ios/asc_release.py --app 6839949963 --version 1.1.0 --build 10 \
      --texts deploy/ios/listing/en-US --shots deploy/ios/screenshots/6.7 [--cancel-review] [--no-submit]

Steps, in order: cancel a review submission that is still waiting (--cancel-review), wait until the build has been
processed, attach it to the version, write the texts (promotional.txt, description.txt, keywords.txt, whats-new.txt,
support/marketing URL), replace the 6.7-inch screenshots with the pictures in --shots, set automatic release, and send
the version to review. Every step is skipped when it is already done, so the script can be run again.

The App Store Connect team key (Admin or App Manager with access to the app) is read from the keys folder:
$VIBELOOP_KEYS/apple/AuthKey_<KEY_ID>.p8 and $VIBELOOP_KEYS/apple/issuer-id.txt. Nothing from that folder is printed.
Needs PyJWT, cryptography, requests (the .play-venv made by publish-play.sh has them).
"""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
import time
from pathlib import Path

import jwt
import requests

API = "https://api.appstoreconnect.apple.com/v1"
KEYS = Path(os.environ.get("VIBELOOP_KEYS", os.path.expanduser("~/Desktop/VibeLoop-Keys")))
SUPPORT_URL = "https://loopvib.com/help"
MARKETING_URL = "https://loopvib.com"
SHOT_TYPES = {"shots": "APP_IPHONE_67", "ipad_shots": "APP_IPAD_PRO_3GEN_129"}   # 1290x2796 and 2048x2732


class Asc:
    def __init__(self) -> None:
        issuer = (KEYS / "apple" / "issuer-id.txt").read_text().strip()
        keys = sorted(p for p in (KEYS / "apple").glob("AuthKey_*.p8") if "B27MVSCSB5" not in p.name)   # never the APNs key
        if not keys:
            sys.exit(f"no App Store Connect key in {KEYS / 'apple'}")
        self.key_path, self.key_id, self.issuer = keys[0], keys[0].stem.replace("AuthKey_", ""), issuer
        self.s = requests.Session(); self._token_at = 0.0

    def _auth(self) -> None:
        if time.time() - self._token_at < 900:
            return
        now = int(time.time())
        tok = jwt.encode({"iss": self.issuer, "iat": now, "exp": now + 1100, "aud": "appstoreconnect-v1"},
                         self.key_path.read_text(), algorithm="ES256", headers={"kid": self.key_id, "typ": "JWT"})
        self.s.headers["Authorization"] = f"Bearer {tok}"; self._token_at = time.time()

    def call(self, method: str, path: str, **kw) -> dict:
        self._auth()
        r = self.s.request(method, path if path.startswith("http") else API + path, timeout=120, **kw)
        if r.status_code >= 400:
            sys.exit(f"{method} {path}: {r.status_code} {r.text[:600]}")
        return r.json() if r.text else {}

    def get(self, path: str, **params) -> dict:
        return self.call("GET", path, params=params)

    def all(self, path: str, **params) -> list:
        out, page = [], self.get(path, **params)
        while True:
            out += page.get("data", [])
            nxt = page.get("links", {}).get("next")
            if not nxt:
                return out
            page = self.call("GET", nxt)


def version_id(asc: Asc, app: str, version: str) -> tuple[str, str]:
    for v in asc.all(f"/apps/{app}/appStoreVersions", **{"filter[platform]": "IOS", "limit": 20}):
        if v["attributes"]["versionString"] == version:
            return v["id"], v["attributes"].get("appVersionState") or v["attributes"].get("appStoreState", "")
    sys.exit(f"version {version} not found in App Store Connect")


def cancel_waiting_review(asc: Asc, app: str) -> None:
    for sub in asc.all(f"/apps/{app}/reviewSubmissions", **{"filter[platform]": "IOS", "limit": 20}):
        state = sub["attributes"].get("state")
        if state in ("WAITING_FOR_REVIEW", "READY_FOR_REVIEW", "UNRESOLVED_ISSUES"):
            asc.call("PATCH", f"/reviewSubmissions/{sub['id']}",
                     json={"data": {"type": "reviewSubmissions", "id": sub["id"], "attributes": {"canceled": True}}})
            print(f"review submission {sub['id']} ({state}) cancelled")


def wait_build(asc: Asc, app: str, version: str, build: str, minutes: int) -> str:
    for _ in range(minutes * 2):
        for b in asc.all("/builds", **{"filter[app]": app, "filter[preReleaseVersion.version]": version, "sort": "-uploadedDate", "limit": 10}):
            a = b["attributes"]
            if a["version"] == build:
                if a["processingState"] == "VALID":
                    print(f"build {build} processed ({b['id']})"); return b["id"]
                if a["processingState"] in ("FAILED", "INVALID"):
                    sys.exit(f"build {build} {a['processingState']} on Apple's side")
        time.sleep(30)
    sys.exit(f"build {build} still processing after {minutes} minutes")


def attach(asc: Asc, vid: str, bid: str) -> None:
    cur = asc.get(f"/appStoreVersions/{vid}/relationships/build").get("data") or {}
    if cur.get("id") == bid:
        print("build already attached"); return
    asc.call("PATCH", f"/appStoreVersions/{vid}/relationships/build", json={"data": {"type": "builds", "id": bid}})
    print("build attached")


def write_texts(asc: Asc, vid: str, folder: Path, locale: str) -> str:
    locs = asc.all(f"/appStoreVersions/{vid}/appStoreVersionLocalizations")
    loc = next((l for l in locs if l["attributes"]["locale"] == locale), None)
    if not loc:
        sys.exit(f"locale {locale} not on the version; it has {[l['attributes']['locale'] for l in locs]}")
    read = lambda n: (folder / n).read_text(encoding="utf-8").strip() if (folder / n).is_file() else None
    attrs = {k: v for k, v in {"promotionalText": read("promotional.txt"), "description": read("description.txt"),
                               "keywords": read("keywords.txt"), "whatsNew": read("whats-new.txt"),
                               "supportUrl": SUPPORT_URL, "marketingUrl": MARKETING_URL}.items() if v}
    limits = {"promotionalText": 170, "description": 4000, "keywords": 100, "whatsNew": 4000}
    for k, lim in limits.items():
        if k in attrs and len(attrs[k]) > lim:
            sys.exit(f"{k}: {len(attrs[k])} characters, Apple allows {lim}")
    body = lambda at: {"data": {"type": "appStoreVersionLocalizations", "id": loc["id"], "attributes": at}}
    r = asc.s.request("PATCH", f"{API}/appStoreVersionLocalizations/{loc['id']}", json=body(attrs), timeout=120)
    if r.status_code == 409 and "whatsNew" in r.text and "whatsNew" in attrs:
        attrs.pop("whatsNew")          # a first version has no "What's New" field on Apple's side
        r = asc.s.request("PATCH", f"{API}/appStoreVersionLocalizations/{loc['id']}", json=body(attrs), timeout=120)
    if r.status_code >= 400:
        sys.exit(f"texts for {locale}: {r.status_code} {r.text[:600]}")
    print(f"texts written for {locale}: {', '.join(attrs)}")
    return loc["id"]


def replace_shots(asc: Asc, lid: str, folder: Path, shot_type: str) -> None:
    files = sorted(p for p in folder.glob("*.png"))
    if not files:
        print("no screenshots to upload"); return
    if len(files) > 10:
        sys.exit("Apple allows at most 10 screenshots per size")
    sets = asc.all(f"/appStoreVersionLocalizations/{lid}/appScreenshotSets")
    st = next((s for s in sets if s["attributes"]["screenshotDisplayType"] == shot_type), None)
    if not st:
        st = asc.call("POST", "/appScreenshotSets", json={"data": {"type": "appScreenshotSets", "attributes": {"screenshotDisplayType": shot_type},
                      "relationships": {"appStoreVersionLocalization": {"data": {"type": "appStoreVersionLocalizations", "id": lid}}}}})["data"]
    sid = st["id"]
    old = asc.all(f"/appScreenshotSets/{sid}/appScreenshots")
    names = {s["attributes"].get("fileName") for s in old}
    if names == {f.name for f in files} and all(s["attributes"].get("assetDeliveryState", {}).get("state") == "COMPLETE" for s in old):
        print("screenshots already the same set"); return
    for s in old:
        asc.call("DELETE", f"/appScreenshots/{s['id']}")
    ids = []
    for f in files:
        data = f.read_bytes()
        made = asc.call("POST", "/appScreenshots", json={"data": {"type": "appScreenshots", "attributes": {"fileName": f.name, "fileSize": len(data)},
                        "relationships": {"appScreenshotSet": {"data": {"type": "appScreenshotSets", "id": sid}}}}})["data"]
        for op in made["attributes"]["uploadOperations"]:
            chunk = data[op["offset"]: op["offset"] + op["length"]]
            r = requests.request(op["method"], op["url"], data=chunk, headers={h["name"]: h["value"] for h in op["requestHeaders"]}, timeout=300)
            if r.status_code >= 400:
                sys.exit(f"upload of {f.name} failed: {r.status_code}")
        asc.call("PATCH", f"/appScreenshots/{made['id']}", json={"data": {"type": "appScreenshots", "id": made["id"],
                 "attributes": {"uploaded": True, "sourceFileChecksum": hashlib.md5(data).hexdigest()}}})
        ids.append(made["id"]); print(f"uploaded {f.name}")
    asc.call("PATCH", f"/appScreenshotSets/{sid}/relationships/appScreenshots", json={"data": [{"type": "appScreenshots", "id": i} for i in ids]})
    print(f"{len(ids)} screenshots in place ({shot_type})")


def set_auto_release(asc: Asc, vid: str) -> None:
    asc.call("PATCH", f"/appStoreVersions/{vid}", json={"data": {"type": "appStoreVersions", "id": vid, "attributes": {"releaseType": "AFTER_APPROVAL"}}})
    print("release: automatically after approval")


def submit(asc: Asc, app: str, vid: str) -> None:
    sub = None
    for s_ in asc.all(f"/apps/{app}/reviewSubmissions", **{"filter[platform]": "IOS", "limit": 20}):
        state = s_["attributes"].get("state")
        if state in ("WAITING_FOR_REVIEW", "IN_REVIEW"):
            print(f"already submitted: review submission {s_['id']} is {state}"); return
        if state == "READY_FOR_REVIEW":
            sub = s_                                  # an open, unsent submission: reuse it
    if not sub:
        sub = asc.call("POST", "/reviewSubmissions", json={"data": {"type": "reviewSubmissions", "attributes": {"platform": "IOS"},
                       "relationships": {"app": {"data": {"type": "apps", "id": app}}}}})["data"]
    items = asc.all(f"/reviewSubmissions/{sub['id']}/items")
    if not any(i.get("relationships", {}).get("appStoreVersion", {}).get("data", {}).get("id") == vid for i in items):
        asc.call("POST", "/reviewSubmissionItems", json={"data": {"type": "reviewSubmissionItems", "relationships": {
                 "reviewSubmission": {"data": {"type": "reviewSubmissions", "id": sub["id"]}},
                 "appStoreVersion": {"data": {"type": "appStoreVersions", "id": vid}}}}})
    asc.call("PATCH", f"/reviewSubmissions/{sub['id']}", json={"data": {"type": "reviewSubmissions", "id": sub["id"], "attributes": {"submitted": True}}})
    print(f"submitted for review: review submission {sub['id']}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--app", required=True); ap.add_argument("--version", required=True); ap.add_argument("--build", required=True)
    ap.add_argument("--texts", type=Path); ap.add_argument("--shots", type=Path); ap.add_argument("--ipad-shots", type=Path, help="2048x2732 pictures; Apple wants them when the app runs on iPad"); ap.add_argument("--locale", default="en-US")
    ap.add_argument("--cancel-review", action="store_true", help="take a version that is waiting for review out of the queue first")
    ap.add_argument("--no-submit", action="store_true"); ap.add_argument("--wait-minutes", type=int, default=40)
    a = ap.parse_args()
    asc = Asc()
    if a.cancel_review:
        cancel_waiting_review(asc, a.app)
    vid, state = version_id(asc, a.app, a.version); print(f"version {a.version}: {vid} ({state})")
    bid = wait_build(asc, a.app, a.version, a.build, a.wait_minutes)
    attach(asc, vid, bid)
    if a.texts:
        lid = write_texts(asc, vid, a.texts, a.locale)
        for arg, shot_type in SHOT_TYPES.items():
            folder = getattr(a, arg)
            if folder:
                replace_shots(asc, lid, folder, shot_type)
    set_auto_release(asc, vid)
    if not a.no_submit:
        submit(asc, a.app, vid)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
