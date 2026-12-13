"""Plain names for the websites (owner 13 Dec: simple names everywhere, one list). The list is data/plain_names.json; the app carries the same
list (mobile/src/lib/lexicon.ts, kept equal by a test) and the admin panel, the Ads website and the landing site read it here.
  GET /plain-names → {on, names, inText}      on = the Skyline switch (features.skyline), the same one the app uses. No account needed: it is wording."""
import json, pathlib
from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session
from .db import get_db

router = APIRouter()
LIST = json.loads((pathlib.Path(__file__).parent / "data" / "plain_names.json").read_text())

@router.get("/plain-names")
def plain_names(resp: Response, db: Session = Depends(get_db)):
    from .realtime import feature
    resp.headers["Cache-Control"] = "public, max-age=300"
    on = feature(db, None, "skyline") is True
    return {"on": on, **(LIST if on else {"names": {}, "inText": []})}
