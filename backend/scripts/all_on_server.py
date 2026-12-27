"""The server with every switch that is OFF turned ON, for the admin checks only (admin-buttons.yml, or a throw-away copy on one's own computer). Never for a real server.
  SEED_PASSWORD=... DATABASE_URL=... ENV=dev python scripts/all_on_server.py [port]
app.main comes first: many parts add their own switch only when they are loaded, and one turned on before that would stay OFF."""
import os, sys
from pathlib import Path
from urllib.parse import urlsplit
sys.path.insert(0, str(Path(__file__).parents[1]))
if os.environ.get("ENV") != "dev" or urlsplit(os.environ.get("DATABASE_URL", "")).hostname not in ("localhost", "127.0.0.1"): sys.exit("only on a local copy: ENV=dev and a database on this computer")
import uvicorn  # noqa: E402
from app.main import app  # noqa: E402
from app.config_resolver import BASE  # noqa: E402

off = [k for k, v in BASE["features"].items() if v is False]; BASE["features"].update(dict.fromkeys(off, True)); print(f"{len(off)} switches turned on for this check", flush=True)
uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]) if len(sys.argv) > 1 else 8000)
