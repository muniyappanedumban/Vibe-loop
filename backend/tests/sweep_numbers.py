"""How much a sweep covered, one line per part, in the file VL_SWEEP_LOG names (to compare two versions). Without it: nothing.
`-p tests.sweep_numbers` with VL_SWEEP_FAULT=1 also plants two faults that the sweeps must find: an admin route that shows a private message, and a route that shows somebody who has left."""
import json, os


def write(name, part, **k):
    if p := os.environ.get("VL_SWEEP_LOG"):
        with open(p, "a") as f: f.write(json.dumps({"sweep": name, "part": part, **k}, sort_keys=True) + "\n")


def pytest_collection_finish(session):
    if not os.environ.get("VL_SWEEP_FAULT"): return
    from fastapi import HTTPException
    from app import db as D, models as M
    from app.main import app
    def show(model, field):
        def get(xid: str):
            with D.SessionLocal() as s: x = s.get(model, xid)
            if not x: raise HTTPException(404)
            return {"x": getattr(x, field)}
        return get
    for path, f in (("/admin/zz-fault/{xid}", show(M.ChatMsg, "text")), ("/zz-fault/{xid}", show(M.User, "handle"))):
        app.add_api_route(path, f, methods=["GET"]); app.router.routes.insert(0, app.router.routes.pop())
