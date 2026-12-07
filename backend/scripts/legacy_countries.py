"""What is left from outside India (C/9), and what a clean-up would do with it. Counts only: no ids, no values of people. It can't change anything:
the connection is read only, and there is no --apply. A clean-up is the owner's decision, with a backup and a way back.

  python -m scripts.legacy_countries"""
import collections, sys
from sqlalchemy import func, or_, select, text
from app import models as M, models_ads as A
from app import db
from app.db import Base

KEEP = "money or a record of it: never rewritten"


def found(c) -> list[tuple[str, str, int, str]]:
    """(where, what, how many, what a clean-up would do)"""
    out = []
    for t in Base.metadata.sorted_tables:
        if "currency" in t.c:      # every table there is or will be
            col = func.upper(t.c.currency)
            out += [(f"{t.name}.currency", v, n, KEEP) for v, n in c.execute(select(col, func.count()).where(col != "INR").group_by(col))]
    abroad = lambda col: [col.is_not(None), col != "", col.not_like("+91%"), or_(col.like("+%"), col.like("00%"))]      # a number without a country code is an Indian one
    for name, col in (("users.phone", M.User.phone), ("advertisers.phone", A.Advertiser.phone)):
        if n := c.scalar(select(func.count()).where(*abroad(col))): out.append((name, "not +91", n, "ask for an Indian number at the next sign-in; the old one stays until then"))
    land = func.upper(M.User.profile["country"].as_string())
    out += [("users.profile.country", v, n, "owner decides: the account stays, the country is asked again") for v, n in c.execute(select(land, func.count()).where(land.is_not(None), land.not_in(("IN", ""))).group_by(land))]
    ads = collections.Counter()
    for (t,) in c.execute(select(A.Campaign.targeting).execution_options(yield_per=500)):
        ads.update({str(x).upper()[:3] for x in ((t or {}).get("countries") or []) if str(x).upper() != "IN"} if isinstance(t, dict) and isinstance(t.get("countries") or [], list) else {"unreadable"})
    out += [("campaigns.targeting.countries", k, n, "take the country off campaigns that aren't running; the old list is kept in the campaign's versions") for k, n in sorted(ads.items())]
    keys = c.scalars(select(M.KV.key).where(M.KV.ns == "config", M.KV.key.like("country:%"), M.KV.key != "country:IN"))
    out += [("config layer", k, 1, "remove the layer; its history can bring it back") for k in sorted(keys)]
    return out


def main() -> int:
    with db.SessionLocal() as c:
        if c.get_bind().dialect.name == "postgresql": c.execute(text("set transaction read only")); c.execute(text("set local statement_timeout = '60s'"))
        rows = found(c); c.rollback()
    for where, what, n, then in rows: print(f"{where}  {what}: {n}  →  {then}")
    print(f"{len(rows)} kind(s) found; nothing changed"); return 0


if __name__ == "__main__": sys.exit(main())
