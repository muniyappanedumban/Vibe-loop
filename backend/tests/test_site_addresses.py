"""Every public page of this server can be opened on loopvib.com too (26 Dec). SITE_URL makes the website's address the one people are given for a shared post, a business's page,
a member's site, an invitation; but the website is a server of its own (landing/server/index.mjs) and hands on only the addresses it knows. The search box, the tab icon, the preview
picture and all of those pages had ended in "page not found" there. And that server lets no script run that is written inside a page: such a page looks right and does nothing."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "backend" / "app"
SITE = ROOT / "landing" / "server" / "index.mjs"
# the website has its own page for these (landing/src/content/routes.json), or leads to it (SHORT), or asks for it under /api/vibeloop (apps.json)
OWN = {"/", "/about", "/features", "/glow", "/hush", "/safety", "/help", "/delete-account", "/robots.txt", "/sitemap.xml", "/llms.txt", "/apps.json", "/legal/{slug}"}
SAMPLE = {"name": "Music", "kind": "p", "fmt": "html", "handle": "riya.makes"}


def _list(name: str) -> list[re.Pattern]:
    body = re.search(rf"const {name} = \[(.*?)\];\n", SITE.read_text(), re.S)[1]
    found = re.findall(r"/(\^(?:\\.|\[(?:\\.|[^\]\\])*\]|[^/\[\\])*\$)/(?=[,\s\]]|$)", re.sub(r"^\s*//.*$", "", body, flags=re.M))
    assert found, name; return [re.compile(x.replace("\\/", "/")) for x in found]


def test_the_website_hands_on_every_public_page():
    from app.main import app
    from tests.test_public_routes import routes
    lists = {"GET": _list("MEMBER"), "POST": _list("SENT")}; missing = set(); seen = 0
    for r in routes(app.routes):
        path = getattr(r, "path", "")
        if not path.startswith("/_site") or (short := path[6:] or "/") in OWN: continue
        one = re.sub(r"\{(\w+)\}", lambda m: SAMPLE.get(m[1], "abcdefghij12"), short)
        for m in set(r.methods or ()) & {"GET", "POST"}:
            seen += 1
            if not any(x.search(one) for x in lists[m]): missing.add(f"{m} {short}")
    assert seen > 30 and not missing, f"add these to MEMBER or SENT in landing/server/index.mjs: {sorted(missing)}"


def test_a_public_page_holds_no_script_of_its_own():
    """static/site.js and static/player.js hold what the pages do. Only ld+json may stand inside."""
    files = [f for f in APP.glob("*.py") if re.search(r'APIRouter\(prefix="/_site"|@S\.router\.|public_site as S\b|public_site import [^\n]*\bpage\b', f.read_text())]; assert len(files) > 9
    bad = [f"{f.name}: {m[0]}" for f in files for m in re.finditer(r"<script(?! src=| type=\"application/ld\+json\")[^>]*>|\son(?:click|submit|change|load|error|input)=", f.read_text(), re.I)]
    assert not bad, bad


def test_the_pages_script_is_served_and_named_by_its_content(client):
    from app.public_site import SITE_JS, SITE_JS_V, site_js
    r = client.get(f"/_site/site.js?v={SITE_JS_V}"); assert r.status_code == 200 and r.content == SITE_JS and "javascript" in r.headers["content-type"] and r.headers["x-content-type-options"] == "nosniff"
    assert site_js({"base": "https://loopvib.example"}) == f'<script src="https://loopvib.example/site.js?v={SITE_JS_V}" defer></script>'
