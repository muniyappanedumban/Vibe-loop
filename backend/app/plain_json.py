"""Big answers made of plain values only. FastAPI walks through every value of an answer before it writes it (for models, dates and the like): on /bootstrap
that walk took longer than the writing. get(router, path) is router.get(path) for a route whose answer is plain; anything that isn't goes the usual way."""
import functools, json
from fastapi.encoders import jsonable_encoder
from fastapi.responses import Response


def answer(v):
    if not isinstance(v, (dict, list)): return v
    try: text = json.dumps(v, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    except (TypeError, ValueError): text = json.dumps(jsonable_encoder(v), ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    return Response(text.encode("utf-8"), media_type="application/json")


def get(router, path: str, **kw):
    """The function itself stays what it was, so whoever calls it directly still gets the values."""
    def put(f):
        @functools.wraps(f)
        def route(*a, **k): return answer(f(*a, **k))
        router.get(path, **kw)(route); return f
    return put
