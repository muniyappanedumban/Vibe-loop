"""Reads `docker compose config --format json` on stdin and says whether it is the rolled-back version. Prints no value of any setting but ERASURE_HOLD."""
import json, sys

IMAGE, HASH, MEDIA = "vibeloop-prod-api:rollback-88abe86", "759d0a7aa181c49efee53c8c3c60435fc83cc85d90cd60094ea4aa3e36badb1c", "/var/lib/vibeloop/media"
c = json.load(sys.stdin); s = c["services"]; api, w = s["api"], s["worker"]; cmd = " ".join(api["command"])
at = {v["target"]: v for v in api["volumes"]}; held = at.get("/app/app/routes_trust.py", {}); media = at.get(MEDIA, {})
checks = {
    "project is vibeloop-prod": c["name"] == "vibeloop-prod",
    "api: saved image, no build": api["image"] == IMAGE and not api.get("build"),
    "api: hash first, no alembic": f"{HASH}  app/routes_trust.py' | sha256sum -c - && exec gunicorn" in cmd and "alembic" not in cmd,
    "api: held file mounted read-only, a missing one isn't made": held.get("type") == "bind" and held["source"].endswith("/rollback/routes_trust.hold.py") and held.get("read_only") is True and held.get("bind", {}).get("create_host_path") is not True,
    "api: media is the live volume": media.get("type") == "volume" and c["volumes"].get(media.get("source"), {}).get("name") == "vibeloop-prod_media",
    "worker: saved image, no build, refuses, no restart, hold 1": w["image"] == IMAGE and not w.get("build") and "refused" in " ".join(w["command"]) and "app.worker" not in " ".join(w["command"]) and w.get("restart") == "no" and w["environment"].get("ERASURE_HOLD") == "1",
}
for k, ok in checks.items(): print("ok  " if ok else "FAIL", k)
print("ALL OK" if all(checks.values()) else "STOP: start nothing"); sys.exit(0 if all(checks.values()) else 1)
