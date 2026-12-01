"""R80: owner lists page by a keyset cursor in X-Next-Cursor; the body shape is unchanged; no row is skipped or repeated across pages."""
from app.db import SessionLocal
from app import models as M


def test_speakup_mine_pages_without_gaps(client, riya):
    with SessionLocal() as db:
        for i in range(7):
            db.add(M.Ticket(code=f"SU-PG{i}", reporter_id="usr_riya", category="other", target_type="none", details="x", evidence=[], priority="normal",
                            status="open", at=1000 + (i // 2), updated_at=1000, history=[]))
        db.commit()
    seen, cur = [], None
    for _ in range(10):
        r = client.get("/speakup/mine?limit=3" + (f"&before={cur}" if cur else ""), headers=riya); assert r.status_code == 200
        seen += [t["ticket"] for t in r.json() if t["ticket"].startswith("SU-PG")]; cur = r.headers.get("x-next-cursor")
        if not cur: break
    assert sorted(seen) == [f"SU-PG{i}" for i in range(7)] and len(seen) == len(set(seen))
    assert client.get("/speakup/mine?before=zz", headers=riya).status_code == 400
    assert client.get(f"/speakup/mine?before={2**64}:x", headers=riya).status_code == 400
    with SessionLocal() as db: db.query(M.Ticket).filter(M.Ticket.code.like("SU-PG%")).delete(synchronize_session=False); db.commit()


def test_cursor_header_is_exposed_to_browsers():
    from app.main import app
    mw = [m for m in app.user_middleware if m.cls.__name__ == "CORSMiddleware"][0]
    assert "X-Next-Cursor" in mw.kwargs["expose_headers"]
