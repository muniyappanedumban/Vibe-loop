"""What the released Ads Desk kept as a campaign's status (on hold, archived) is turned over by the joining migration, and staff can go on with it."""
import importlib.util, pathlib
from alembic.migration import MigrationContext
from alembic.operations import Operations
from app import models as M, models_ads as A
from app.db import SessionLocal, engine


def upgrade():
    f = next((pathlib.Path(__file__).parent.parent / "migrations" / "versions").glob("c7d9e1f3a5b8_*.py")); s = importlib.util.spec_from_file_location("turnover", f); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    with engine.begin() as c:
        with Operations.context(MigrationContext.configure(c)): m.upgrade()

def test_holds_archives_and_assignees(client, admin):
    with SessionLocal() as db:
        db.add(a := A.Advertiser(owner_id="u3", business_name="Turn", email="t@x.in", category="food", status="verified")); db.flush(); ids = {}
        for k, st, n in (("live", "on_hold", {"hold": {"prev": "active", "code": "policy"}, "assignee": db.get(M.User, "usr_riya").handle, "approvals": ["@x"]}), ("new", "on_hold", {"hold": {"prev": "pending", "code": "policy"}}),
                         ("old", "archived", {"archived": {"prev": "completed", "code": "other"}}), ("bare", "archived", None), ("theirs", "archived", None)):
            c = A.Campaign(advertiser_id=a.id, name=k, type="feed", objective="traffic", status=st, budget=1000, start_at=0, end_at=1); db.add(c); db.flush(); ids[k] = c.id
            if k == "theirs": db.add(M.KV(ns="adarch", key=c.id, value={"was": "completed", "at": 1}))      # archived by the business itself
            if n: db.add(M.KV(ns="adreview", key=c.id, value=n))
        db.commit()
    upgrade(); upgrade()      # again changes nothing
    with SessionLocal() as db:
        st = {k: db.get(A.Campaign, i).status for k, i in ids.items()}; kv = lambda ns, k: db.get(M.KV, (ns, ids[k])).value      # noqa: E731
        assert st == {"live": "paused", "new": "paused", "old": "completed", "bare": "cancelled", "theirs": "archived"}
        h = kv("ad_hold", "live"); assert (h["by"], h["from"]) == ("staff", "approved") and kv("ad_hold", "new")["from"] == "pending"
        assert kv("adreview", "live")["assignee"] == "usr_riya" and "approvals" not in kv("adreview", "live")
    held = {x["id"] for x in client.get("/admin/ad-review/queue?view=held", headers=admin).json()}; gone = {x["id"] for x in client.get("/admin/ad-review/queue?view=archived", headers=admin).json()}
    assert {ids["live"], ids["new"]} <= held and {ids["old"], ids["bare"]} <= gone
