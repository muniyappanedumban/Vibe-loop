"""The admin screens for fraud flags and the books: who may act on whom, and no entry lost between two pages."""
from app import journal as J, models as M
from app.db import SessionLocal
from app.routes_risk import RiskFlag
from tests.conftest import login


def test_a_flag_never_lets_finance_staff_touch_staff_or_themselves(client, admin):
    with SessionLocal() as db:
        x = db.get(M.User, "u4"); x.role = "finance_admin"; email = x.email
        mod = db.get(M.User, "u3"); mod.role = "moderator"; boss = db.query(M.User).filter_by(role="owner").first().id
        ids = {}
        for who in ("u4", "u3", boss):
            f = RiskFlag(kind="repeat_refunds", severity="medium", subject_type="user", subject_id=who, dedupe=f"desk:{who}"); db.add(f); db.flush(); ids[who] = f.id
        db.commit()
    h = login(client, email)
    act = lambda who, action, hd=h: client.post(f"/admin/risk/flags/{ids[who]}/resolve", headers=hd, json={"action": action, "note": "checked"}).status_code
    assert act("u4", "dismiss") == 403                          # a flag about yourself
    assert act("u3", "suspend") == 403 and act(boss, "suspend") == 403 and act(boss, "suspend", admin) == 403
    with SessionLocal() as db: assert not db.get(M.User, "u3").suspended and not db.get(M.User, boss).suspended
    assert act("u3", "dismiss") == 200

def test_entries_of_one_moment_are_all_listed(client, admin):
    with SessionLocal() as db:
        made = set()
        for i in range(5):
            e = J.JournalEntry(kind="adjustment", ref="desk-page", idem=f"desk:{i}", at=1_700_000_000_000); db.add(e); db.flush(); made.add(e.id)
            for acc, v in (("gateway_clearing", 5), ("bank", -5)): db.add(J.JournalLine(entry_id=e.id, account=acc, amount=v))
        db.commit()
    seen, more = [], ""
    for _ in range(6):
        items = client.get(f"/admin/journal?ref=desk-page&limit=2{more}", headers=admin).json()["items"]
        if not items: break
        seen += [x["id"] for x in items]; more = f"&before={items[-1]['at']}&beforeId={items[-1]['id']}"
    assert len(seen) == 5 and set(seen) == made
