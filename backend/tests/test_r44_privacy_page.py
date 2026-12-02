"""R44 privacy page (vibeloop5): staff with the privacy permission list the held chats (no message text); and every switch the admin
page shows is a path the server really reads, so the page can never switch something that does nothing."""
import pathlib, re
from tests.test_admin_roles import as_role

def test_held_chats_are_listed_without_text(client, admin):
    assert client.get("/admin/conv/holds", headers=admin).json() == []
    assert client.put("/admin/conv/cv_u1/hold", headers=admin, json={"kind": "legal", "reason": "court order 12/2026"}).status_code == 200
    r = client.get("/admin/conv/holds", headers=admin).json()
    assert r == [{"cid": "cv_u1", "kind": "legal", "reason": "court order 12/2026", "by": r[0]["by"], "at": r[0]["at"]}] and r[0]["by"] and r[0]["at"]
    assert client.get("/admin/conv/holds", headers=as_role(client, "marketing_admin")).status_code == 403

def test_the_page_switches_what_the_server_reads():
    root = pathlib.Path(__file__).resolve().parents[2]
    page = (root / "admin/src/pages/PrivacyControls.tsx").read_text()
    paths = re.findall(r"\['((?:features|defaults)\.[A-Za-z.]+)'", page)
    assert len(paths) == 6, paths
    server = (root / "backend/app/screen_protect.py").read_text() + (root / "backend/app/chat_privacy.py").read_text()
    for p in paths:
        leaf = p.split(".")[-1]
        assert (f'"{p}"' in server) or (f'"{leaf}"' in server), f"{p}: the server never reads it"
