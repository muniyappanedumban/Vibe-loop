"""Reads `docker compose config --format json` on stdin and says whether it is the rolled-back version. Prints no value of any setting but ERASURE_HOLD."""
import json, sys

IMAGE, HASH, MEDIA = "vibeloop-prod-api:rollback-88abe86", "759d0a7aa181c49efee53c8c3c60435fc83cc85d90cd60094ea4aa3e36badb1c", "/var/lib/vibeloop/media"
API_CMD = ["sh", "-c", f"echo '{HASH}  app/routes_trust.py' | sha256sum -c - && exec gunicorn app.main:app -c gunicorn.conf.py"]
W_CMD = ["sh", "-c", "echo 'refused: no worker in the rolled-back version' >&2; exit 1"]
c = json.load(sys.stdin); s = c["services"]; api, w = s["api"], s["worker"]
at = {v["target"]: v for v in api["volumes"]}; held = at.get("/app/app/routes_trust.py", {}); media = at.get(MEDIA, {})
checks = {
    "project is vibeloop-prod": c["name"] == "vibeloop-prod",
    "api: saved image, no build": api["image"] == IMAGE and not api.get("build"),
    "api: exactly the command with the hash first, no entrypoint": api["command"] == API_CMD and not api.get("entrypoint"),
    "api: held file mounted read-only, creating a missing one isn't switched on": held.get("type") == "bind" and held["source"].endswith("/rollback/routes_trust.hold.py") and held.get("read_only") is True and held.get("bind", {}).get("create_host_path") is not True,
    "api: media is the live volume": media.get("type") == "volume" and c["volumes"].get(media.get("source"), {}).get("name") == "vibeloop-prod_media",
    "worker: saved image, no build, exactly the refusing command, no entrypoint, no restart, hold 1": w["image"] == IMAGE and not w.get("build") and w["command"] == W_CMD and not w.get("entrypoint") and w.get("restart") == "no" and w["environment"].get("ERASURE_HOLD") == "1",
}
for k, ok in checks.items(): print("ok  " if ok else "FAIL", k)
print("ALL OK" if all(checks.values()) else "STOP: start nothing"); sys.exit(0 if all(checks.values()) else 1)
